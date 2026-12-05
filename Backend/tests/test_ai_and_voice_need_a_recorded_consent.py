"""AI and voice processing need a consent that was given, not just one that was never withdrawn.

Was: the check only refused an explicit withdrawal, on the grounds that "the
frontend consent flow prompts" anyone without a record. The frontend never
opened that dialog, and registration records only the terms and the privacy
policy, so every chat message and recording went to AI and voice processing
for people who had never been asked.
Now: with no record the chat, the voice endpoints and a mood log with a
recording answer 403 CONSENT_REQUIRED (an explicit withdrawal stays
CONSENT_WITHDRAWN), and the app asks (see ConsentPrompt on the frontend).
A consent store that cannot be read still lets the request through.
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
NEVER_ASKED = {'has_consent': False, 'withdrawn': False, 'granted_at': None, 'version': None}


@pytest.fixture
def never_asked(mocker):
    """These consents have no record for the signed-in user; the rest are given."""
    def run(*types):
        mocker.patch.object(consent_service, 'check_consent',
                            side_effect=lambda _uid, kind: NEVER_ASKED if kind in types else GIVEN)
    return run


def _refused(response, consent_type):
    assert response.status_code == 403
    body = response.get_json()
    assert body['success'] is False
    assert body['error'] == 'CONSENT_REQUIRED'
    assert body['consent_type'] == consent_type


@pytest.mark.parametrize('path', ['/api/v1/chatbot/chat', '/api/v1/chatbot/chat/stream'])
def test_chat_needs_ai_consent(client, auth_csrf_headers, never_asked, path):
    never_asked('ai_processing')
    _refused(client.post(path, headers=auth_csrf_headers, json={'message': 'Hej'}), 'ai_processing')


def test_closing_a_chat_needs_ai_consent(client, auth_csrf_headers, never_asked):
    never_asked('ai_processing')
    with patch('src.routes.chatbot_routes.db', MagicMock()) as db:
        response = client.post('/api/v1/chatbot/session/close', headers=auth_csrf_headers, json={})
    _refused(response, 'ai_processing')
    db.collection.assert_not_called()


@pytest.mark.parametrize('path', ['/api/v1/voice/transcribe', '/api/v1/voice/analyze-emotion'])
def test_voice_needs_voice_consent(client, auth_csrf_headers, never_asked, path):
    never_asked('voice_processing')
    _refused(client.post(path, headers=auth_csrf_headers, json={'audio_data': 'AAAA'}), 'voice_processing')


def test_a_recording_needs_voice_consent(client, auth_csrf_headers, mock_auth_service,
                                         mock_firestore, mocker, never_asked):  # noqa: F811
    mocker.patch('src.routes.mood_routes.db', mock_firestore)
    mocker.patch.object(SubscriptionService, 'consume_quota', return_value={'mood_logs': 1})
    storage = mocker.patch('src.routes.mood_routes.firebase_storage')
    moods = mock_firestore.collection.return_value.document.return_value.collection.return_value
    moods.where.return_value.order_by.return_value.limit.return_value.stream.return_value = []
    never_asked('voice_processing')

    response = client.post('/api/mood/log', headers=auth_csrf_headers, content_type='multipart/form-data',
                           data={'audio': (BytesIO(b'voice'), 'voice.webm'), 'mood_text': ''})

    assert response.status_code == 403
    assert response.get_json()['error'] == 'CONSENT_REQUIRED'
    storage.bucket.assert_not_called()


def test_an_unreadable_consent_store_does_not_block(client, auth_csrf_headers, mocker):
    mocker.patch.object(consent_service, 'check_consent', side_effect=RuntimeError('firestore down'))
    response = client.post('/api/v1/voice/transcribe', headers=auth_csrf_headers, json={'audio_data': 'AAAA'})
    assert response.status_code != 403


def test_a_firestore_outage_inside_the_check_does_not_block(client, auth_csrf_headers, mocker):
    broken = MagicMock()
    broken.collection.side_effect = RuntimeError('firestore down')
    mocker.patch('src.services.consent_service.db', broken)
    response = client.post('/api/v1/voice/transcribe', headers=auth_csrf_headers, json={'audio_data': 'AAAA'})
    assert response.status_code != 403
