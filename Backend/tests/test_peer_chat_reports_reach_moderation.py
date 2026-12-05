"""A reported peer-chat message reaches the admin moderation queue.

Was: reporting wrote to `peer_chat_reports`, while the admin queue
(GET /admin/reports) reads `content_reports`, which nothing wrote, so no
report was ever seen. The admin could not act on a chat message either: the
content types it accepted did not include it, a message carried no author to
ban, and a removed message stayed in the room. The reporter's session id was
written on the message and sent to everyone in the room.
Now: a report is a `content_reports` entry the queue lists; resolving it can
remove the message (it leaves the room) or ban its author; the room never
sees who wrote or reported a message.
"""
from datetime import datetime
from unittest.mock import MagicMock

import pytest

REPORTER = 'testuser1234567890ab'


class FakeDb:
    """Collections of documents, enough for these routes."""

    def __init__(self):
        self.docs: dict[tuple[str, str], dict] = {}
        self.added: dict[str, list[dict]] = {}

    def collection(self, name):
        db = self
        coll = MagicMock(name=name)

        def document(doc_id=None):
            ref = MagicMock(name=f'{name}/{doc_id}')
            key = (name, doc_id)

            def get():
                snap = MagicMock()
                snap.exists = key in db.docs
                snap.id = doc_id
                snap.to_dict.return_value = dict(db.docs.get(key, {}))
                return snap
            ref.get.side_effect = get
            ref.set.side_effect = lambda data, merge=False: db.docs.__setitem__(key, dict(data))
            ref.update.side_effect = lambda data: db.docs.setdefault(key, {}).update(data)
            ref.delete.side_effect = lambda: db.docs.pop(key, None)
            return ref
        coll.document.side_effect = document

        def add(data):
            db.added.setdefault(name, []).append(dict(data))
            doc_id = f'{name}-{len(db.added[name])}'
            db.docs[(name, doc_id)] = dict(data)
            return (None, MagicMock(id=doc_id))
        coll.add.side_effect = add

        def stream_where(field, value):
            snaps = []
            for (coll_name, doc_id), data in db.docs.items():
                if coll_name == name and data.get(field) == value:
                    snap = MagicMock()
                    snap.id = doc_id
                    snap.to_dict.return_value = dict(data)
                    snaps.append(snap)
            return snaps

        def where(filter=None, **_):
            query = MagicMock()
            matches = stream_where(filter.field_path, filter.value)
            query.order_by.return_value = query
            query.limit.return_value = query
            query.stream.return_value = matches
            return query
        coll.where.side_effect = where
        return coll


@pytest.fixture
def db(mocker):
    fake = FakeDb()
    fake.docs[('peer_chat_presence', 'session-reporter')] = {'user_id': REPORTER, 'room_id': 'anxiety'}
    fake.docs[('peer_chat_messages', 'msg-1')] = {
        'id': 'msg-1', 'room_id': 'anxiety', 'session_id': 'session-author', 'user_id': 'author-uid',
        'message': 'Något elakt', 'timestamp': '2026-12-05T10:00:00+00:00', 'reported': False,
    }
    mocker.patch('src.routes.peer_chat_routes.db', fake)
    mocker.patch('src.routes.admin_routes._get_db', return_value=fake)
    return fake


@pytest.fixture
def report(client, auth_csrf_headers):
    def run():
        return client.post('/api/v1/peer-chat/message/msg-1/report', headers=auth_csrf_headers,
                           json={'session_id': 'session-reporter', 'reason': 'Hot'})
    return run


def test_a_report_lands_in_the_admin_queue(db, report):
    assert report().status_code == 200

    reports = db.added.get('content_reports', [])
    assert len(reports) == 1
    report = reports[0]
    assert report['content_type'] == 'peer_chat_messages'
    assert report['content_id'] == 'msg-1'
    assert report['status'] == 'pending'
    assert report['reported_by'] == REPORTER
    assert isinstance(report['created_at'], datetime)
    assert 'peer_chat_reports' not in db.added


def test_the_admin_sees_and_can_remove_the_message(client, db, report, auth_csrf_headers):
    report()
    db.docs[('users', REPORTER)] = {'role': 'admin'}

    listed = client.get('/api/v1/admin/reports').get_json()['data']['reports']
    assert [(r['contentType'], r['contentId']) for r in listed] == [('peer_chat_messages', 'msg-1')]

    resolved = client.post(f"/api/v1/admin/reports/{listed[0]['id']}/resolve",
                           headers=auth_csrf_headers, json={'action': 'remove_content'})
    assert resolved.status_code == 200
    assert db.docs[('peer_chat_messages', 'msg-1')]['status'] == 'removed'


def test_the_admin_can_ban_the_author(client, db, report, auth_csrf_headers):
    report()
    db.docs[('users', REPORTER)] = {'role': 'admin'}
    db.docs[('users', 'author-uid')] = {'email_hash': 'x'}
    report_id = client.get('/api/v1/admin/reports').get_json()['data']['reports'][0]['id']

    client.post(f'/api/v1/admin/reports/{report_id}/resolve', headers=auth_csrf_headers,
                json={'action': 'ban_user'})

    assert db.docs[('users', 'author-uid')]['status'] == 'banned'


def test_a_sent_message_records_its_author_for_moderation(client, db, auth_csrf_headers):
    client.post('/api/v1/peer-chat/room/anxiety/send', headers=auth_csrf_headers,
                json={'session_id': 'session-reporter', 'message': 'Hej'})
    sent = [d for (c, _), d in db.docs.items() if c == 'peer_chat_messages' and d.get('message') == 'Hej']
    assert sent and sent[0]['user_id'] == REPORTER


def test_the_room_never_sees_authors_reporters_or_removed_messages(client, db, report):
    report()
    db.docs[('peer_chat_messages', 'msg-2')] = {
        'id': 'msg-2', 'room_id': 'anxiety', 'session_id': 's', 'user_id': 'u2',
        'message': 'Borttaget', 'timestamp': '2026-12-05T10:01:00+00:00', 'status': 'removed',
    }

    data = client.get('/api/v1/peer-chat/room/anxiety/messages?session_id=session-reporter').get_json()['data']

    ids = [m['id'] for m in data['messages']]
    assert ids == ['msg-1']
    for message in data['messages']:
        assert 'user_id' not in message
        assert 'reported_by' not in message
