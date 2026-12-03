"""The insight scheduler leaves closed accounts alone.

Was: the daily job generated insights for every user active in the last
three days, and the push queue sent them, without looking at is_active; an
account closed today (is_active False, waiting for erasure) still had its
mood data analysed and got a push notification.
Now: closed accounts are skipped when insights are generated, and a pending
insight for one is retired as undeliverable.
"""
from unittest.mock import MagicMock, patch

from src.services.insight_scheduler import InsightNotificationScheduler as InsightScheduler


def _user(uid, data):
    doc = MagicMock()
    doc.id = uid
    doc.to_dict.return_value = data
    doc.exists = True
    return doc


def test_daily_insights_skip_closed_accounts():
    db = MagicMock()
    db.collection.return_value.where.return_value.limit.return_value.stream.return_value = [
        _user('open', {'is_active': True}),
        _user('closed', {'is_active': False}),
        _user('legacy', {}),
    ]
    generator = MagicMock()
    generator.generate_insights.return_value = []
    with patch('src.services.insight_scheduler.db', db), \
         patch('src.services.insight_scheduler.get_insight_generator', return_value=generator):
        InsightScheduler()._process_daily_insights()

    assert [c.args[0] for c in generator.generate_insights.call_args_list] == ['open', 'legacy']


def test_no_push_to_a_closed_account():
    db = MagicMock()
    db.collection.return_value.document.return_value.get.return_value = _user(
        'closed', {'is_active': False, 'fcmToken': 'token'},
    )
    with patch('src.services.insight_scheduler.db', db):
        outcome = InsightScheduler()._send_notification({'user_id': 'closed', 'message': 'Hej'})
    assert outcome == InsightScheduler.UNDELIVERABLE
