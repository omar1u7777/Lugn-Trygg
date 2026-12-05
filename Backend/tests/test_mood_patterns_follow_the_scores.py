"""The patterns on the forecast tab (/analys) for someone with 30+ logs.

Was: the patterns were read from `valence`, the optional slider. A log
without it holds None, so for anyone with 30 logs who had skipped the slider
once, GET /advanced-mood/forecast?include_patterns=true ended in a 500
("unsupported operand type(s) for +: 'int' and 'NoneType'", seen in
production). The hours were UTC and the descriptions English sentences the
page showed as they came.
Now: patterns are read from the mood score every log has. Each pattern says
its hours in Swedish time (best_hour, worst_hour) or its best weekday
(best_weekday, 0 = Monday), and the page writes the sentence in Swedish.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

URL = '/api/v1/advanced-mood/forecast?include_patterns=true'
# A Monday in December: Stockholm is UTC+1.
START = datetime(2026, 11, 2, tzinfo=UTC)


def _doc(data):
    doc = MagicMock()
    doc.to_dict.return_value = data
    return doc


class _Moods:
    def __init__(self, entries):
        self._entries = entries
        self._limit = None

    def order_by(self, field, direction='ASCENDING'):
        return self

    def limit(self, count):
        self._limit = count
        return self

    def get(self):
        newest_first = sorted(self._entries, key=lambda e: e['timestamp'], reverse=True)
        return [_doc(e) for e in newest_first[:self._limit]]


def _patterns(client, entries):
    db = MagicMock()
    db.collection.return_value.document.return_value.collection.side_effect = lambda _name: _Moods(entries)
    with patch('src.routes.advanced_mood_routes.db', db), \
            patch('src.routes.advanced_mood_routes._get_contextual_data', return_value={}):
        response = client.get(URL)
    assert response.status_code == 200, response.get_json()
    return {p['type']: p for p in response.get_json()['data']['temporal_patterns']}


def _log(when, score):
    return {'score': score, 'valence': None, 'timestamp': when.isoformat()}


def test_mornings_better_than_evenings_without_the_valence_slider(client):
    # 08:00 UTC is 09:00 in Stockholm, 20:00 UTC is 21:00.
    entries = []
    for day in range(18):
        date = START + timedelta(days=day)
        entries.append(_log(date.replace(hour=8), 9))
        entries.append(_log(date.replace(hour=20), 3))

    circadian = _patterns(client, entries)['circadian']

    assert circadian['best_hour'] == 9
    assert circadian['worst_hour'] == 21
    assert 0 < circadian['strength'] <= 1


def test_the_best_weekday(client):
    entries = [
        _log((START + timedelta(days=day)).replace(hour=12), 9 if (START + timedelta(days=day)).weekday() == 1 else 4)
        for day in range(35)
    ]

    weekly = _patterns(client, entries)['weekly']

    assert weekly['best_weekday'] == 1
