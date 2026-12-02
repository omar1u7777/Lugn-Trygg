"""An empty week is answered in Swedish, with how many logs there are in all.

With no logs in the last seven days GET /mood/weekly-analysis answered
"Start logging your mood to get personal insights!", in English, to someone
with 129 logs. It now says there were none this week and how many there are.
"""

from unittest.mock import MagicMock, patch


def _db(total):
    db = MagicMock()
    moods = db.collection.return_value.document.return_value.collection.return_value
    moods.where.return_value.order_by.return_value.limit.return_value.stream.return_value = []
    count = MagicMock()
    count.value = total
    moods.count.return_value.get.return_value = [[count]]
    return db


def test_an_empty_week_is_answered_in_swedish_with_the_total(client, auth_headers):
    with patch('src.routes.mood_routes.db', _db(129)):
        data = client.get('/api/v1/mood/weekly-analysis', headers=auth_headers).get_json()['data']

    assert data['totalMoods'] == 0
    assert data['totalLogged'] == 129
    assert 'Inga humörloggar de senaste 7 dagarna' in data['insights']
    assert 'Start logging' not in data['insights']
    assert 'confidence' not in data
