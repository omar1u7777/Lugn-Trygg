"""The backend does not install Pinecone, and RAG starts without it.

Was: requirements.txt installed pinecone 9.1.0, whose code paths here call
pinecone.init() and pinecone.list_indexes(); those were removed from the
library long before 9.x, so the Pinecone path could never run, and
production has no PINECONE_API_KEY. All the dependency did was pull in
orjson, which pip-audit fails on (PYSEC-2026-4403..4406, no fixed version).
Now: pinecone is not installed; both RAG services already treat the import
failing as "use Firestore", which is how production runs.
"""
import builtins
import importlib
import re
from pathlib import Path

REQUIREMENTS = Path(__file__).resolve().parents[1] / 'requirements.txt'


def test_pinecone_is_not_a_dependency():
    names = [re.split(r'[=<>!~\[ ]', line.strip(), maxsplit=1)[0].lower()
             for line in REQUIREMENTS.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith('#')]
    assert 'pinecone' not in names and 'pinecone-client' not in names


def test_rag_falls_back_to_firestore_without_pinecone(monkeypatch):
    real_import = builtins.__import__

    def no_pinecone(name, *args, **kwargs):
        if name == 'pinecone' or name.startswith('pinecone.'):
            raise ImportError('pinecone is not installed')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', no_pinecone)
    from src.services import rag_service
    module = importlib.reload(rag_service)
    try:
        assert module.PINECONE_AVAILABLE is False
        assert module.VectorStore(use_pinecone=True).use_pinecone is False
    finally:
        monkeypatch.setattr(builtins, '__import__', real_import)
        importlib.reload(rag_service)
