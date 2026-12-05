"""Keys only the server has, derived from JWT_SECRET_KEY.

Each use gets its own key: HMAC-SHA256 of a fixed label under the secret, so
a key leaking from one use reveals neither the secret nor the other keys.
These replace the shared encryption key, which the setup told operators to
give the same value as the public frontend key.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os

logger = logging.getLogger(__name__)

_random_fallbacks: dict[bytes, bytes] = {}


def derive_server_key(label: bytes) -> bytes:
    """32 bytes for this label. Without JWT_SECRET_KEY: random, per process."""
    secret = os.getenv("JWT_SECRET_KEY", "")
    if secret:
        return hmac.new(secret.encode(), label, hashlib.sha256).digest()
    if label not in _random_fallbacks:
        logger.warning("JWT_SECRET_KEY is not set; using a random per-process key for %s", label.decode())
        _random_fallbacks[label] = os.urandom(32)
    return _random_fallbacks[label]
