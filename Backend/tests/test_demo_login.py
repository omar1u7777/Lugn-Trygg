"""One-click demo login, and a demo session that cannot write.

Was: there was no way to try the app without registering.
Now: POST /api/v1/auth/demo-login signs in to a pre-seeded demo account whose
e-mail and password live only in the server's environment (DEMO_EMAIL,
DEMO_PASSWORD). It answers 404 unless DEMO_LOGIN_ENABLED is set. Every visitor
shares that account, so a demo session may read but not write: what one
visitor typed would otherwise be shown to the next.
"""
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g, jsonify

from src.utils import demo_account

DEMO_ENV = {
    'DEMO_LOGIN_ENABLED': 'true',
    'DEMO_EMAIL': 'demo@example.test',
    'DEMO_PASSWORD': 'not-a-real-password',
    'DEMO_USER_ID': 'demo-uid-0000000000000',
}


@pytest.fixture
def demo_env(monkeypatch):
    for key, value in DEMO_ENV.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def no_demo_env(monkeypatch):
    for key in DEMO_ENV:
        monkeypatch.delenv(key, raising=False)


def _demo_user():
    user = MagicMock()
    user.uid = DEMO_ENV['DEMO_USER_ID']
    user.email = DEMO_ENV['DEMO_EMAIL']
    return user


class TestDemoLoginRoute:
    @patch('src.routes.auth_routes.AuthService.login_user')
    def test_is_not_there_unless_enabled(self, mock_login, client, no_demo_env):
        resp = client.post('/api/v1/auth/demo-login')
        assert resp.status_code == 404
        assert resp.get_json()['error'] == 'DEMO_DISABLED'
        mock_login.assert_not_called()

    @patch('src.routes.auth_routes.AuthService.login_user')
    def test_signs_in_with_the_server_held_credentials(self, mock_login, client, demo_env):
        mock_login.return_value = (_demo_user(), None, 'access_tok', 'refresh_tok')

        resp = client.post('/api/v1/auth/demo-login')

        assert resp.status_code == 200
        mock_login.assert_called_once_with(DEMO_ENV['DEMO_EMAIL'], DEMO_ENV['DEMO_PASSWORD'])
        data = resp.get_json()['data']
        assert data['accessToken'] == 'access_tok'
        assert data['user']['demo'] is True
        assert any('refresh' in c.lower() for c in resp.headers.getlist('Set-Cookie'))
        assert DEMO_ENV['DEMO_PASSWORD'] not in resp.get_data(as_text=True)

    @patch('src.routes.auth_routes.AuthService.login_user')
    def test_says_unavailable_when_the_demo_account_does_not_sign_in(self, mock_login, client, demo_env):
        mock_login.return_value = (None, 'Ogiltig e-postadress eller lösenord', None, None)
        resp = client.post('/api/v1/auth/demo-login')
        assert resp.status_code == 503
        assert resp.get_json()['error'] == 'DEMO_UNAVAILABLE'


class TestDemoSessionIsReadOnly:
    @pytest.mark.parametrize('method,path,blocked', [
        ('POST', '/api/v1/mood/log', True),
        ('DELETE', '/api/v1/mood/abc', True),
        ('PUT', '/api/v1/users/x/settings', True),
        ('POST', '/api/v1/chatbot/chat', True),
        ('GET', '/api/v1/mood', False),
        ('POST', '/api/v1/auth/logout', False),
        ('POST', '/api/v1/auth/refresh', False),
    ])
    def test_demo_user_may_read_but_not_write(self, demo_env, method, path, blocked):
        assert demo_account.blocks_write(DEMO_ENV['DEMO_USER_ID'], method, path) is blocked

    def test_other_users_are_not_affected(self, demo_env):
        assert demo_account.blocks_write('someone-else', 'POST', '/api/v1/mood/log') is False

    def test_nothing_is_blocked_when_demo_is_off(self, no_demo_env):
        assert demo_account.blocks_write(DEMO_ENV['DEMO_USER_ID'], 'POST', '/api/v1/mood/log') is False

    def test_jwt_required_answers_403_to_a_demo_write(self, demo_env):
        # conftest swaps jwt_required for a stub; reload to test the real one.
        import importlib

        import src.services.auth_service as auth_service_module
        real = importlib.reload(auth_service_module).AuthService
        app = Flask(__name__)

        @app.route('/api/v1/mood/log', methods=['GET', 'POST'])
        @real.jwt_required
        def mood_log():
            return jsonify({'user': g.user_id})

        with patch.object(real, 'verify_token', return_value=(DEMO_ENV['DEMO_USER_ID'], None)):
            client = app.test_client()
            headers = {'Authorization': 'Bearer t'}
            write = client.post('/api/v1/mood/log', headers=headers)
            read = client.get('/api/v1/mood/log', headers=headers)

        assert write.status_code == 403
        assert write.get_json()['error'] == 'DEMO_READ_ONLY'
        assert read.status_code == 200
