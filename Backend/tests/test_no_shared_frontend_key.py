"""The backend has no key in common with the frontend.

Was: production refused to start without ENCRYPTION_KEY and told operators to
give it the same value as VITE_ENCRYPTION_KEY, which is built into the public
JavaScript. The backend used it to sign the pickles it loads, and kept dead
encrypt/decrypt helpers keyed on it.
Now: nothing in the backend reads ENCRYPTION_KEY. Pickles are signed with a
key derived from JWT_SECRET_KEY (utils/secure_pickle.py); the dedicated
HIPAA_, BACKUP_ and API_KEY_ encryption keys are unaffected.
"""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / 'src'
BARE_KEY = re.compile(r'(?<![A-Z_])ENCRYPTION_KEY\b')


def test_no_source_file_reads_the_shared_key():
    offenders = [
        f'{path.relative_to(SRC)}:{number}'
        for path in SRC.rglob('*.py')
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1)
        if BARE_KEY.search(line)
    ]
    assert offenders == []


def _service():
    from unittest.mock import MagicMock

    from src.services.security_service import SecurityService
    return SecurityService(MagicMock())


def test_a_csrf_token_signed_with_the_public_key_is_refused(monkeypatch):
    import hashlib
    import hmac
    import time

    public_key = 'a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2'
    # Production read the value once, at import, into the config module.
    monkeypatch.setenv('ENCRYPTION_KEY', public_key)
    monkeypatch.setattr('src.services.security_service.ENCRYPTION_KEY', public_key, raising=False)
    stamp = str(int(time.time()))
    forged = f"{stamp}:{hmac.new(public_key.encode(), f'session-1:{stamp}'.encode(), hashlib.sha256).hexdigest()}"

    result, _error = _service().validate_csrf_token(forged, 'session-1')
    assert result is False


def test_a_csrf_token_from_the_server_is_accepted():
    service = _service()
    token, _error = service.generate_csrf_token('session-1')
    result, _error = service.validate_csrf_token(token, 'session-1')
    assert result is True
