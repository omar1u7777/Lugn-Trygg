"""What a person's notification settings allow. The one place that decides.

The fields, and who writes them:
  preferences.pushNotifications   the profile's push toggle (PUT /users/preferences)
  fcmToken                        the browser's push token (POST /notifications/fcm-token)
  dailyRemindersEnabled,          the daily reminder on the recommendations page
  reminderTime, lastReminderSent  (POST /notifications/settings); lastReminderSent
                                  is written by the scheduler
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from .push_token import push_token_of

LOCAL_TZ = ZoneInfo('Europe/Stockholm')
# A reminder is sent up to this long after its time, so an hour the scheduler
# missed still gets it, and a late one is not sent the next morning instead.
REMINDER_WINDOW = timedelta(hours=2)


def push_allowed(user_data: dict[str, Any] | None) -> bool:
    """True when we may push to this person.

    The profile toggle decides when it was set; otherwise having given the
    browser permission (a push token) is the choice. Never a closed account.
    """
    data = user_data or {}
    if data.get('is_active') is False or not push_token_of(data):
        return False
    choice = (data.get('preferences') or {}).get('pushNotifications')
    return choice if isinstance(choice, bool) else True


def _reminder_at(day: datetime, reminder_time: Any) -> datetime | None:
    try:
        hour, minute = (int(part) for part in str(reminder_time).split(':'))
        return day.replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        return None


def daily_reminder_due(user_data: dict[str, Any] | None, now: datetime) -> bool:
    """True when today's reminder should go out now and has not gone out yet."""
    data = user_data or {}
    if data.get('dailyRemindersEnabled') is not True or not push_allowed(data):
        return False
    local_now = now.astimezone(LOCAL_TZ)
    due_at = _reminder_at(local_now, data.get('reminderTime', '09:00'))
    if due_at is None or not due_at <= local_now < due_at + REMINDER_WINDOW:
        return False
    last = data.get('lastReminderSent')
    if isinstance(last, str):
        try:
            last = datetime.fromisoformat(last)
        except ValueError:
            last = None
    if isinstance(last, datetime) and last.tzinfo is not None:
        return last.astimezone(LOCAL_TZ).date() != local_now.date()
    return True
