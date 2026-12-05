"""A permanent erasure removes all of a person's data, or says it did not.

purge_user_data named the collections it deleted, and the app had grown past
the list: voice history, PHQ-9/GAD-7 results, session summaries, stories,
forecasts, biometric data, exercises, meditation sessions and reward progress
all live under users/{uid}/ and were left there when the profile document was
deleted. So were the person's rows in proactive_interventions and
vector_store, and their photos and recordings under memories/{uid}/ in the
bucket.

Two failures were swallowed: if the health data or the Firebase sign-in could
not be deleted, the purge went on, deleted the profile and reported a complete
erasure. And a bucket that could not be reached counted as "no files".
"""

from unittest.mock import MagicMock, patch

import pytest

from src.routes import privacy_routes as pr

USER_ID = 'user-abcdef123456'


class FakeCollection:
    """A collection that records that it was emptied."""

    def __init__(self, name, emptied, queried):
        self.id = name
        self._emptied = emptied
        self._queried = queried

    def where(self, *args, **kwargs):
        field = kwargs['filter'].field_path if 'filter' in kwargs else args[0]
        self._queried.add((self.id, field))
        return self

    def limit(self, *_a, **_k):
        self._emptied.add(self.id)
        return self

    def stream(self, **_k):
        return iter([])

    def document(self, _doc_id=None):
        return FakeDocument(self.id, self._emptied, self._queried)


class FakeDocument:
    def __init__(self, parent, emptied, queried, subcollections=()):
        self._parent = parent
        self._emptied = emptied
        self._queried = queried
        self._subcollections = subcollections
        self.deleted = False

    def collection(self, name):
        return FakeCollection(f'{self._parent}/{name}', self._emptied, self._queried)

    def collections(self):
        return [FakeCollection(f'{self._parent}/{name}', self._emptied, self._queried)
                for name in self._subcollections]

    def get(self):
        return MagicMock(exists=False)

    def delete(self):
        self.deleted = True


class FakeDb:
    def __init__(self, user_subcollections=()):
        self.emptied = set()
        self.queried = set()
        self.user = FakeDocument('users', self.emptied, self.queried, user_subcollections)

    def collection(self, name):
        db = self

        class Top(FakeCollection):
            def document(self, _doc_id=None):
                return db.user if name == 'users' else FakeDocument(name, db.emptied, db.queried)

        return Top(name, self.emptied, self.queried)

    def batch(self):
        return MagicMock()


def _purge(db, auth=None, files=None):
    with patch.object(pr, 'db', db), patch.object(pr, 'auth', auth), patch.object(pr, 'audit_log'), \
            patch.object(pr, 'delete_user_files', files or MagicMock(return_value=0)):
        return pr.purge_user_data(USER_ID)


SUBCOLLECTIONS = ['voice_recordings', 'clinical_assessments', 'session_summaries', 'stories', 'forecasts',
                  'biometric_data', 'exercises', 'meditation_sessions', 'rewards']


@pytest.mark.parametrize('name', SUBCOLLECTIONS + ['something_added_next_year'])
def test_every_collection_under_the_profile_is_emptied(name):
    db = FakeDb(user_subcollections=[name])

    _purge(db)

    assert f'users/{name}' in db.emptied
    assert db.user.deleted


@pytest.mark.parametrize('collection, field', [
    ('proactive_interventions', 'user_id'),
    ('vector_store', 'metadata.user_id'),
])
def test_rows_about_the_person_in_shared_collections_are_deleted(collection, field):
    db = FakeDb()

    _purge(db)

    assert (collection, field) in db.queried


def test_the_profile_is_kept_when_the_sign_in_record_cannot_be_deleted():
    db = FakeDb()
    auth = MagicMock()
    auth.delete_user.side_effect = RuntimeError('auth down')

    with pytest.raises(RuntimeError, match='auth down'):
        _purge(db, auth=auth)

    assert not db.user.deleted


def test_a_sign_in_record_that_is_already_gone_counts_as_deleted():
    class UserNotFoundError(Exception):
        pass

    db = FakeDb()
    auth = MagicMock()
    auth.delete_user.side_effect = UserNotFoundError()

    _purge(db, auth=auth)

    assert db.user.deleted


def test_the_profile_is_kept_when_the_health_data_cannot_be_deleted():
    db = FakeDb()
    original = db.collection

    def collection(name):
        top = original(name)
        if name == 'health_data':
            broken = MagicMock()
            broken.collections.side_effect = RuntimeError('health down')
            top.document = lambda _doc_id=None: broken
        return top

    db.collection = collection

    with pytest.raises(RuntimeError, match='health down'):
        _purge(db)

    assert not db.user.deleted


# ── files ───────────────────────────────────────────────────────────────────

def test_memory_photos_and_recordings_are_deleted_with_the_voice_logs():
    storage = MagicMock()
    blobs = {
        f'users/{USER_ID}/': [MagicMock()],
        f'memories/{USER_ID}/': [MagicMock(), MagicMock()],
        f'memories_{USER_ID}_': [MagicMock()],
    }
    storage.bucket.return_value.list_blobs.side_effect = lambda prefix: blobs[prefix]

    with patch.object(pr, '_storage', return_value=storage):
        assert pr.delete_user_files(USER_ID) == 4

    for group in blobs.values():
        for blob in group:
            blob.delete.assert_called_once_with()


def test_a_bucket_that_cannot_be_reached_stops_the_erasure():
    with patch.object(pr, '_storage', side_effect=RuntimeError('storage not initialised')):
        with pytest.raises(RuntimeError, match='storage not initialised'):
            pr.delete_user_files(USER_ID)
