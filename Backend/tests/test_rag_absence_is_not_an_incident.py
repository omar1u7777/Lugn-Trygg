"""RAG without sentence-transformers is the expected state, not an incident.

Was: production has no sentence-transformers by design (it is too large for
the 512 MB instance), yet every worker start reported DEGRADED_FALLBACK at
ERROR level, which Sentry turned into an open issue (LUGN-TRYGG-BACKEND-5)
after each deploy.
Now: a missing library is one warning. An installed library whose model
failed to load is still reported as a degraded feature.
"""
from unittest.mock import patch

from src.services import rag_service


def _start(available, model_loads=True):
    with patch.object(rag_service, 'SENTENCE_TRANSFORMERS_AVAILABLE', available), \
            patch.object(rag_service, 'SentenceTransformer',
                         side_effect=None if model_loads else RuntimeError('download failed'), create=True), \
            patch('src.utils.telemetry.telemetry.degraded') as degraded:
        rag_service.RAGService()
    return degraded


def test_no_library_is_not_reported_as_degraded():
    assert not _start(available=False).called


def test_a_model_that_failed_to_load_is_reported():
    assert _start(available=True, model_loads=False).called
