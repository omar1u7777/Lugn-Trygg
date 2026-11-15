"""Who a request is from, and what it may read, is decided by its token.

Six places took the caller's word for it, or asked for less than they should:

- POST /feedback/submit stored the user_id in the body, so a signed-in user
  could file feedback as someone else.
- The /crisis-monitor socket accepted any connection, let the client name the
  user and the session, and ended every user's session when one disconnected.
- The /biofeedback socket's join_room joined whichever user's room the client
  named, and with it that user's private updates.
- /metrics and /metrics/business gave any signed-in user the service's
  internal counts.
- The three /chatbot/analysis endpoints behind the Premium page checked only
  that the caller was signed in.
- GET /leaderboard/moods gave out other users' ids and average mood.
- A memory file whose signed address could not be made was made public.
"""

from unittest.mock import MagicMock, patch

import pytest

ME = 'testuser1234567890ab'
OTHER = 'otheruser123456789012'


class FakeSocketIO:
    def __init__(self):
        self.handlers = {}

    def on(self, event, namespace=None):
        def decorator(fn):
            self.handlers[event] = fn
            return fn
        return decorator


def _user_doc(**fields):
    doc = MagicMock()
    doc.exists = True
    doc.to_dict.return_value = fields
    return doc


def _db_with_user(**fields):
    db = MagicMock()
    db.collection.return_value.document.return_value.get.return_value = _user_doc(**fields)
    return db


# ── feedback ────────────────────────────────────────────────────────────────

@pytest.fixture
def feedback(client, auth_csrf_headers):
    stored = MagicMock()
    stored.id = 'fb-1'
    db = _db_with_user(email='t@t.com')
    db.collection.return_value.document.return_value = stored
    stored.get.return_value = _user_doc(email='t@t.com')
    with patch('src.routes.feedback_routes.db', db), patch('src.routes.feedback_routes.email_service', MagicMock()):
        yield lambda body: client.post(
            '/api/v1/feedback/submit', json={'rating': 4, 'message': 'Bra app', **body}, headers=auth_csrf_headers), stored


def test_feedback_is_filed_as_the_signed_in_user(feedback):
    submit, stored = feedback

    assert submit({}).status_code == 200
    assert stored.set.call_args.args[0]['user_id'] == ME


def test_feedback_cannot_be_filed_as_someone_else(feedback):
    submit, stored = feedback

    assert submit({'user_id': OTHER}).status_code == 403
    stored.set.assert_not_called()


# ── crisis monitor socket ───────────────────────────────────────────────────

@pytest.fixture
def crisis_socket():
    import src.services.crisis_monitor as cm

    socketio = FakeSocketIO()
    request = MagicMock()
    tokens = {'token-me': (ME, None), 'token-other': (OTHER, None)}
    with patch.object(cm, 'SOCKETIO_AVAILABLE', True), patch.object(cm, 'request', request, create=True), \
            patch.object(cm, 'join_room', create=True), patch.object(cm, 'leave_room', create=True), \
            patch.object(cm, 'emit', create=True), \
            patch('src.services.auth_service.AuthService.verify_token',
                  side_effect=lambda token: tokens.get(token, (None, 'Invalid token'))):
        monitor = cm.CrisisMonitorWebSocket(socketio=socketio)
        monitor.register_handlers()

        def connect(sid, token=None):
            request.sid = sid
            request.args.get.return_value = token
            request.headers.get.return_value = ''
            return socketio.handlers['connect']()

        def send(sid, event, data=None):
            request.sid = sid
            handler = socketio.handlers[event]
            return handler(data) if data is not None else handler()

        yield monitor, connect, send


def test_the_crisis_socket_refuses_a_connection_without_a_valid_token(crisis_socket):
    _monitor, connect, _send = crisis_socket

    assert connect('sid-1') is False
    assert connect('sid-1', 'made-up') is False
    assert connect('sid-1', 'token-me') is not False


def test_a_crisis_session_belongs_to_the_connected_user_whatever_the_client_says(crisis_socket):
    monitor, connect, send = crisis_socket
    connect('sid-1', 'token-me')

    send('sid-1', 'start_session', {'user_id': OTHER, 'session_id': 's-1'})

    assert monitor.active_sessions['s-1'].user_id == ME


def test_no_session_starts_on_a_connection_that_was_refused(crisis_socket):
    monitor, connect, send = crisis_socket
    connect('sid-1', 'made-up')

    send('sid-1', 'start_session', {'user_id': ME, 'session_id': 's-1'})

    assert monitor.active_sessions == {}


def test_a_message_into_someone_elses_session_is_dropped(crisis_socket):
    monitor, connect, send = crisis_socket
    connect('sid-1', 'token-me')
    connect('sid-2', 'token-other')
    send('sid-1', 'start_session', {'session_id': 's-1'})

    with patch.object(monitor, '_process_message', new=MagicMock()) as process:
        send('sid-2', 'user_message', {'session_id': 's-1', 'message': 'hej'})

    process.assert_not_called()


def test_disconnecting_ends_only_that_connections_sessions(crisis_socket):
    monitor, connect, send = crisis_socket
    connect('sid-1', 'token-me')
    connect('sid-2', 'token-other')
    send('sid-1', 'start_session', {'session_id': 's-1'})
    send('sid-2', 'start_session', {'session_id': 's-2'})

    send('sid-1', 'disconnect')

    assert list(monitor.active_sessions) == ['s-2']


# ── biofeedback socket ──────────────────────────────────────────────────────

@pytest.fixture
def biofeedback_socket():
    import src.routes.biofeedback_ws_routes as bwr

    socketio = FakeSocketIO()
    request = MagicMock(spec=['args', 'headers', 'sid', 'user_id'])
    request.user_id = ME
    with patch.object(bwr, 'SOCKETIO_AVAILABLE', True), patch.object(bwr, 'request', request), \
            patch('flask_socketio.join_room') as join:
        bwr.register_biofeedback_websocket_handlers(socketio)
        yield socketio.handlers, request, join


def test_joining_another_users_biofeedback_room_is_refused(biofeedback_socket):
    handlers, _request, join = biofeedback_socket

    result = handlers['join_room']({'user_id': OTHER})

    join.assert_not_called()
    assert result['status'] == 'error'


def test_joining_your_own_biofeedback_room_works(biofeedback_socket):
    handlers, _request, join = biofeedback_socket

    assert handlers['join_room']({'user_id': ME})['status'] == 'joined'
    join.assert_called_once_with(ME)


def test_a_biofeedback_connection_without_a_valid_token_is_refused(biofeedback_socket):
    handlers, request, _join = biofeedback_socket
    request.args.get.return_value = None
    request.headers.get.return_value = ''

    assert handlers['connect']() is False


# ── internal numbers ────────────────────────────────────────────────────────

@pytest.mark.parametrize('path', ['/api/v1/metrics/metrics', '/api/v1/metrics/metrics/business'])
def test_internal_metrics_are_for_admins_only(client, auth_headers, path):
    with patch('src.routes.admin_routes._get_db', return_value=_db_with_user(role='user')):
        assert client.get(path, headers=auth_headers).status_code == 403


@pytest.mark.parametrize('path', ['framework', 'progress', 'quality'])
def test_the_premium_chat_analysis_is_refused_on_the_free_plan(client, auth_headers, path):
    free = {'is_premium': False, 'is_trial': False}
    with patch('src.routes.chatbot_routes.db', _db_with_user()), \
            patch('src.routes.chatbot_routes.SubscriptionService.get_plan_context', return_value=free), \
            patch('src.routes.chatbot_routes.FRAMEWORK_AVAILABLE', True), \
            patch('src.routes.chatbot_routes.PROGRESS_AVAILABLE', True):
        response = client.get(f'/api/v1/chatbot/analysis/{path}', headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()['error'] == 'PREMIUM_REQUIRED'


# ── mood leaderboard ────────────────────────────────────────────────────────

def test_the_mood_leaderboard_gives_out_no_user_ids_and_no_mood_values(client, auth_headers):
    def entry(doc_id, count):
        doc = _user_doc(mood_count=count, average_mood=2.5)
        doc.id = doc_id
        return doc

    db = MagicMock()
    db.collection.return_value.order_by.return_value.limit.return_value.stream.return_value = [
        entry(OTHER, 30), entry(ME, 12),
    ]
    with patch('src.routes.leaderboard_routes.db', db):
        rows = client.get('/api/v1/leaderboard/moods', headers=auth_headers).get_json()['data']['leaderboard']

    assert [row['moodCount'] for row in rows] == [30, 12]
    assert [row['isCurrentUser'] for row in rows] == [False, True]
    for row in rows:
        assert 'averageMood' not in row and 'userId' not in row
        assert OTHER not in str(row) and ME not in str(row)


# ── memory files ────────────────────────────────────────────────────────────

def test_a_memory_file_that_cannot_be_signed_is_never_made_public():
    from src.routes.multimedia_memory_routes import _get_storage_url

    blob = MagicMock()
    blob.generate_signed_url.side_effect = RuntimeError('no signing permission')

    with pytest.raises(RuntimeError):
        _get_storage_url(blob)

    blob.make_public.assert_not_called()
