"""The retention sweep deletes old memories, with their files.

Was: the sweep looked for memories under users/{uid}/memories, which
nothing writes. Memories are kept in the top-level 'memories' collection
(field user_id), so they were never deleted however old, and their
recordings and photos stayed in the bucket. The two writers also store the
time differently: the journal page as a Firestore timestamp, the old audio
upload as an ISO string, and Firestore compares only like with like.
Now: the sweep queries 'memories' by user_id with both kinds of cutoff,
deletes each old memory and every file it names.
"""
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from src.services import data_retention_service as drs

UID = 'testuser1234567890ab'


def _memory(doc_id, **data):
    doc = MagicMock()
    doc.id = doc_id
    doc.to_dict.return_value = {'user_id': UID, **data}
    return doc


def test_old_memories_and_their_files_are_deleted():
    new_style = _memory('m1', created_at=datetime(2018, 1, 1, tzinfo=UTC),
                        media={'audio': f'memories/{UID}/a.webm', 'photos': [f'memories/{UID}/p.jpg']})
    old_style = _memory('m2', created_at='2018-01-01T00:00:00+00:00',
                        file_path=f'memories_{UID}_20180101000000.mp3')
    queries = []

    class Query:
        def __init__(self, filters=()):
            self.filters = filters

        def where(self, filter):
            return Query(self.filters + ((filter.field_path, filter.op_string, filter.value),))

        def stream(self, **_kwargs):
            queries.append(self.filters)
            cutoff = self.filters[-1][2]
            return iter([new_style] if isinstance(cutoff, datetime) else [old_style])

    db = MagicMock()
    db.collection.side_effect = lambda name: Query() if name == 'memories' else MagicMock()
    bucket = MagicMock()
    storage = MagicMock()
    storage.bucket.return_value = bucket

    with patch.object(drs, 'db', db), patch('firebase_admin.storage', storage):
        deleted = drs.DataRetentionService()._delete_expired_data(UID, 'memories', 2555)

    assert deleted == 2
    assert all(f[0] == ('user_id', '==', UID) for f in queries)
    assert {type(f[1][2]) for f in queries} == {datetime, str}
    deleted_files = sorted(c.args[0] for c in bucket.blob.call_args_list)
    assert deleted_files == sorted([
        f'memories/{UID}/a.webm', f'memories/{UID}/p.jpg', f'memories/{UID}/p_thumb.jpg',
        f'memories_{UID}_20180101000000.mp3',
    ])
    db.collection.assert_any_call('memories')
