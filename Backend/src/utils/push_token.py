"""The push-notification token on a user document.

The app saves it as `fcmToken` (POST /notifications/fcm-token). Everything
that sends a push read `fcm_token`, so a token the app had registered was
never found. Readers go through here; the older name is still accepted for
documents that have it.
"""

from __future__ import annotations

from typing import Any


def push_token_of(user_data: dict[str, Any] | None) -> str | None:
    data = user_data or {}
    token = data.get('fcmToken') or data.get('fcm_token')
    return token if isinstance(token, str) and token else None
