"""Tests for src/utils/secure_pickle.py.

pickle.loads executes arbitrary code, so anything able to write to a model
directory gets RCE in a process holding Firestore credentials. MoodPredictor
loaded two .pkl files from MODEL_PATH with no verification at all while
MLSentimentService already had an HMAC guard; this module is that guard
extracted so both share it.
"""

import hashlib
import hmac
import pickle

import pytest

from src.utils import secure_pickle
from src.utils.secure_pickle import (
    PickleIntegrityError,
    dump_signed,
    load_verified,
    sign_bytes,
)


@pytest.fixture(autouse=True)
def _fixed_key(monkeypatch):
    """Pin the server secret the signing key comes from."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-server-secret-for-signing-pickles")
    secure_pickle.reset_key_cache()
    yield
    secure_pickle.reset_key_cache()


def test_round_trip(tmp_path):
    path = tmp_path / "model.pkl"
    payload = {"weights": [1, 2, 3], "version": "1.0.0"}

    dump_signed(payload, path)

    assert load_verified(path) == payload


def test_rejects_unsigned_pickle(tmp_path):
    """A plain pickle.dump — what the old MoodPredictor path loaded blindly."""
    path = tmp_path / "unsigned.pkl"
    path.write_bytes(pickle.dumps({"weights": [1, 2, 3]}))

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


def test_rejects_tampered_payload(tmp_path):
    path = tmp_path / "model.pkl"
    dump_signed({"weights": [1, 2, 3]}, path)

    raw = bytearray(path.read_bytes())
    raw[0] ^= 0xFF  # flip a bit in the payload, leave the signature intact
    path.write_bytes(bytes(raw))

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


def test_rejects_tampered_signature(tmp_path):
    path = tmp_path / "model.pkl"
    dump_signed({"weights": [1, 2, 3]}, path)

    raw = bytearray(path.read_bytes())
    raw[-1] ^= 0xFF
    path.write_bytes(bytes(raw))

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


def test_rejects_file_too_small_to_hold_a_signature(tmp_path):
    path = tmp_path / "tiny.pkl"
    path.write_bytes(b"short")

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


def test_never_deserializes_before_verifying(tmp_path, monkeypatch):
    """The signature check must gate pickle.loads, not follow it."""
    path = tmp_path / "unsigned.pkl"
    path.write_bytes(pickle.dumps({"weights": [1]}))

    called = False

    def _tripwire(*_args, **_kwargs):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(secure_pickle.pickle, "loads", _tripwire)

    with pytest.raises(PickleIntegrityError):
        load_verified(path)

    assert called is False, "pickle.loads ran on an unverified payload"


def test_signature_changes_with_key(tmp_path, monkeypatch):
    payload = pickle.dumps({"a": 1})
    first = sign_bytes(payload)

    monkeypatch.setenv("JWT_SECRET_KEY", "a-completely-different-secret")
    secure_pickle.reset_key_cache()
    second = sign_bytes(payload)

    assert first != second


def test_file_signed_with_another_key_is_rejected(tmp_path, monkeypatch):
    path = tmp_path / "model.pkl"
    dump_signed({"weights": [1, 2, 3]}, path)

    monkeypatch.setenv("JWT_SECRET_KEY", "rotated-secret")
    secure_pickle.reset_key_cache()

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


# ENCRYPTION_KEY was also the signing key, and the setup told operators to
# give it the same value as VITE_ENCRYPTION_KEY, which is in the public
# bundle: anyone could sign a pickle that the server would then load.
# The key now comes from a server-only secret.

def test_the_public_frontend_key_cannot_sign_a_pickle(tmp_path, monkeypatch):
    public_key = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2"
    monkeypatch.setenv("ENCRYPTION_KEY", public_key)
    secure_pickle.reset_key_cache()
    payload = pickle.dumps({"weights": [6, 6, 6]})
    path = tmp_path / "model.pkl"
    path.write_bytes(payload + hmac.new(public_key.encode(), payload, hashlib.sha256).digest())

    with pytest.raises(PickleIntegrityError):
        load_verified(path)


def test_the_signing_key_is_not_the_server_secret_itself(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "server-secret")
    secure_pickle.reset_key_cache()
    assert secure_pickle.signing_key() != b"server-secret"
    assert len(secure_pickle.signing_key()) == 32


def test_the_sentiment_model_is_signed_with_the_same_key(monkeypatch):
    from src.services.ml_sentiment_service import MLSentimentService

    monkeypatch.setenv("ENCRYPTION_KEY", "a-public-value")
    secure_pickle.reset_key_cache()
    assert MLSentimentService._build_hmac_key() == secure_pickle.signing_key()
