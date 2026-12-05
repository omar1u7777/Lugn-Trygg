"""A withdrawn consent stops the processing it was given for, everywhere.

The consent check sat on the main chat and on two voice endpoints, and only
for `ai_processing`:

- /voice/transcribe and /voice/analyze-emotion did not look at
  `voice_processing`, the consent that exists for exactly that.
- POST /mood/log with a recording transcribes it, analyses the voice and
  stores the file, and checked no consent at all.
- POST /chatbot/session/close sends the conversation to the model for a
  summary, so someone who had withdrawn AI consent still had their chat sent.
- Saving consents answered "updated" when a withdrawal had failed to save.
- Registration required both boxes ticked and then kept no record of it.
"""

from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest

from src.services.consent_service import consent_service

# These tests are about the consent check, so they run the real one.
pytestmark = pytest.mark.real_consent
from src.services.subscription_service import SubscriptionService
from tests.test_mood_routes import mock_firestore  # noqa: F401  (fixture)

GIVEN = {'has_consent': True, 'withdrawn': False, 'granted_at': '2026-01-01T00:00:00+00:00'}
WITHDRAWN = {'has_consent': False, 'withdrawn': True, 'granted_at': '2026-01-01T00:00:00+00:00'}


@pytest.fixture
def withdrawn(mocker):
    """Withdraw these consents for the signed-in user; the rest are given."""
    def run(*types):
        mocker.patch.object(consent_service, 'check_consent',
                            side_effect=lambda _uid, kind: WITHDRAWN if kind in types else GIVEN)
    return run


# ── voice ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('path', ['/api/v1/voice/transcribe', '/api/v1/voice/analyze-emotion'])
@pytest.mark.parametrize('consent', ['voice_processing', 'ai_processing'])
def test_voice_endpoints_refuse_when_either_consent_is_withdrawn(client, auth_csrf_headers, withdrawn, path, consent):
    withdrawn(consent)

    response = client.post(path, headers=auth_csrf_headers, json={'audio_data': 'AAAA'})

    assert response.status_code == 403


# ── mood log with a recording ───────────────────────────────────────────────

@pytest.fixture
def log_with_recording(client, auth_csrf_headers, mock_auth_service, mock_firestore, mocker):  # noqa: F811
    mocker.patch('src.routes.mood_routes.db', mock_firestore)
    mocker.patch.object(SubscriptionService, 'consume_quota', return_value={'mood_logs': 1})
    ai = mocker.patch('src.services.ai_service.ai_services')
    ai.analyze_voice_emotion.return_value = {'primary_emotion': 'joy', 'confidence': 0.9}
    transcribe = mocker.patch('src.utils.speech_utils.transcribe_audio_google', return_value='Glad idag')
    storage = mocker.patch('src.routes.mood_routes.firebase_storage')
    moods = mock_firestore.collection.return_value.document.return_value.collection.return_value
    moods.where.return_value.order_by.return_value.limit.return_value.stream.return_value = []

    def run():
        response = client.post('/api/mood/log', headers=auth_csrf_headers, content_type='multipart/form-data',
                               data={'audio': (BytesIO(b'voice'), 'voice.webm'), 'mood_text': ''})
        return response, storage, transcribe, ai
    return run


@pytest.mark.parametrize('consent', ['voice_processing', 'ai_processing'])
def test_a_recording_is_not_processed_or_stored_when_consent_is_withdrawn(log_with_recording, withdrawn, consent):
    withdrawn(consent)

    response, storage, transcribe, ai = log_with_recording()

    assert response.status_code == 403
    assert response.get_json()['error'] == 'CONSENT_WITHDRAWN'
    storage.bucket.assert_not_called()
    transcribe.assert_not_called()
    ai.analyze_voice_emotion.assert_not_called()


def test_a_recording_is_logged_when_both_consents_stand(log_with_recording, withdrawn):
    withdrawn()

    response, storage, *_ = log_with_recording()

    assert response.status_code == 200
    storage.bucket.assert_called()


def test_a_log_without_a_recording_needs_neither_consent(client, auth_csrf_headers, mock_auth_service,
                                                          mock_firestore, mocker, withdrawn):  # noqa: F811
    mocker.patch('src.routes.mood_routes.db', mock_firestore)
    mocker.patch.object(SubscriptionService, 'consume_quota', return_value={'mood_logs': 1})
    moods = mock_firestore.collection.return_value.document.return_value.collection.return_value
    moods.where.return_value.order_by.return_value.limit.return_value.stream.return_value = []
    withdrawn('voice_processing', 'ai_processing')

    assert client.post('/api/mood/log', json={'score': 6}, headers=auth_csrf_headers).status_code == 201


# ── session summary ─────────────────────────────────────────────────────────

def test_closing_a_chat_sends_nothing_to_the_model_when_ai_consent_is_withdrawn(client, auth_csrf_headers, withdrawn):
    withdrawn('ai_processing')

    with patch('src.routes.chatbot_routes.db', MagicMock()) as db:
        response = client.post('/api/v1/chatbot/session/close', headers=auth_csrf_headers, json={})

    assert response.status_code == 403
    db.collection.assert_not_called()


# ── saving consents ─────────────────────────────────────────────────────────

def test_a_withdrawal_that_was_not_saved_is_reported_as_failed(client, auth_csrf_headers, mocker):
    mocker.patch.object(consent_service, 'withdraw_consent', return_value=False)
    mocker.patch.object(consent_service, 'grant_consent', return_value=True)

    response = client.post('/api/v1/consent', headers=auth_csrf_headers, json={'ai_analysis_consent': False})

    body = response.get_json()
    assert response.status_code != 200 or 'ai_processing' in body['data']['failed']
    assert body['success'] is False


# ── registration ────────────────────────────────────────────────────────────

def test_registration_records_what_was_accepted_and_when(client):
    user = MagicMock(uid='newuser1234567890abcd', email='e@e.com')
    with patch('src.routes.auth_routes.AuthService.register_user', return_value=(user, None)) as register:
        client.post('/api/auth/register', json={
            'email': 'e@e.com', 'password': 'StrongP@ss1!', 'name': 'TestUser',
            'accept_terms': True, 'accept_privacy': True,
        })

    consents = register.call_args.kwargs['profile_data']['consents']
    for kind in ('terms_of_service', 'privacy_policy'):
        assert consents[kind]['granted'] is True
        assert consents[kind]['withdrawn'] is False
        assert consents[kind]['version'] == consent_service.required_consents[kind]['version']
        assert consents[kind]['granted_at'].startswith('20')
