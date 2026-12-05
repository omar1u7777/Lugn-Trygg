"""Notification settings decide what is sent, and daily reminders are sent.

Was: the settings were written to four places and read from none. The
profile's push toggle (preferences.pushNotifications) did not stop insight
pushes; the scheduler checked `insights_enabled`, which nothing writes. The
recommendations page turned on "a reminder every day at 09:00"
(dailyRemindersEnabled, reminderTime) and nothing ever sent it.
Now: one rule (utils/notification_prefs.py) says whether push is allowed:
the profile toggle when it was set, otherwise whether the browser gave a
push token, never for a closed account. Insight pushes follow it, and the
scheduler sends the daily reminder within two hours after its time in
Europe/Stockholm, once a day.
"""
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest

from src.services.insight_scheduler import InsightNotificationScheduler as Scheduler
from src.utils.notification_prefs import daily_reminder_due, push_allowed

TOKEN = {'fcmToken': 'device-token'}
# 07:30 UTC is 08:30 in Stockholm in December.
NOW = datetime(2026, 12, 5, 7, 30, tzinfo=UTC)


@pytest.mark.parametrize('user, allowed', [
    ({**TOKEN}, True),
    ({**TOKEN, 'preferences': {'pushNotifications': True}}, True),
    ({**TOKEN, 'preferences': {'pushNotifications': False}}, False),
    ({'preferences': {'pushNotifications': True}}, False),
    ({**TOKEN, 'is_active': False}, False),
])
def test_push_allowed(user, allowed):
    assert push_allowed(user) is allowed


def _reminder_user(**extra):
    return {**TOKEN, 'dailyRemindersEnabled': True, 'reminderTime': '08:00', **extra}


@pytest.mark.parametrize('user, due', [
    (_reminder_user(), True),
    (_reminder_user(reminderTime='09:00'), False),
    (_reminder_user(reminderTime='06:00'), False),
    (_reminder_user(dailyRemindersEnabled=False), False),
    (_reminder_user(lastReminderSent='2026-12-05T07:05:00+00:00'), False),
    (_reminder_user(lastReminderSent='2026-12-04T07:05:00+00:00'), True),
    (_reminder_user(preferences={'pushNotifications': False}), False),
    (_reminder_user(reminderTime='kl 8'), False),
])
def test_daily_reminder_due(user, due):
    assert daily_reminder_due(user, NOW) is due


def test_an_insight_is_not_pushed_to_someone_who_turned_push_off():
    db = MagicMock()
    db.collection.return_value.document.return_value.get.return_value = MagicMock(
        exists=True, to_dict=lambda: {**TOKEN, 'preferences': {'pushNotifications': False}},
    )
    with patch('src.services.insight_scheduler.db', db), \
         patch('firebase_admin.messaging.send') as send:
        outcome = Scheduler()._send_notification({'user_id': 'u1', 'message': 'Hej'})
    assert outcome == Scheduler.UNDELIVERABLE
    send.assert_not_called()


def _user_doc(uid, data):
    doc = MagicMock()
    doc.id = uid
    doc.to_dict.return_value = data
    return doc


def test_daily_reminders_are_sent_to_those_due_and_recorded():
    db = MagicMock()
    users = db.collection.return_value
    users.where.return_value.order_by.return_value.limit.return_value.stream.return_value = [
        _user_doc('due', _reminder_user()),
        _user_doc('later', _reminder_user(reminderTime='20:00')),
        _user_doc('push-off', _reminder_user(preferences={'pushNotifications': False})),
    ]
    with patch('src.services.insight_scheduler.db', db), \
         patch('firebase_admin.messaging.send') as send:
        sent = Scheduler()._send_daily_reminders(now=NOW)

    assert sent == 1
    assert send.call_count == 1
    assert send.call_args.args[0].token == 'device-token'
    users.document.assert_called_with('due')
    update = users.document.return_value.update.call_args.args[0]
    assert update['lastReminderSent'] == NOW.isoformat()


def test_the_profile_shows_push_as_it_is(client, auth_headers, mocker):
    db = MagicMock()
    db.collection.return_value.document.return_value.get.return_value = MagicMock(
        exists=True, to_dict=lambda: {'email': 'a@example.test', **TOKEN, 'preferences': {'emailNotifications': True}},
    )
    mocker.patch('src.routes.users_routes.db', db)

    profile = client.get('/api/v1/users/profile', headers=auth_headers).get_json()['data']['profile']

    assert profile['preferences']['pushNotifications'] is True
    assert profile['preferences']['emailNotifications'] is True


def test_daily_reminders_reach_everyone_past_the_first_batch(monkeypatch):
    # The query read the first REMINDER_BATCH users with reminders on and
    # filtered in code, so with more than that nobody after them was reached.
    monkeypatch.setattr(Scheduler, 'REMINDER_BATCH', 2)
    pages = [
        [_user_doc('a', _reminder_user(reminderTime='20:00')), _user_doc('b', _reminder_user(reminderTime='20:00'))],
        [_user_doc('c', _reminder_user())],
    ]
    db = MagicMock()
    query = db.collection.return_value.where.return_value.order_by.return_value

    def page(start_after=None):
        index = 0 if start_after is None else 1 + [p[-1] for p in pages].index(start_after)
        result = MagicMock()
        result.stream.return_value = pages[index] if index < len(pages) else []
        return result
    query.limit.return_value.stream.return_value = pages[0]
    query.start_after.side_effect = lambda doc: MagicMock(limit=lambda _n: page(doc))

    with patch('src.services.insight_scheduler.db', db), \
         patch('firebase_admin.messaging.send') as send:
        sent = Scheduler()._send_daily_reminders(now=NOW)

    assert sent == 1
    assert send.call_count == 1
    db.collection.return_value.document.assert_called_with('c')
