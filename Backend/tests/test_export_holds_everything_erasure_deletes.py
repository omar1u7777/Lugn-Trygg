"""The data export holds everything account erasure deletes, and no secrets.

Was: the export (POST /privacy/export/<uid>, the one the app uses) named
seventeen sources, and erasure had grown well past them. Everything else
kept under the profile (PHQ-9/GAD-7 results, voice history, chat
conversations, forecasts, stories ...), health data, insights, breathing
sessions, generated music, crisis alerts, rewards, challenges, integrations
and devices were deleted on request but never handed out on request
(GDPR Art. 15/20). And the profile went out as stored, with the encrypted
two-factor secrets in it. A second export, GET /auth/export-data, read
collections that do not exist (users/{uid}/memories, /journal, /chats).
Now: the export reads every collection under the profile and every source
erasure deletes; secrets (sign-in tokens, two-factor secrets, passkeys,
search vectors) stay out, and connected services are listed without their
tokens. /auth/export-data is gone.
"""
from unittest.mock import MagicMock, patch

import pytest

from src.routes import privacy_routes as pr

UID = 'user-abcdef123456'


def _doc(source, doc_id='d1', **fields):
    doc = MagicMock()
    doc.id = doc_id
    doc.exists = True
    doc.to_dict.return_value = {'source': source, **fields}
    return doc


class _Collection:
    def __init__(self, name, subcollections=()):
        self.id = name.rsplit('/', 1)[-1]
        self._name = name
        self._subcollections = subcollections

    def where(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def stream(self):
        if self._name == 'oauth_tokens':
            return iter([_doc('oauth_tokens', provider='fitbit', scope='activity',
                              access_token='sealed-a', refresh_token='sealed-r')])
        return iter([_doc(self._name)])

    def document(self, doc_id=None):
        return _Document(self._name, self._subcollections)


class _Document:
    def __init__(self, parent, subcollections=()):
        self._parent = parent
        self._subcollections = subcollections

    def get(self):
        if self._parent == 'users':
            return _doc('users', email='a@example.test', two_factor_secret='enc', temp_2fa_secret='enc',
                        password='x', emergencyContacts=[{'name': 'Sara'}])
        return _doc(self._parent)

    def collection(self, name):
        return _Collection(f'{self._parent}/{name}')

    def collections(self):
        return [_Collection(f'{self._parent}/{name}') for name in self._subcollections]


class _Db:
    def collection(self, name):
        subs = {'users': ('moods', 'clinical_assessments', 'conversations', 'voice_history', 'forecasts'),
                'health_data': ('fitbit',)}.get(name, ())
        return _Collection(name, subs)


@pytest.fixture
def export():
    with patch.object(pr, 'db', _Db()):
        return pr.collect_user_data(UID)


def _sources(value):
    """Every 'source' marker anywhere in the export."""
    if isinstance(value, dict):
        found = {value['source']} if 'source' in value else set()
        for item in value.values():
            found |= _sources(item)
        return found
    if isinstance(value, list):
        return set().union(*(_sources(item) for item in value)) if value else set()
    return set()


@pytest.mark.parametrize('source', [
    'users',
    # everything under the profile, whatever it is called
    'users/moods', 'users/clinical_assessments', 'users/conversations', 'users/voice_history', 'users/forecasts',
    # rows about the person elsewhere
    'memories', 'journal_entries', 'feedback', 'referrals', 'notifications', 'crisis_assessments',
    'sync_history', 'crisis_tasks', 'crisis_alerts', 'insights', 'breathing_sessions',
    'ai_generated_tracks', 'referral_invitations', 'referral_history', 'reward_redemptions',
    'proactive_interventions', 'health_data', 'health_data/fitbit', 'peer_chat_messages',
    # documents keyed by the person's id
    'subscriptions', 'cbt_progress', 'safety_plans', 'user_devices', 'user_rewards',
    'gratitude_challenges', 'integrations', 'user_challenges',
])
def test_the_export_holds_what_erasure_deletes(export, source):
    assert source in _sources(export)


@pytest.mark.parametrize('secret', ['refresh_sessions', 'webauthn_credentials', 'webauthn_challenges', 'vector_store'])
def test_sign_in_secrets_and_search_vectors_stay_out(export, secret):
    assert secret not in _sources(export)


def test_the_profile_goes_out_without_its_two_factor_secrets(export):
    profile = export['userProfile']

    assert profile['emergencyContacts'] == [{'name': 'Sara'}]
    for field in ('two_factor_secret', 'temp_2fa_secret', 'password'):
        assert field not in profile


def test_connected_services_are_listed_without_their_tokens(export):
    services = export['connectedServices']

    assert services == [{'provider': 'fitbit', 'scope': 'activity'}]


def test_the_second_export_route_is_gone(client, auth_headers):
    assert client.get('/api/v1/auth/export-data', headers=auth_headers).status_code in (404, 405)
