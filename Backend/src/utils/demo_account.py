"""The shared demo account behind "Testa demo".

Its e-mail and password live only in the server's environment; the browser
never sees them. Every visitor uses the same account, so a demo session may
read but not write: a note or chat message one visitor typed would otherwise
be shown to the next.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

WRITE_METHODS = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})

# Writes a demo session still needs: ending or renewing the session itself.
ALLOWED_WRITE_PATHS = frozenset({
    '/api/v1/auth/logout',
    '/api/v1/auth/refresh',
    '/api/auth/logout',
    '/api/auth/refresh',
})


@dataclass(frozen=True)
class DemoSettings:
    email: str
    password: str
    user_id: str


def demo_settings() -> DemoSettings | None:
    """The demo account, or None when demo login is off or not fully set up."""
    if os.getenv('DEMO_LOGIN_ENABLED', '').strip().lower() not in ('1', 'true', 'yes'):
        return None
    email = os.getenv('DEMO_EMAIL', '').strip().lower()
    password = os.getenv('DEMO_PASSWORD', '')
    user_id = os.getenv('DEMO_USER_ID', '').strip()
    if not (email and password and user_id):
        return None
    return DemoSettings(email=email, password=password, user_id=user_id)


def is_demo_user(user_id: str | None) -> bool:
    settings = demo_settings()
    return bool(settings and user_id and user_id == settings.user_id)


def blocks_write(user_id: str | None, method: str, path: str) -> bool:
    """True when this request would change the shared demo account."""
    if method.upper() not in WRITE_METHODS:
        return False
    if path.rstrip('/') in ALLOWED_WRITE_PATHS:
        return False
    return is_demo_user(user_id)
