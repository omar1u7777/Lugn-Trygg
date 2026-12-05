"""Startup warnings in production say what is actually true.

Was: every start in production logged "[B4] OPENAI_API_KEY is not set ...
AI chat uses keyword-matching", though chat runs on Azure OpenAI
(AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT), which works. And
"GDPR WARNING: Storage bucket should be in EU region" was logged whenever
the bucket *name* lacked "europe-west", which a bucket name never has, so
it said nothing about where the files are.
Now: the AI warning appears only when neither Azure OpenAI nor OpenAI is
configured. The storage warning reads the bucket's real location and
appears only when that is outside the EU (or names the location it could
not read).
"""
import logging
from unittest.mock import MagicMock

import pytest

from src.utils import storage_location
from src.services import ai_service

B4 = '[B4] OPENAI_API_KEY is not set'


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setattr(ai_service, '_IS_PRODUCTION', True)
    for name in ('OPENAI_API_KEY', 'AZURE_OPENAI_API_KEY', 'AZURE_OPENAI_ENDPOINT'):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def _start(caplog):
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        ai_service.AIServices()
    return caplog.text


def test_no_ai_warning_when_azure_openai_is_configured(production, caplog):
    production.setenv('AZURE_OPENAI_API_KEY', 'k')
    production.setenv('AZURE_OPENAI_ENDPOINT', 'https://example.openai.azure.com')

    assert B4 not in _start(caplog)


def test_the_ai_warning_when_nothing_is_configured(production, caplog):
    assert 'No AI provider is configured' in _start(caplog)


def _bucket_warnings(bucket, monkeypatch):
    # The app's logging setup does not pass this logger on to caplog.
    log = MagicMock()
    monkeypatch.setattr(storage_location, 'logger', log)
    storage_location.warn_if_bucket_outside_eu(bucket)
    return ' '.join(str(call.args) for call in log.warning.call_args_list)


@pytest.mark.parametrize('location, warned', [
    ('EUROPE-WEST1', False),
    ('EU', False),
    ('EUROPE-NORTH1', False),
    ('US', True),
    ('NAM5', True),
])
def test_the_storage_warning_follows_the_buckets_real_location(location, warned, monkeypatch):
    text = _bucket_warnings(MagicMock(location=location), monkeypatch)

    assert ('outside the EU' in text) is warned


def test_a_location_that_cannot_be_read_is_said_as_such(monkeypatch):
    bucket = MagicMock()
    bucket.reload.side_effect = RuntimeError('forbidden')

    text = _bucket_warnings(bucket, monkeypatch)

    assert 'could not be read' in text
    assert 'outside the EU' not in text
