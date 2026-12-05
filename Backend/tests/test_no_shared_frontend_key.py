"""The backend has no key in common with the frontend.

Was: production refused to start without ENCRYPTION_KEY and told operators to
give it the same value as VITE_ENCRYPTION_KEY, which is built into the public
JavaScript. The backend used it to sign the pickles it loads, and kept dead
encrypt/decrypt helpers keyed on it.
Now: nothing in the backend reads ENCRYPTION_KEY. Pickles are signed with a
key derived from JWT_SECRET_KEY (utils/secure_pickle.py); the dedicated
HIPAA_, BACKUP_ and API_KEY_ encryption keys are unaffected. (SecurityService, which
signed CSRF tokens with the shared key, was never wired to a route and is removed.)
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
