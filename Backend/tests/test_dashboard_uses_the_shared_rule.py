"""The dashboard's average and streak are the shared rule's, over every log.

The dashboard read the newest 100 logs and converted older entries with its
own copy of the rule; Data Storytelling read all of them and did not convert.
With 129 logs the two could not agree. Both now use mood_stats over all logs.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

from src.routes import dashboard_routes
from src.utils.mood_stats import mood_stats

USER = 'testuser1234567890ab'
NOW = datetime.now(UTC)


def _doc(data):
    doc = MagicMock()
    doc.id = f"mood-{data['timestamp']}"
    doc.to_dict.return_value = data
    return doc


class _Moods:
    def __init__(self, entries):
        self._entries = entries
        self._limit = None

    def order_by(self, *_a, **_k):
        return self

    def where(self, *_a, **_k):
        return self

    def limit(self, n):
        self._limit = n
        return self

    def count(self):
        result = MagicMock()
        result.value = len(self._entries)
        return MagicMock(get=MagicMock(return_value=[[result]]))

    def get(self):
        return list(self.stream())

    def stream(self, **_k):
        ordered = sorted(self._entries, key=lambda e: e['timestamp'], reverse=True)
        return iter([_doc(e) for e in ordered[: self._limit]])


def test_the_dashboard_average_and_streak_match_the_shared_rule(client, auth_headers):
    # 129 logs: the newest 29 are high, the 100 before them low, and some are
    # older entries on the sentiment scale.
    entries = [{'score': 9, 'timestamp': (NOW - timedelta(hours=6 * i)).isoformat()} for i in range(29)]
    entries += [{'score': 0.2 if i % 10 == 0 else 2, 'timestamp': (NOW - timedelta(days=10 + i)).isoformat()}
                for i in range(100)]
    user = MagicMock()
    user.get.return_value = MagicMock(exists=True, to_dict=lambda: {'wellnessGoals': []})
    user.collection.side_effect = lambda name: _Moods(entries) if name == 'moods' else _Moods([])
    db = MagicMock()
    db.collection.side_effect = lambda name: MagicMock(document=MagicMock(return_value=user)) if name == 'users' else _Moods([])
    dashboard_routes._dashboard_cache.clear()

    with patch.object(dashboard_routes, 'db', db):
        data = client.get(f'/api/v1/dashboard/{USER}/summary', headers=auth_headers).get_json()['data']

    expected = mood_stats(entries)
    assert data['totalMoods'] == 129
    assert data['averageMood'] == expected['average']
    assert data['streakDays'] == expected['streak']
