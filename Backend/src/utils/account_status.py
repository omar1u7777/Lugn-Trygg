"""Accounts closed while their access tokens are still valid.

An access token is a signed claim that lives for ACCESS_TOKEN_EXPIRES and is
checked without a database read. Closing an account revokes the refresh
sessions, so no new access token can be issued, but one already issued would
keep working until it expires. This remembers the closed account for that
long, so the token check can refuse it at no cost per request.

Kept in the worker's memory: the entry only has to outlive one access token,
and after a restart the refresh check, which reads the profile, still refuses
the account.
"""

from __future__ import annotations

import threading
import time

_closed: dict[str, float] = {}
_lock = threading.Lock()


def _lifetime_seconds() -> float:
    from src.config import ACCESS_TOKEN_EXPIRES
    return ACCESS_TOKEN_EXPIRES.total_seconds() + 60


def mark_account_closed(user_id: str) -> None:
    """Refuse this account's access tokens from now until the last could expire."""
    now = time.monotonic()
    with _lock:
        for uid in [uid for uid, until in _closed.items() if until <= now]:
            del _closed[uid]
        _closed[user_id] = now + _lifetime_seconds()


def clear_account_closed(user_id: str) -> None:
    """Accept this account's tokens again (a closing that did not go through)."""
    with _lock:
        _closed.pop(user_id, None)


def is_account_closed(user_id: str) -> bool:
    until = _closed.get(user_id)
    return until is not None and until > time.monotonic()


def reset() -> None:
    with _lock:
        _closed.clear()
