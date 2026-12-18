"""Every query in the retention sweep has the composite index it needs.

Was: the nightly sweep finds old memories with
memories where user_id == uid and created_at < cutoff, but
firestore.indexes.json only declared memories (user_id ASC, created_at DESC).
A descending index cannot serve that query, so Firestore answered
"400 The query requires an index" for every user, and old memories were never
deleted. The mocked retention tests could not see it.
Now: firestore.indexes.json declares (equality field ASC, range field ASC) for
each equality-plus-range query the sweep runs, and this test reads the file
so a missing index fails here instead of in production.

Queries on users/{uid} subcollections filter on one field only and are served
by Firestore's automatic single-field indexes, so they are not listed.
"""
import json
from pathlib import Path

import pytest

INDEXES_FILE = Path(__file__).resolve().parents[2] / 'firestore.indexes.json'

# (collection, equality field, range field), as queried in
# src/services/data_retention_service.py.
RETENTION_QUERIES = [
    ('memories', 'user_id', 'created_at'),
    ('journal_entries', 'user_id', 'created_at'),
    ('insights', 'user_id', 'created_at'),
    ('notifications', 'userId', 'sentAt'),
    ('feedback', 'user_id', 'timestamp'),
    ('referrals', 'referrer_id', 'timestamp'),
]


def _declared_indexes():
    data = json.loads(INDEXES_FILE.read_text(encoding='utf-8'))
    return {
        (index['collectionGroup'], index.get('queryScope', 'COLLECTION'),
         tuple((field['fieldPath'], field.get('order')) for field in index['fields']))
        for index in data['indexes']
    }


@pytest.mark.parametrize('collection, equality_field, range_field', RETENTION_QUERIES)
def test_retention_query_has_an_ascending_composite_index(collection, equality_field, range_field):
    wanted = (collection, 'COLLECTION',
              ((equality_field, 'ASCENDING'), (range_field, 'ASCENDING')))
    assert wanted in _declared_indexes(), (
        f'firestore.indexes.json has no index {collection} '
        f'({equality_field} ASC, {range_field} ASC) for the retention sweep'
    )
