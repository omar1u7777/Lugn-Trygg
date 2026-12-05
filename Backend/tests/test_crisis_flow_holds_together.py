"""Three places where the crisis flow could fail without anyone knowing.

- The e-mail to an emergency contact put the contact's name, the user's name
  and the detected indicators straight into HTML. All three come from what a
  user typed, so a profile name could rewrite the message a contact receives.
- The app saves a push token as `fcmToken`; the insight scheduler and the
  crisis escalation read `fcm_token`. A token registered by the app was never
  found, so no push was ever sent. Tests wrote `fcm_token` into their own
  mocks and never met what the app writes.
- A failed risk assessment returned None, the same answer as "no risk", with
  one log line. A crisis signal that could not be assessed now raises a
  critical alert for a person to follow up.
"""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.services import crisis_signal
from src.services.crisis_escalation import CrisisEscalationService
from src.utils.push_token import push_token_of


def _sent_html(to_name, user_name, indicators):
    service = CrisisEscalationService.__new__(CrisisEscalationService)
    sent = {}

    def capture(message):
        sent['message'] = message
        return SimpleNamespace(status_code=202)

    service._sendgrid_send_message = capture
    service.from_email = 'noreply@example.com'
    alert = SimpleNamespace(risk_level='high', risk_score=0.8, timestamp=datetime.now(UTC),
                            detected_indicators=indicators, user_id='u')
    with patch('src.services.crisis_escalation.Mail', side_effect=lambda **kw: kw, create=True), \
            patch('src.services.crisis_escalation.Content', side_effect=lambda kind, body: body, create=True), \
            patch('src.services.crisis_escalation.Email', side_effect=lambda *a, **k: a, create=True), \
            patch('src.services.crisis_escalation.To', side_effect=lambda *a, **k: a, create=True):
        asyncio.run(service._send_contact_email('c@example.com', to_name, alert, user_name))
    return sent['message']


def test_names_and_indicators_cannot_add_markup_to_the_crisis_email():
    message = _sent_html('<b>Kim</b>', 'Sam<script>alert(1)</script>', ['<img src=x onerror=1>'])
    html = message['html_content']

    assert '<script>' not in html and '<img src=x' not in html and '<b>Kim</b>' not in html
    assert '&lt;script&gt;' in html and 'Kim' in html


def test_a_name_cannot_add_a_line_to_the_subject():
    message = _sent_html('Kim', 'Sam\r\nBcc: someone@example.com', [])

    assert '\n' not in message['subject'] and '\r' not in message['subject']


# ── push token ──────────────────────────────────────────────────────────────

def test_the_token_the_app_saves_is_the_token_that_is_read():
    assert push_token_of({'fcmToken': 'token-from-the-app'}) == 'token-from-the-app'


def test_a_token_stored_under_the_older_name_is_still_read():
    assert push_token_of({'fcm_token': 'older'}) == 'older'
    assert push_token_of({}) is None and push_token_of(None) is None


def test_every_reader_of_the_token_goes_through_the_one_function():
    import pathlib

    src = pathlib.Path(__file__).resolve().parents[1] / 'src'
    readers = [path.relative_to(src).as_posix() for path in src.rglob('*.py')
               if ".get('fcm_token')" in path.read_text() and path.name != 'push_token.py']

    assert readers == []


# ── an assessment that fails ────────────────────────────────────────────────

def test_a_crisis_signal_that_cannot_be_assessed_raises_a_critical_alert(mocker):
    service = mocker.patch('src.services.crisis_intervention.crisis_intervention_service')
    service.assess_crisis_risk.side_effect = RuntimeError('model down')
    critical = mocker.patch('src.services.crisis_signal.telemetry.critical')

    result = crisis_signal.escalate_if_in_crisis('user-1', 'jag vill dö', 'mood_log', mood_score=1)

    assert result is None
    critical.assert_called_once()
    assert critical.call_args.args[0] == 'crisis_assessment_failed'
    assert critical.call_args.kwargs['source'] == 'mood_log'


def test_no_alert_when_there_was_nothing_to_assess(mocker):
    critical = mocker.patch('src.services.crisis_signal.telemetry.critical')

    assert crisis_signal.escalate_if_in_crisis('user-1', 'en bra dag', 'mood_log', mood_score=8) is None
    critical.assert_not_called()
