"""The community's size is the number of accounts, not the length of a top-20 list.

/social showed "20 aktiva community-medlemmar" for everyone: it counted the
entries on the XP leaderboard, which returns at most 20. GET
/leaderboard/community-size counts the accounts that are not closed.
"""

from unittest.mock import MagicMock, patch


def test_the_community_size_is_the_number_of_open_accounts(client, auth_headers):
    db = MagicMock()
    total, closed = MagicMock(value=140), MagicMock(value=3)
    db.collection.return_value.count.return_value.get.return_value = [[total]]
    db.collection.return_value.where.return_value.count.return_value.get.return_value = [[closed]]

    with patch('src.routes.leaderboard_routes.db', db):
        response = client.get('/api/v1/leaderboard/community-size', headers=auth_headers)

    assert response.status_code == 200
    assert response.get_json()['data'] == {'members': 137}
    db.collection.assert_called_with('users')


def test_an_unknown_size_is_said_to_be_unknown(client, auth_headers):
    db = MagicMock()
    db.collection.return_value.count.side_effect = RuntimeError('no index')

    with patch('src.routes.leaderboard_routes.db', db):
        response = client.get('/api/v1/leaderboard/community-size', headers=auth_headers)

    assert response.get_json()['data'] == {'members': None}
