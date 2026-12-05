"""Closing an account ends every way into it.

DELETE /auth/delete-account disabled the Firebase sign-in, marked the profile
inactive and cleared this browser's refresh cookie. It did not revoke the
stored refresh sessions, the refresh check never looked at whether the account
was still open, and neither did the access-token check: a token held on
another device kept working and kept renewing itself for an account the
person had been told was closed. The paid subscription could go on too,
because the Stripe customer id was read from the top of the user document
while the webhook stores it under `subscription`.

DELETE /privacy/delete erased everything at once on a signed-in token and a
fixed phrase, with no password: a way round both the password check and the
30-day grace period of the route above.
"""

from unittest.mock import MagicMock, patch

import pytest

from src.services.auth_service import AuthService
from src.utils import account_status

USER_ID = 'testuser1234567890ab'
DELETE_URL = f'/api/auth/delete-account/{USER_ID}'
PURGE_URL = f'/api/privacy/delete/{USER_ID}?confirm=delete%20my%20data'


def _db(user_fields):
    db = MagicMock()
    doc = db.collection.return_value.document.return_value
    doc.get.return_value.exists = True
    doc.get.return_value.to_dict.return_value = user_fields
    return db


@pytest.fixture(autouse=True)
def _forget_closed_accounts():
    account_status.reset()
    yield
    account_status.reset()


@pytest.fixture
def close_account(client, auth_headers):
    """Close the test user's account with a correct password."""
    def run(user_fields):
        user = MagicMock(email='t@t.com')
        with patch('src.routes.auth_routes.AuthService.verify_user_identity', return_value=(user, None)), \
                patch('src.routes.auth_routes._verify_current_password', return_value=True), \
                patch('src.firebase_config.db', _db(user_fields)), \
                patch('firebase_admin.auth.update_user'), \
                patch('src.routes.auth_routes.AuthService.revoke_all_sessions', return_value=(True, None)) as revoke, \
                patch('stripe.Subscription') as subscription:
            subscription.list.return_value.auto_paging_iter.return_value = [MagicMock(id='sub_1')]
            response = client.delete(DELETE_URL, headers=auth_headers, json={'password': 'pass'})
        return response, revoke, subscription
    return run


# ── closing the account ─────────────────────────────────────────────────────

def test_closing_an_account_revokes_every_refresh_session(close_account):
    response, revoke, _ = close_account({'email': 't@t.com'})

    assert response.status_code == 200
    revoke.assert_called_once()
    assert revoke.call_args.args[0] == USER_ID


def test_closing_an_account_cancels_the_subscription_the_webhook_recorded(close_account):
    _, _, subscription = close_account({'email': 't@t.com', 'subscription': {'stripe_customer_id': 'cus_123'}})

    subscription.list.assert_called_once_with(customer='cus_123', status='active')
    subscription.cancel.assert_called_once_with('sub_1')


def test_a_customer_id_stored_the_old_way_is_still_found(close_account):
    _, _, subscription = close_account({'email': 't@t.com', 'stripe_customer_id': 'cus_old'})

    subscription.list.assert_called_once_with(customer='cus_old', status='active')


# ── tokens of a closed account ──────────────────────────────────────────────

def test_an_access_token_issued_before_the_account_closed_is_refused(close_account):
    token = AuthService.generate_access_token(USER_ID)
    assert AuthService.verify_token(token) == (USER_ID, None)

    close_account({'email': 't@t.com'})

    assert AuthService.verify_token(token) == (None, 'Account is closed')


def test_another_users_token_is_not_affected(close_account):
    token = AuthService.generate_access_token('otheruser123456789012')
    close_account({'email': 't@t.com'})

    assert AuthService.verify_token(token) == ('otheruser123456789012', None)


def _refresh_session_for(user_fields):
    payload = {'sub': USER_ID, 'jti': 'jti-1'}
    repo = MagicMock()
    repo.is_refresh_jti_blacklisted.return_value = False
    repo.get_refresh_session.return_value = {'revoked': False, 'token_hash': __import__('hashlib').sha256(b'token').hexdigest()}
    repo.get_user_profile.return_value = user_fields
    # Through the module, not the name imported above: other test files
    # reload it, and the patches must land on the class that is called.
    import src.services.auth_service as auth_service
    with patch.object(auth_service.AuthService, '_decode_refresh_token', return_value=payload), \
            patch.object(auth_service, 'AuthRepository', return_value=repo):
        return auth_service.AuthService._validate_refresh_session('token')


def test_a_refresh_token_of_an_open_account_is_accepted():
    user_id, _, _, error = _refresh_session_for({'is_active': True})

    assert (user_id, error) == (USER_ID, None)


def test_a_refresh_token_of_a_closed_account_is_refused():
    user_id, _, _, error = _refresh_session_for({'is_active': False})

    assert user_id is None
    assert error == 'Account is closed'


# ── erasing at once ─────────────────────────────────────────────────────────

@pytest.fixture
def purge(client, auth_csrf_headers, mock_auth_service, mocker):
    purged = mocker.patch('src.routes.privacy_routes.purge_user_data', return_value={'deletedCollections': []})
    mocker.patch('src.routes.privacy_routes.db', MagicMock())
    mocker.patch('src.routes.privacy_routes.AuthService.verify_user_identity',
                 return_value=(MagicMock(email='t@t.com'), None))
    revoke = mocker.patch('src.routes.privacy_routes.AuthService.revoke_all_sessions', return_value=(True, None))

    def run(body, password_ok):
        mocker.patch('src.routes.privacy_routes.verify_current_password', return_value=password_ok)
        return client.delete(PURGE_URL, headers=auth_csrf_headers, json=body)
    return run, purged, revoke


def test_erasing_at_once_needs_the_password(purge):
    run, purged, _ = purge

    assert run({}, True).status_code == 400
    purged.assert_not_called()


def test_erasing_at_once_with_a_wrong_password_erases_nothing(purge):
    run, purged, _ = purge

    assert run({'password': 'wrong'}, False).status_code == 401
    purged.assert_not_called()


def test_erasing_at_once_with_the_password_erases_and_ends_the_sessions(purge):
    run, purged, revoke = purge

    assert run({'password': 'right'}, True).status_code == 200
    purged.assert_called_once_with(USER_ID)
    revoke.assert_called_once()


def test_a_failed_erasure_does_not_lock_the_person_out_of_trying_again(purge):
    # The account was marked closed before the purge, so when the purge
    # failed the person's next token was refused for the rest of its lifetime
    # and they could not retry the erasure they had asked for.
    run, purged, _ = purge
    purged.side_effect = RuntimeError('storage unreachable')

    assert run({'password': 'right'}, True).status_code == 500
    assert account_status.is_account_closed(USER_ID) is False
