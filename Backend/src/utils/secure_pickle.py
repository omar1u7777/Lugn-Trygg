"""HMAC-verified pickle load/dump (OWASP A08:2021 — insecure deserialization).

Why
---
``pickle.loads`` executes arbitrary code during deserialization. Anything that
can write to a model directory — a mounted volume, a shared cache path, a
compromised artifact bucket, a build step that fetches models — therefore gets
remote code execution in the app process, which holds Firestore credentials.

``MLSentimentService`` already defended against this with an HMAC-SHA256
signature appended to the file, but the mitigation lived inside that one class,
so ``MoodPredictor`` (which unpickles a RandomForest and a StandardScaler from
``MODEL_PATH``) had no protection at all. This module is that defence extracted
so every pickle consumer can share it rather than each re-implementing it.

Format
------
``<pickle payload bytes><32-byte HMAC-SHA256 of payload>``

Key
---
HMAC-SHA256 of a fixed label under ``JWT_SECRET_KEY``, a secret only the
server has. It used to be the shared encryption key, which the setup told
operators to give the same value as the public frontend key: anyone could then
sign a pickle the server would load. When the secret is unset a random
per-process key is used, so on-disk caches fail verification and are rebuilt
— a loud, safe default rather than a silent one. Rotating the secret does the
same, once.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import pickle  # noqa: S403 — every load here is HMAC-verified first
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SIGNATURE_BYTES = 32


class PickleIntegrityError(Exception):
    """Raised when a pickle file's signature is missing or does not match."""


_cached_key: bytes | None = None


_KEY_LABEL = b"lugn-trygg/pickle-signing/v1"


def signing_key() -> bytes:
    """The pickle signing key, derived from the server secret (utils/server_keys)."""
    global _cached_key
    if _cached_key is None:
        from .server_keys import derive_server_key
        _cached_key = derive_server_key(_KEY_LABEL)
    return _cached_key


def reset_key_cache() -> None:
    """Drop the memoised key so tests can change JWT_SECRET_KEY between cases."""
    global _cached_key
    _cached_key = None


def sign_bytes(payload: bytes) -> bytes:
    """Return ``payload`` with its HMAC-SHA256 signature appended."""
    return payload + hmac.new(signing_key(), payload, hashlib.sha256).digest()


def dump_signed(obj: Any, path: str | Path) -> None:
    """Pickle ``obj`` to ``path`` with a trailing HMAC signature."""
    payload = pickle.dumps(obj)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(sign_bytes(payload))


def load_verified(path: str | Path) -> Any:
    """Load a signed pickle, verifying the signature BEFORE deserializing.

    Raises:
        PickleIntegrityError: file too small to carry a signature, or the
            signature does not match. The payload is never passed to
            ``pickle.loads`` in either case.
    """
    raw = Path(path).read_bytes()
    if len(raw) <= SIGNATURE_BYTES:
        raise PickleIntegrityError(f"{path}: too small to contain a signature")

    payload, stored_sig = raw[:-SIGNATURE_BYTES], raw[-SIGNATURE_BYTES:]
    expected_sig = hmac.new(signing_key(), payload, hashlib.sha256).digest()
    if not hmac.compare_digest(stored_sig, expected_sig):
        raise PickleIntegrityError(f"{path}: HMAC signature mismatch")

    return pickle.loads(payload)  # noqa: S301 — signature verified above
