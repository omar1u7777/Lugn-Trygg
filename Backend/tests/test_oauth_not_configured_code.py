"""A provider without OAuth credentials is answered with a code the app can act on.

The answer was SERVICE_UNAVAILABLE with a sentence about the .env file, which
the page showed as it came. OAUTH_NOT_CONFIGURED lets the page show a
labelled demo sync instead.
"""

from unittest.mock import patch


def test_an_unconfigured_provider_is_named_as_such(client, auth_headers):
    with patch('src.routes.integration_routes.oauth_service.validate_config', return_value=False):
        response = client.get('/api/v1/integration/oauth/google_fit/authorize', headers=auth_headers)

    body = response.get_json()
    assert response.status_code == 503
    assert body['error'] == 'OAUTH_NOT_CONFIGURED'
    assert '.env' not in body['message']
