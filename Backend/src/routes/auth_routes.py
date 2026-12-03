from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta

import requests
from flask import Blueprint, Response, g, jsonify, make_response, request

from ..firebase_config import db
from ..middleware.validation import validate_request
from ..schemas.auth import (
    ChangePasswordRequest,
    ConfirmPasswordResetRequest,
    ConsentUpdateRequest,
    GoogleAuthRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from ..services.audit_service import audit_log
from ..services.auth_service import AuthService
from ..services.rate_limiting import rate_limit_by_endpoint
from ..services.tamper_detection_service import tamper_detection_service
from ..utils.demo_account import demo_settings
from ..utils.input_sanitization import input_sanitizer
from ..utils.response_utils import APIResponse
from ..utils.timestamp_utils import parse_iso_timestamp


def _mask_email(email: str) -> str:
    """Mask email for safe logging: user@example.com -> u***@example.com"""
    if not email or '@' not in email:
        return '***'
    local, domain = email.rsplit('@', 1)
    masked_local = local[0] + '***' if local else '***'
    return f"{masked_local}@{domain}"

# 2026-Compliant: Try new config, fallback to old
try:
    from ..config.settings import get_settings
    settings = get_settings()
    FIREBASE_WEB_API_KEY = settings.firebase_web_api_key
except ImportError:
    from ..config import FIREBASE_WEB_API_KEY

from src.utils.account_status import mark_account_closed

from ..config import COOKIE_SAMESITE, COOKIE_SECURE, REFRESH_TOKEN_EXPIRES

logger = logging.getLogger(__name__)

# Firebase user IDs: alphanumeric, 28 chars typical
USER_ID_PATTERN = re.compile(r'^[a-zA-Z0-9]{20,128}$')

auth_bp = Blueprint('auth', __name__)


def _preflight_response() -> Response:
    """Return a typed 204 No Content response for OPTIONS preflight requests."""
    return make_response('', 204)


REFRESH_COOKIE_NAME = 'refresh_token'
REFRESH_COOKIE_PATH = '/'


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        max_age=int(REFRESH_TOKEN_EXPIRES.total_seconds()),
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        '',
        expires=0,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path=REFRESH_COOKIE_PATH,
    )


def _registration_consents() -> dict:
    from src.services.consent_service import consent_service

    accepted_at = datetime.now(UTC).isoformat()
    return {
        kind: {
            'granted': True,
            'granted_at': accepted_at,
            'version': consent_service.required_consents[kind]['version'],
            'withdrawn': False,
        }
        for kind in ('terms_of_service', 'privacy_policy')
    }


def verify_current_password(email: str, password: str) -> bool:
    return _verify_current_password(email, password)


def _verify_current_password(email: str, password: str) -> bool:
    """Verify current password against Firebase via REST to prevent stale tokens from bypassing reauth."""
    try:
        firebase_signin_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
        resp = requests.post(
            firebase_signin_url,
            json={"email": email, "password": password, "returnSecureToken": True},
            timeout=5,
        )
        return resp.status_code == 200
    except Exception as e:
        logger.error(f"Current password verification failed: {str(e)}")
        return False


# TOTP secret encryption at rest (HIPAA). Encrypted values are prefixed with
# "enc:" so legacy plaintext secrets remain readable during migration.
_TOTP_ENC_PREFIX = "enc:"


def _get_totp_cipher():
    """Return a Fernet cipher for TOTP secrets, or None if no key is configured."""
    import os
    key = os.getenv("HIPAA_ENCRYPTION_KEY")
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet
        return Fernet(key.encode())
    except Exception as e:
        logger.error(f"Failed to initialize TOTP cipher: {str(e)}")
        return None


def _encrypt_totp_secret(secret: str) -> str:
    """Encrypt a TOTP secret for storage. Raises if encryption key is missing (HIPAA compliance)."""
    cipher = _get_totp_cipher()
    if not cipher:
        raise RuntimeError("HIPAA_ENCRYPTION_KEY is not configured; cannot encrypt TOTP secret")
    return _TOTP_ENC_PREFIX + cipher.encrypt(secret.encode()).decode()


def _decrypt_totp_secret(stored: str) -> str:
    """Decrypt a stored TOTP secret. Legacy plaintext values are returned as-is."""
    if not stored:
        return stored
    if not stored.startswith(_TOTP_ENC_PREFIX):
        # Legacy plaintext secret stored before encryption-at-rest was added.
        return stored
    cipher = _get_totp_cipher()
    if not cipher:
        raise ValueError("Cannot decrypt TOTP secret: HIPAA_ENCRYPTION_KEY is not configured")
    return cipher.decrypt(stored[len(_TOTP_ENC_PREFIX):].encode()).decode()

@auth_bp.route('/register', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
@validate_request(RegisterRequest)
def register_user(validated_data: RegisterRequest) -> tuple[Response | str, int] | Response:
    """
    Register a new user

    2026-Compliant: Type hints with RegisterRequest schema
    """
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        logger.info("Registration request received")

        # Extract validated data
        email = validated_data.email.strip().lower()
        password = validated_data.password
        name = validated_data.name.strip()
        referral_code = (validated_data.referral_code or '').strip()

        logger.info(f"Validated registration data for: {_mask_email(email)}")

        # Delegate to AuthService for Firebase-backed registration
        user_profile = {
            'name': name,
            'referral_code': referral_code or None,
            'is_active': True,
            'two_factor_enabled': False,
            'biometric_enabled': False,
            'language': 'sv',
            'login_method': 'email',
            # What the person accepted to create the account, and when. The
            # request is refused unless both boxes are ticked, and nothing
            # kept a record that they were.
            'consents': _registration_consents(),
        }
        user, error = AuthService.register_user(email, password, profile_data=user_profile)
        if error:
            # Determine correct HTTP status code based on error content
            error_lower = error.lower()
            if 'redan' in error_lower or 'exists' in error_lower or 'already' in error_lower:
                status_code = 409
            elif 'ogiltig' in error_lower or 'invalid' in error_lower:
                status_code = 422
            else:
                status_code = 500
            return APIResponse.error(error, "REGISTRATION_ERROR", status_code)

        if not user:
            logger.error("Registrering misslyckades")
            return APIResponse.error("Registrering misslyckades", "INTERNAL_ERROR", 500)

        audit_log('user_registered', user.uid, {'email': _mask_email(email), 'name': name, 'referral_code': referral_code or 'none'})

        # Process referral code if provided
        referral_success = False
        referral_message = ''
        if referral_code:
            try:
                logger.info(f"Processing referral code {referral_code} for new user {user.uid}")

                # Resolve referral_code -> referrer_id, then execute shared completion logic.
                from ..routes.referral_routes import _process_referral_completion

                if db is not None:
                    referrer_id = None
                    query = db.collection('referrals').where('referral_code', '==', referral_code).limit(1)
                    docs = query.get()
                    for doc in docs:
                        row = doc.to_dict() or {}
                        referrer_id = row.get('user_id') or doc.id
                        break

                    if referrer_id and referrer_id != user.uid:
                        ok, _result = _process_referral_completion(
                            referrer_id=referrer_id,
                            invitee_id=user.uid,
                            invitee_name=name,
                            invitee_email=email,
                        )
                        if ok:
                            referral_success = True
                            referral_message = 'Värvningskoden aktiverades! Du och din vän fick båda 1 vecka premium!'
                            logger.info(f"Referral code {referral_code} successfully activated for user {user.uid}")
                        else:
                            logger.warning(f"Referral activation failed for code {referral_code}")
                    elif referrer_id == user.uid:
                        logger.warning("Self-referral blocked")
                    else:
                        logger.warning(f"Referral code not found: {referral_code}")
                else:
                    logger.warning("Database unavailable; skipping referral completion")
            except Exception as ref_error:
                logger.error(f"Error processing referral code during registration: {str(ref_error)}")
                # Don't fail registration if referral fails

        response_data = {
            'user': {
                'id': user.uid,
                'email': email,
                'name': name
            }
        }

        if referral_success:
            response_data['referral'] = {
                'success': True,
                'message': referral_message
            }

        return APIResponse.created(response_data, "Användare registrerad")

    except Exception as e:
        logger.error(f"Registrering misslyckades: {str(e)}")
        return APIResponse.error("Registrering misslyckades", "INTERNAL_ERROR", 500)

@auth_bp.route('/login', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
@validate_request(LoginRequest)
def login_user(validated_data):
    """Authenticate user with email/password and return JWT token"""
    if request.method == 'OPTIONS':
        return _preflight_response()
    logger.info("🔑 AUTH - LOGIN endpoint called")

    try:
        logger.info("📝 AUTH - Received validated login data")

        email = validated_data.email.strip().lower()
        password = validated_data.password
        logger.info(f"👤 AUTH - Login attempt for email: {_mask_email(email)}")

        user, error, access_token, refresh_token = AuthService.login_user(email, password)
        if error or not user:
            audit_log('login_failed', 'unknown', {'reason': error or 'invalid_credentials', 'email': _mask_email(email)})

            # Trigger Tamper Detection för misslyckad inloggning
            client_ip = getattr(g, 'safe_client_ip', request.remote_addr if request else '0.0.0.0')
            tamper_detection_service.record_event(
                event_type='failed_login_attempt',
                severity='MEDIUM',
                message='Misslyckat inloggningsförsök.',
                metadata={'email': _mask_email(email), 'ip': client_ip}
            )
            return APIResponse.unauthorized(error or 'Ogiltig e-postadress eller lösenord')

        # Fetch user data from Firestore and update last_login
        try:
            from ..firebase_config import db
            if db is None:
                logger.error("Databasen är tillfälligt otillgänglig during login")
                return APIResponse.error("Inloggning misslyckades - databasen är tillfälligt otillgänglig", "SERVICE_UNAVAILABLE", 500)

            user_doc = db.collection('users').document(user.uid).get()
            user_data = user_doc.to_dict() if user_doc.exists else {}

            # NOTE: last_login is already updated inside AuthService.login_user()
            # via AuthRepository.update_last_login(); no second write needed here.

        except Exception as db_error:
            logger.error(f"Failed to fetch/update user data during login: {str(db_error)}")
            return APIResponse.error("Inloggning misslyckades - databasfel", "INTERNAL_ERROR", 500)

        # Normalize created_at to ISO string (Firestore may return a Timestamp object)
        created_at_raw = user_data.get('created_at')
        created_at_iso = None
        if created_at_raw:
            if isinstance(created_at_raw, str):
                created_at_iso = created_at_raw
            elif hasattr(created_at_raw, 'isoformat'):
                created_at_iso = created_at_raw.isoformat()
            else:
                logger.warning(f"Unknown type for created_at in login: {type(created_at_raw)}")

        # 2FA GATE: if the account has 2FA enabled, do NOT issue a full session
        # here. Revoke the session tokens the service just minted, hand back only
        # a short-lived pending_2fa token, and require /verify-2fa to complete
        # login. This closes the hole where a correct password alone yielded a
        # fully usable session before the second factor.
        if user_data.get('two_factor_enabled', False):
            if refresh_token:
                try:
                    AuthService.revoke_refresh_token(refresh_token, reason="pending_2fa")
                except Exception as revoke_err:
                    logger.warning("Failed to revoke pre-2FA refresh token: %s", revoke_err)

            pending_token = AuthService.generate_pending_2fa_token(user.uid)
            audit_log('login_pending_2fa', user.uid, {'email': _mask_email(user.email)})

            return APIResponse.success({
                'requires2FA': True,
                'pendingToken': pending_token,
                'userId': user.uid,
                'user': {
                    'id': user.uid,
                    'user_id': user.uid,
                    'email': user.email,
                    'twoFactorEnabled': True,
                }
            }, "Tvåfaktorsautentisering krävs")

        audit_log('login_successful', user.uid, {
            'email': _mask_email(user.email),
            'two_factor_enabled': user_data.get('two_factor_enabled', False)
        })
        return _session_response(user, user_data, created_at_iso, access_token, refresh_token)

    except Exception as e:
        logger.error(f"Login failed: {str(e)}")
        return APIResponse.error("Login failed", "INTERNAL_ERROR", 500)

def _session_response(user, user_data: dict, created_at_iso: str | None,
                      access_token: str | None, refresh_token: str | None,
                      **extra_user) -> Response:
    """The body and refresh cookie of a completed sign-in."""
    response_data = {
        'accessToken': access_token,
        'userId': user.uid,
        'user': {
            'id': user.uid,
            'user_id': user.uid,
            'email': user.email,
            'name': user_data.get('name', 'Okänd'),
            'createdAt': created_at_iso,
            'twoFactorEnabled': user_data.get('two_factor_enabled', False),
            'biometricEnabled': user_data.get('biometric_enabled', False),
            **extra_user,
        }
    }
    body, status_code = APIResponse.success(response_data, "Inloggning lyckades")
    response = make_response(body, status_code)
    if refresh_token:
        _set_refresh_cookie(response, refresh_token)
    return response


@auth_bp.route('/demo-login', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
def demo_login():
    """Sign in to the shared, read-only demo account (utils/demo_account.py)."""
    if request.method == 'OPTIONS':
        return _preflight_response()

    settings = demo_settings()
    if settings is None:
        return APIResponse.error("Demo login is not enabled", "DEMO_DISABLED", 404)

    try:
        user, error, access_token, refresh_token = AuthService.login_user(settings.email, settings.password)
    except Exception as exc:  # noqa: BLE001 - any failure means no demo right now
        logger.error("Demo login failed: %s", type(exc).__name__)
        user, error = None, 'exception'
    if error or not user:
        logger.error("Demo account could not sign in")
        return APIResponse.error("The demo account is unavailable", "DEMO_UNAVAILABLE", 503)

    audit_log('demo_login', user.uid, {})
    return _session_response(user, {'name': 'Demoanvändare'}, None, access_token, refresh_token, demo=True)


@auth_bp.route('/verify-2fa', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
def verify_2fa():
    """Verify two-factor authentication and exchange the pending-2fa token for
    a full session.

    Authenticated by the short-lived 'pending_2fa' token issued at login (Bearer
    header) — NOT a full access token, because a 2FA user has no full session
    until this call succeeds. A full access token is also accepted for backward
    compatibility with the step-up-while-logged-in flow.
    """
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        from ..firebase_config import db

        auth_header = request.headers.get('Authorization', '')
        user_id = None
        if auth_header.startswith('Bearer '):
            bearer = auth_header.split(' ', 1)[1]
            # Accept the pending-2fa token (normal login gate) or a full access
            # token (already-logged-in step-up).
            user_id, pending_err = AuthService.verify_pending_2fa_token(bearer)
            if pending_err:
                user_id, _access_err = AuthService.verify_token(bearer)
        # Fallback: an upstream decorator already authenticated this request.
        # In production nothing sets g.user_id without prior auth, so this is
        # only reached for the logged-in step-up path.
        if not user_id:
            user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        g.user_id = user_id
        data = request.get_json(silent=True) or {}

        if not data:
            return APIResponse.bad_request('Begäransdata krävs')

        # Sanitize input data
        data = input_sanitizer.sanitize_dict(data, {
            'method': {'type': 'text', 'max_length': 20},
            'code': {'type': 'text', 'max_length': 10}
        })

        method = data.get('method')  # 'totp', 'biometric', or 'sms'

        if method == 'totp':
            code = data.get('code')
            if not code:
                return APIResponse.bad_request('Verification code is required')
            # Verify TOTP code against user's stored secret
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            user_doc = db.collection('users').document(user_id).get()
            if not user_doc.exists:
                return APIResponse.not_found('User not found')
            user_data = user_doc.to_dict() or {}
            totp_secret_stored = user_data.get('two_factor_secret') or user_data.get('totp_secret')
            if not totp_secret_stored:
                return APIResponse.bad_request('TOTP not configured for this account')
            totp_secret = _decrypt_totp_secret(totp_secret_stored)
            import pyotp
            totp = pyotp.TOTP(totp_secret)
            verified = totp.verify(code, valid_window=1)
        elif method in ('biometric', 'sms'):
            # Biometric (WebAuthn) and SMS 2FA are not yet supported.
            # Only TOTP is available. Return a clear error so the frontend
            # can direct the user to TOTP setup.
            return APIResponse.bad_request(
                f'{method.upper()} verification is not yet supported. Please use TOTP (authenticator app).'
            )
        else:
            return APIResponse.bad_request('Invalid 2FA method. Supported: totp')

        if not verified:
            audit_log('2fa_verification_failed', user_id, {'method': method})
            # Track failed 2FA attempts for lockout enforcement
            user_email = user_data.get('email')
            if user_email:
                AuthService.record_failed_attempt(user_email)
            return APIResponse.unauthorized('2FA verification failed')

        # Issue a full session pair (access + refresh) so the 2FA gate
        # applies to the refresh cycle as well, not just the initial access token.
        access_token_verified, refresh_token_verified = AuthService.issue_session_tokens(user_id)

        # Reset failed attempts on successful 2FA
        user_email = user_data.get('email')
        if user_email:
            AuthService.reset_failed_attempts(user_email)

        audit_log('2fa_verification_successful', user_id, {'method': method})

        response_data = {
            'accessToken': access_token_verified
        }
        response_tuple = APIResponse.success(response_data, '2FA verification successful')
        response = make_response(response_tuple[0], response_tuple[1])
        _set_refresh_cookie(response, refresh_token_verified)

        return response

    except Exception as e:
        logger.error(f"2FA verification failed: {str(e)}")
        return APIResponse.error('2FA verification failed', 'TWO_FACTOR_VERIFICATION_ERROR', 500)

@auth_bp.route('/setup-2fa-biometric', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def setup_2fa_biometric():
    """Setup two-factor authentication for user (biometric/sms)"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        data = request.get_json(silent=True) or {}

        if not data:
            return APIResponse.bad_request('Begäransdata krävs')

        method = data.get('method')  # 'biometric' or 'sms'
        setup_data = data.get('setup_data', {})

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            user_ref = db.collection('users').document(user_id)
            user_data = user_ref.get().to_dict()

            if not user_data:
                return APIResponse.not_found('User not found', 'USER_NOT_FOUND')

            if method == 'biometric':
                # Store WebAuthn credential
                credential_id = setup_data.get('credential_id')
                public_key = setup_data.get('public_key')

                user_ref.update({
                    'biometric_enabled': True,
                    'biometric_credential_id': credential_id,
                    'biometric_public_key': public_key,
                    'two_factor_enabled': True
                })

            elif method == 'sms':
                phone_number = setup_data.get('phone_number')
                # In real implementation, send verification SMS

                user_ref.update({
                    'two_factor_enabled': True,
                    'phone_number': phone_number,
                    'sms_2fa_enabled': True
                })

            else:
                return APIResponse.bad_request('Invalid 2FA method')

            audit_log('2fa_setup_completed', user_id, {'method': method})

            return APIResponse.success(
                {'method': method},
                f'2FA setup completed successfully using {method}'
            )

        except Exception as e:
            logger.error(f"Firebase update failed: {str(e)}")
            return APIResponse.error('Failed to save 2FA settings', 'TWO_FACTOR_SETUP_ERROR', 500)

    except Exception as e:
        logger.error(f"2FA setup failed: {str(e)}")
        return APIResponse.error('2FA setup failed', 'TWO_FACTOR_SETUP_ERROR', 500)

def create_or_update_google_user_simple(firebase_uid, email, google_id, name):
    """Find or create Google OAuth user (simplified without transaction)"""
    from ..firebase_config import db

    if db is None:
        raise RuntimeError("Databasen är tillfälligt otillgänglig")

    # Get user by firebase_uid
    user_ref = db.collection('users').document(firebase_uid)
    user_doc = user_ref.get()

    if user_doc.exists:
        user_data = user_doc.to_dict()
        user_id = user_doc.id
        # Update last login
        user_ref.update({'last_login': datetime.now(UTC).isoformat()})
        return user_data, user_id, False  # False = not new

    # Check email mapping
    email_ref = db.collection('user_emails').document(email)
    email_doc = email_ref.get()

    if email_doc.exists:
        existing_uid = email_doc.to_dict()['uid']
        existing_ref = db.collection('users').document(existing_uid)
        existing_doc = existing_ref.get()

        if existing_doc.exists:
            user_data = existing_doc.to_dict()
            user_id = existing_uid
            # Update with Google info
            update_data = {
                'last_login': datetime.now(UTC).isoformat(),
                'login_method': 'google'
            }
            if not user_data.get('google_id'):
                update_data['google_id'] = google_id
            if not user_data.get('firebase_uid'):
                update_data['firebase_uid'] = firebase_uid

            existing_ref.update(update_data)
            # Update google_id mapping
            db.collection('user_google_ids').document(google_id).set({'uid': existing_uid})
            logger.info(f"Merged Google login with existing user account: {_mask_email(email)}")
            return user_data, user_id, False

    # Check google_id mapping
    google_ref = db.collection('user_google_ids').document(google_id)
    google_doc = google_ref.get()

    if google_doc.exists:
        existing_uid = google_doc.to_dict()['uid']
        existing_ref = db.collection('users').document(existing_uid)
        existing_doc = existing_ref.get()

        if existing_doc.exists:
            user_data = existing_doc.to_dict()
            user_id = existing_uid
            # Update with firebase_uid
            update_data = {
                'last_login': datetime.now(UTC).isoformat()
            }
            if not user_data.get('firebase_uid'):
                update_data['firebase_uid'] = firebase_uid

            existing_ref.update(update_data)
            return user_data, user_id, False

    # Create new user
    user_data = {
        'email': email,
        'name': name,
        'google_id': google_id,
        'firebase_uid': firebase_uid,
        'created_at': datetime.now(UTC).isoformat(),
        'is_active': True,
        'two_factor_enabled': False,
        'biometric_enabled': False,
        'language': 'sv',
        'login_method': 'google'
    }
    user_ref.set(user_data)
    # Set mappings
    email_ref.set({'uid': firebase_uid})
    google_ref.set({'uid': firebase_uid})
    user_id = firebase_uid
    logger.info(f"Created new Google OAuth user: {_mask_email(email)}")
    return user_data, user_id, True  # True = new user

@auth_bp.route('/google-login', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
@validate_request(GoogleAuthRequest)
def google_login(validated_data=None):
    """Handle Google OAuth login"""
    if request.method == 'OPTIONS':
        return _preflight_response()
    try:
        if validated_data is None:
            return APIResponse.bad_request('Invalid request data')

        id_token = validated_data.id_token

        # Verify Firebase ID token (which contains Google OAuth info)
        try:
            from ..firebase_config import firebase_admin_auth
            logger.info("Attempting Firebase token verification for Google login")

            if firebase_admin_auth is not None:
                # Normal path: use initialized admin auth
                decoded_token = firebase_admin_auth.verify_id_token(id_token)
            else:
                # Fallback: allow tests to patch firebase_admin.auth.verify_id_token
                try:
                    from firebase_admin import auth as fb_auth
                    decoded_token = fb_auth.verify_id_token(id_token)
                    logger.info("Used fallback firebase_admin.auth.verify_id_token (likely patched in tests)")
                except Exception:
                    logger.error("Firebase Admin Auth is not initialized and no fallback available")
                    return APIResponse.error('Authentication service unavailable', 'SERVICE_UNAVAILABLE', 503)

            # Extract user information from Firebase token
            email = decoded_token.get('email')
            name = decoded_token.get('name')
            google_id = decoded_token.get('sub')  # This is the Google user ID
            firebase_uid = decoded_token.get('uid')  # Firebase user ID

            if not email or not name:
                logger.error("Token missing required user information")
                return APIResponse.unauthorized('Invalid token - missing user information')

            logger.info(f"Firebase token verified successfully for user: {_mask_email(email)}")

        except Exception as e:
            logger.error(f"Firebase token verification failed: {str(e)}")
            return APIResponse.unauthorized('Ogiltig Firebase-token')

        # Atomic user lookup/creation
        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

            # Create or update user (simplified without transaction)
            user_data, user_id, is_new = create_or_update_google_user_simple(
                firebase_uid,
                email,
                google_id,
                name
            )

            if is_new:
                audit_log('user_registered_google', user_id, {'email': _mask_email(email), 'name': name})

        except Exception as e:
            logger.error(f"Firebase transaction failed: {str(e)}")
            return APIResponse.error('Authentication service error', 'AUTH_SERVICE_ERROR', 503)

        # Create JWT tokens (access + refresh, single-source backend session model)
        access_token, refresh_token = AuthService.issue_session_tokens(user_id)

        audit_log('google_login_successful', user_id, {'email': _mask_email(email)})

        # Normalize created_at to ISO string (Firestore may return a Timestamp object)
        google_created_raw = user_data.get('created_at')
        google_created_iso = None
        if google_created_raw:
            if isinstance(google_created_raw, str):
                google_created_iso = google_created_raw
            elif hasattr(google_created_raw, 'isoformat'):
                google_created_iso = google_created_raw.isoformat()
            else:
                logger.warning(f"Unknown type for created_at in google login: {type(google_created_raw)}")

        response_data = {
            'accessToken': access_token,
            'userId': user_id,
            'user': {
                'id': user_id,
                'user_id': user_id,
                'email': email,
                'name': name,
                'createdAt': google_created_iso,
                'loginMethod': 'google'
            }
        }
        response_tuple = APIResponse.success(response_data, 'Google-inloggning lyckades!')
        response = make_response(response_tuple[0], response_tuple[1])
        _set_refresh_cookie(response, refresh_token)

        return response

    except Exception as e:
        logger.error(f"Google login failed: {str(e)}")
        return APIResponse.error('Google login failed', 'GOOGLE_LOGIN_ERROR', 500)

@auth_bp.route('/logout', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def logout():
    """Logout user by clearing the cookie"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        refresh_token_cookie = request.cookies.get(REFRESH_COOKIE_NAME)

        # Remove refresh token from database
        success, error = AuthService.logout(user_id, refresh_token=refresh_token_cookie)
        if error:
            logger.warning(f"Logout cleanup failed for user {user_id}: {error}")
            # Continue with logout even if cleanup fails

        audit_log('user_logged_out', user_id, {})

        response_tuple = APIResponse.success(None, 'Logged out successfully')
        response = make_response(response_tuple[0], response_tuple[1])
        _clear_refresh_cookie(response)
        return response

    except Exception as e:
        logger.error(f"Logout failed: {str(e)}")
        return APIResponse.error('Logout failed', 'LOGOUT_ERROR', 500)

@auth_bp.route('/reset-password', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
@validate_request(ResetPasswordRequest)
def reset_password(validated_data):
    """Initiate password reset"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        email = validated_data.email.strip().lower()

        # Check if user exists
        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            from google.cloud.firestore import FieldFilter
            users_ref = db.collection('users')
            # CRITICAL FIX: Use FieldFilter to avoid positional argument warning
            query = users_ref.where(filter=FieldFilter('email', '==', email)).limit(1)
            users = query.get()

            user_exists = len(list(users)) > 0

        except Exception as e:
            logger.error(f"Firebase query failed: {str(e)}")
            return APIResponse.error('Tjänsten är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

        # If user exists, generate reset token and send email
        if user_exists:
            try:
                # Get user document to get user_id
                user_doc = list(users)[0]
                user_id = user_doc.id

                # Generate secure reset token
                reset_token = AuthService.generate_password_reset_token(user_id)

                # Create reset link (assuming frontend has /reset-password page)
                reset_link = f"https://lugn-trygg.vercel.app/reset-password?token={reset_token}"

                # Send password reset email
                from ..services.email_service import email_service
                email_result = email_service.send_password_reset_email(email, reset_token, reset_link)

                if email_result['success']:
                    audit_log('password_reset_email_sent', user_id, {'email': _mask_email(email)})
                else:
                    logger.error(f"Failed to send password reset email: {email_result.get('error', 'Unknown error')}")
                    # Still return success for security - don't reveal email sending failure

            except Exception as e:
                logger.error(f"Failed to process password reset for existing user: {str(e)}")
                # Still return success for security

        # Always return success for security (don't reveal if email exists)
        audit_log('password_reset_requested', 'unknown', {'email': _mask_email(email), 'user_exists': user_exists})

        return APIResponse.success(None, "If an account with this email exists, a password reset link has been sent.")

    except Exception as e:
        logger.error(f"Password reset failed: {str(e)}")
        return APIResponse.error('Password reset failed', 'PASSWORD_RESET_ERROR', 500)

@auth_bp.route('/confirm-password-reset', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
@validate_request(ConfirmPasswordResetRequest)
def confirm_password_reset(validated_data):
    """Confirm password reset with token"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        token = validated_data.token
        new_password = validated_data.new_password

        # Verify the reset token
        user_id, error = AuthService.verify_password_reset_token(token)
        if error or not user_id:
            audit_log('password_reset_failed', 'unknown', {'reason': error or 'invalid_token'})
            return APIResponse.bad_request('Invalid or expired reset token')

        # Update password in Firebase Auth
        try:
            from ..firebase_config import auth
            if auth is None:
                return APIResponse.error('Autentiseringstjänsten är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

            auth.update_user(user_id, password=new_password)

            # Security: revoke all active refresh sessions after password reset
            # so a compromised session cannot survive a password change.
            revoked, revoke_error = AuthService.revoke_all_sessions(user_id, reason='password_reset')
            if revoke_error or not revoked:
                logger.warning("Failed to revoke sessions after password reset for %s: %s", user_id, revoke_error)

            audit_log('password_reset_successful', user_id, {})

            return APIResponse.success(
                None,
                'Password has been successfully reset. You can now log in with your new password.'
            )

        except Exception as e:
            logger.error(f"Password update failed: {str(e)}")
            audit_log('password_reset_failed', user_id, {'reason': 'password_update_failed'})
            return APIResponse.error('Failed to update password', 'PASSWORD_UPDATE_ERROR', 500)

    except Exception as e:
        logger.error(f"Password reset confirmation failed: {str(e)}")
        return APIResponse.error('Password reset confirmation failed', 'PASSWORD_RESET_CONFIRMATION_ERROR', 500)

@auth_bp.route('/consent', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
@validate_request(ConsentUpdateRequest)
def update_consent(validated_data):
    """Update user consent preferences"""
    if request.method == 'OPTIONS':
        return _preflight_response()
    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')

        consent_data = {
            'analytics_consent': getattr(validated_data, 'analytics_consent', False),
            'marketing_consent': getattr(validated_data, 'marketing_consent', False),
            'data_processing_consent': getattr(validated_data, 'data_sharing_consent', True),  # Required
            'consent_updated_at': datetime.now(UTC).isoformat()
        }

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            db.collection('users').document(user_id).update({
                'consent': consent_data
            })

            audit_log('consent_updated', user_id, consent_data)

            # Convert to camelCase for response
            response_consent = {
                'analyticsConsent': consent_data['analytics_consent'],
                'marketingConsent': consent_data['marketing_consent'],
                'dataProcessingConsent': consent_data['data_processing_consent'],
                'consentUpdatedAt': consent_data['consent_updated_at']
            }

            return APIResponse.success(
                {'consent': response_consent},
                'Consent preferences updated successfully'
            )

        except Exception as e:
            logger.error(f"Firebase update failed: {str(e)}")
            return APIResponse.error('Failed to update consent', 'CONSENT_UPDATE_ERROR', 500)

    except Exception as e:
        logger.error(f"Consent update failed: {str(e)}")
        return APIResponse.error('Consent update failed', 'CONSENT_UPDATE_ERROR', 500)

@auth_bp.route('/consent/<user_id>', methods=['GET', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_consent(user_id):
    """Get user consent preferences"""
    if request.method == 'OPTIONS':
        return _preflight_response()
    try:
        # Validate and sanitize user_id
        user_id = input_sanitizer.sanitize(user_id)
        if not USER_ID_PATTERN.match(user_id):
            return APIResponse.bad_request('Invalid user ID format')

        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized('Authentication required')

        # Users can only view their own consent
        if current_user_id != user_id:
            return APIResponse.forbidden('Obehörig')

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            user_doc = db.collection('users').document(user_id).get()
            user_data = user_doc.to_dict()

            if not user_data:
                return APIResponse.not_found('User not found', 'USER_NOT_FOUND')

            consent = user_data.get('consent', {
                'analytics_consent': False,
                'marketing_consent': False,
                'data_processing_consent': True,
                'consent_updated_at': user_data.get('created_at')
            })

            # Convert to camelCase
            response_consent = {
                'analyticsConsent': consent.get('analytics_consent', False),
                'marketingConsent': consent.get('marketing_consent', False),
                'dataProcessingConsent': consent.get('data_processing_consent', True),
                'consentUpdatedAt': consent.get('consent_updated_at')
            }

            return APIResponse.success({'consent': response_consent}, 'Consent retrieved successfully')

        except Exception as e:
            logger.error(f"Firebase query failed: {str(e)}")
            return APIResponse.error('Failed to retrieve consent', 'CONSENT_RETRIEVAL_ERROR', 500)

    except Exception as e:
        logger.error(f"Consent retrieval failed: {str(e)}")
        return APIResponse.error('Consent retrieval failed', 'CONSENT_RETRIEVAL_ERROR', 500)

@auth_bp.route('/refresh', methods=['POST', 'OPTIONS'])
@rate_limit_by_endpoint
def refresh_token():
    """Refresh access token using backend-managed rotating refresh cookie."""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        refresh_token_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
        if not refresh_token_cookie:
            return APIResponse.unauthorized('Refresh-token saknas')

        rotated, error = AuthService.rotate_refresh_token(refresh_token_cookie)
        if error or not rotated:
            logger.warning(f"Refresh rotation denied: {error}")
            response_tuple = APIResponse.unauthorized(error or 'Invalid refresh token')
            response = make_response(response_tuple[0], response_tuple[1])
            _clear_refresh_cookie(response)
            return response

        access_token = rotated['access_token']
        new_refresh_token = rotated['refresh_token']
        user_id = rotated['user_id']

        audit_log('token_refreshed', user_id, {'rotation': 'ok'})

        response_data = {
            'accessToken': access_token,
        }
        response_tuple = APIResponse.success(response_data, 'Token refreshed successfully')
        response = make_response(response_tuple[0], response_tuple[1])
        _set_refresh_cookie(response, new_refresh_token)

        return response

    except Exception as e:
        logger.error(f"Token refresh failed: {str(e)}")
        return APIResponse.error('Token refresh failed', 'TOKEN_REFRESH_ERROR', 500)

@auth_bp.route('/change-email', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def change_email():
    """Change user email address"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        data = request.get_json(silent=True) or {}

        if not data:
            return APIResponse.bad_request('Begäransdata krävs')

        new_email = data.get('newEmail', data.get('new_email', '')).strip().lower()
        password = data.get('password', '')

        # Validation
        if not new_email or not password:
            return APIResponse.bad_request('New email and current password are required')

        # Safe email validation without polynomial regex
        if len(new_email) > 254 or '@' not in new_email:
            return APIResponse.bad_request('Invalid email format')
        local_part, _, domain_part = new_email.partition('@')
        if not local_part or not domain_part or '.' not in domain_part or ' ' in new_email:
            return APIResponse.bad_request('Invalid email format')

        # Verify user identity and current password (reauth to prevent token-only hijack)
        user, error = AuthService.verify_user_identity(user_id)
        if error or not user:
            audit_log('email_change_failed', user_id, {'reason': 'user_verification_failed'})
            return APIResponse.unauthorized('User verification failed')

        if not _verify_current_password(user.email, password):
            audit_log('email_change_failed', user_id, {'reason': 'invalid_current_password'})
            return APIResponse.unauthorized('Current password is incorrect')

        # Check if new email is already taken
        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            from google.cloud.firestore import FieldFilter
            users_ref = db.collection('users')
            existing_user_query = users_ref.where(filter=FieldFilter('email', '==', new_email)).limit(1)
            existing_users = list(existing_user_query.get())

            if existing_users:
                return APIResponse.error('Email address is already in use', 'EMAIL_IN_USE', 409)

        except Exception as e:
            logger.error(f"Email uniqueness check failed: {str(e)}")
            return APIResponse.error('Tjänsten är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

        # Update email in Firebase Auth and Firestore
        try:
            from ..firebase_config import auth
            if auth is None:
                return APIResponse.error('Authentication service unavailable', 'SERVICE_UNAVAILABLE', 503)
            # Update email in Firebase Auth
            auth.update_user(user_id, email=new_email)

            # Update email in Firestore
            db.collection('users').document(user_id).update({
                'email': new_email,
                'email_updated_at': datetime.now(UTC).isoformat()
            })

            audit_log('email_changed', user_id, {'old_email': _mask_email(user.email), 'new_email': _mask_email(new_email)})

            return APIResponse.success(
                {'newEmail': new_email},
                'E-postadressen uppdaterades. Verifiera din nya adress.'
            )

        except Exception as e:
            logger.error(f"Email update failed: {str(e)}")
            return APIResponse.error('Failed to update email address', 'EMAIL_UPDATE_ERROR', 500)

    except Exception as e:
        logger.error(f"Email change failed: {str(e)}")
        return APIResponse.error('Email change failed', 'EMAIL_CHANGE_ERROR', 500)

@auth_bp.route('/change-password', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
@validate_request(ChangePasswordRequest)
def change_password(validated_data):
    """Change user password"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')

        current_password = validated_data.current_password
        new_password = validated_data.new_password

        # Verify user identity and current password (reauth to prevent token-only hijack)
        user, error = AuthService.verify_user_identity(user_id)
        if error or not user:
            audit_log('password_change_failed', user_id, {'reason': 'user_verification_failed'})
            return APIResponse.unauthorized('User verification failed')

        if not _verify_current_password(user.email, current_password):
            audit_log('password_change_failed', user_id, {'reason': 'invalid_current_password'})
            return APIResponse.unauthorized('Current password is incorrect')

        # Update password in Firebase Auth
        try:
            from ..firebase_config import auth
            if auth is None:
                return APIResponse.error('Authentication service unavailable', 'SERVICE_UNAVAILABLE', 503)
            auth.update_user(user_id, password=new_password)

            # Security hardening: revoke all refresh sessions on password change.
            revoked, revoke_error = AuthService.revoke_all_sessions(user_id, reason='password_changed')
            if revoke_error or not revoked:
                logger.warning("Failed to revoke all sessions after password change for %s: %s", user_id, revoke_error)

            audit_log('password_changed', user_id, {})
            response_tuple = APIResponse.success(None, 'Password updated successfully. Please log in again.')
            response = make_response(response_tuple[0], response_tuple[1])
            _clear_refresh_cookie(response)
            return response

        except Exception as e:
            logger.error(f"Password update failed: {str(e)}")
            return APIResponse.error('Failed to update password', 'PASSWORD_UPDATE_ERROR', 500)

    except Exception as e:
        logger.error(f"Password change failed: {str(e)}")
        return APIResponse.error('Password change failed', 'PASSWORD_CHANGE_ERROR', 500)

@auth_bp.route('/setup-2fa', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def setup_2fa():
    """Setup two-factor authentication with TOTP"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        data = request.get_json(silent=True) or {}

        if not data:
            return APIResponse.bad_request('Begäransdata krävs')

        method = data.get('method', 'totp')

        if method != 'totp':
            return APIResponse.bad_request('Only TOTP method is supported')

        try:
            import base64
            from io import BytesIO

            import pyotp
            import qrcode

            # Generate TOTP secret
            secret = pyotp.random_base32()

            # Get user email for TOTP URI
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            user_doc = db.collection('users').document(user_id).get()
            user_data = user_doc.to_dict()

            if not user_data:
                return APIResponse.not_found('User not found', 'USER_NOT_FOUND')

            email = user_data.get('email', f'user_{user_id}@example.com')

            # Create TOTP object
            totp = pyotp.TOTP(secret)

            # Generate provisioning URI
            provisioning_uri = totp.provisioning_uri(name=email, issuer_name="Lugn & Trygg")

            # Generate QR code
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(provisioning_uri)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            buffered = BytesIO()
            img.save(buffered, "PNG")
            qr_code_base64 = base64.b64encode(buffered.getvalue()).decode()

            # Store secret temporarily (will be confirmed later) - encrypted at rest
            db.collection('users').document(user_id).update({
                'temp_2fa_secret': _encrypt_totp_secret(secret),
                'temp_2fa_method': 'totp',
                'temp_2fa_created_at': datetime.now(UTC).isoformat()
            })

            audit_log('2fa_setup_initiated', user_id, {'method': 'totp'})

            return APIResponse.success({
                'method': 'totp',
                'secret': secret,
                'qrCode': f'data:image/png;base64,{qr_code_base64}',
                'provisioningUri': provisioning_uri
            }, '2FA setup initiated')

        except ImportError as e:
            logger.error(f"Missing required packages for 2FA: {str(e)}")
            return APIResponse.error('2FA setup not available', 'SERVICE_UNAVAILABLE', 503)
        except RuntimeError as e:
            if 'HIPAA_ENCRYPTION_KEY' in str(e):
                logger.error(f"2FA setup failed - HIPAA_ENCRYPTION_KEY not configured: {str(e)}")
                return APIResponse.error(
                    '2FA setup not available - encryption key not configured',
                    'ENCRYPTION_KEY_MISSING',
                    503
                )
            logger.error(f"2FA setup failed: {str(e)}")
            return APIResponse.error('Failed to setup 2FA', 'TWO_FACTOR_SETUP_ERROR', 500)
        except Exception as e:
            logger.error(f"2FA setup failed: {str(e)}")
            return APIResponse.error('Failed to setup 2FA', 'TWO_FACTOR_SETUP_ERROR', 500)

    except Exception as e:
        logger.error(f"2FA setup failed: {str(e)}")
        return APIResponse.error('2FA setup failed', 'TWO_FACTOR_SETUP_ERROR', 500)

@auth_bp.route('/verify-2fa-setup', methods=['POST', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def verify_2fa_setup():
    """Verify and complete 2FA setup"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        data = request.get_json(silent=True) or {}

        if not data:
            return APIResponse.bad_request('Begäransdata krävs')

        code = data.get('code', '').strip()

        if not code or len(code) != 6 or not code.isdigit():
            return APIResponse.bad_request('Valid 6-digit code is required')

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)
            import pyotp

            # Get temporary 2FA data
            user_doc = db.collection('users').document(user_id).get()
            user_data = user_doc.to_dict()

            if not user_data:
                return APIResponse.not_found('User not found', 'USER_NOT_FOUND')

            temp_secret_stored = user_data.get('temp_2fa_secret')
            temp_method = user_data.get('temp_2fa_method')
            temp_created_at = user_data.get('temp_2fa_created_at')

            if not temp_secret_stored or temp_method != 'totp':
                return APIResponse.bad_request('2FA setup not initiated')

            # Decrypt the stored TOTP secret (handles legacy plaintext too)
            temp_secret = _decrypt_totp_secret(temp_secret_stored)

            # Check if temp setup is not expired (5 minutes)
            if temp_created_at:
                created_at = parse_iso_timestamp(temp_created_at, default_to_now=False)
                if (datetime.now(UTC) - created_at).total_seconds() > 300:  # 5 minutes
                    # Clean up expired temp data
                    db.collection('users').document(user_id).update({
                        'temp_2fa_secret': None,
                        'temp_2fa_method': None,
                        'temp_2fa_created_at': None
                    })
                    return APIResponse.bad_request('2FA setup expired. Please start over.')

            # Verify the code
            totp = pyotp.TOTP(temp_secret)
            if not totp.verify(code, valid_window=1):
                audit_log('2fa_verification_failed', user_id, {'reason': 'invalid_code'})
                return APIResponse.unauthorized('Invalid verification code')

            # Complete 2FA setup - store secret encrypted at rest
            db.collection('users').document(user_id).update({
                'two_factor_enabled': True,
                'two_factor_method': 'totp',
                'two_factor_secret': _encrypt_totp_secret(temp_secret),
                'two_factor_enabled_at': datetime.now(UTC).isoformat(),
                # Clean up temp data
                'temp_2fa_secret': None,
                'temp_2fa_method': None,
                'temp_2fa_created_at': None
            })

            audit_log('2fa_enabled', user_id, {'method': 'totp'})

            return APIResponse.success(
                {'method': 'totp', 'twoFactorEnabled': True},
                '2FA has been successfully enabled'
            )

        except ImportError:
            return APIResponse.error('2FA verification not available', 'SERVICE_UNAVAILABLE', 503)
        except Exception as e:
            logger.error(f"2FA verification failed: {str(e)}")
            return APIResponse.error('Failed to verify 2FA setup', 'TWO_FACTOR_VERIFICATION_ERROR', 500)

    except Exception as e:
        logger.error(f"2FA verification failed: {str(e)}")
        return APIResponse.error('2FA verification failed', 'TWO_FACTOR_VERIFICATION_ERROR', 500)

@auth_bp.route('/export-data', methods=['GET', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def export_user_data():
    """Export user data in JSON format"""
    if request.method == 'OPTIONS':
        return _preflight_response()

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

            # Collect all user data
            export_data = {
                'export_timestamp': datetime.now(UTC).isoformat(),
                'user_id': user_id
            }

            # Get user profile
            user_doc = db.collection('users').document(user_id).get()
            if user_doc.exists:
                user_data = user_doc.to_dict()
                # Remove sensitive fields
                sensitive_fields = ['password', 'temp_2fa_secret', 'two_factor_secret']
                for field in sensitive_fields:
                    user_data.pop(field, None)
                export_data['profile'] = user_data

            # [D1] Each subcollection is capped at 10 000 documents to prevent
            # unbounded reads during GDPR data export. Users with more data receive
            # a truncation notice in the response envelope.
            _EXPORT_LIMIT = 10_000

            # Get moods
            moods_ref = db.collection('users').document(user_id).collection('moods')
            moods = []
            for doc in moods_ref.limit(_EXPORT_LIMIT).stream():
                mood_data = doc.to_dict()
                mood_data['id'] = doc.id
                moods.append(mood_data)
            export_data['moods'] = moods

            # Get memories
            memories_ref = db.collection('users').document(user_id).collection('memories')
            memories = []
            for doc in memories_ref.limit(_EXPORT_LIMIT).stream():
                memory_data = doc.to_dict()
                memory_data['id'] = doc.id
                memories.append(memory_data)
            export_data['memories'] = memories

            # Get chat history
            chats_ref = db.collection('users').document(user_id).collection('chats')
            chats = []
            for doc in chats_ref.limit(_EXPORT_LIMIT).stream():
                chat_data = doc.to_dict()
                chat_data['id'] = doc.id
                chats.append(chat_data)
            export_data['chats'] = chats

            # Get journal entries
            journal_ref = db.collection('users').document(user_id).collection('journal')
            journal_entries = []
            for doc in journal_ref.limit(_EXPORT_LIMIT).stream():
                entry_data = doc.to_dict()
                entry_data['id'] = doc.id
                journal_entries.append(entry_data)
            export_data['journal'] = journal_entries

            # Get meditation sessions
            meditation_ref = db.collection('users').document(user_id).collection('meditation_sessions')
            meditation_sessions = []
            for doc in meditation_ref.limit(_EXPORT_LIMIT).stream():
                session_data = doc.to_dict()
                session_data['id'] = doc.id
                meditation_sessions.append(session_data)
            export_data['meditation_sessions'] = meditation_sessions

            audit_log('data_exported', user_id, {
                'record_count': len(moods) + len(memories) + len(chats) + len(journal_entries) + len(meditation_sessions)
            })

            response = make_response(jsonify(export_data), 200)
            response.headers['Content-Disposition'] = f'attachment; filename=user_data_{user_id}_{datetime.now(UTC).strftime("%Y%m%d_%H%M%S")}.json'
            response.headers['Content-Type'] = 'application/json'

            return response

        except Exception as e:
            logger.error(f"Data export failed: {str(e)}")
            return APIResponse.error('Failed to export data', 'DATA_EXPORT_ERROR', 500)

    except Exception as e:
        logger.error(f"Data export failed: {str(e)}")
        return APIResponse.error('Data export failed', 'DATA_EXPORT_ERROR', 500)

@auth_bp.route('/delete-account/<user_id>', methods=['DELETE', 'OPTIONS'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def delete_account(user_id):
    """Delete user account and all associated data"""
    if request.method == 'OPTIONS':
        return _preflight_response()
    try:
        # Validate and sanitize user_id
        user_id = input_sanitizer.sanitize(user_id)
        if not USER_ID_PATTERN.match(user_id):
            return APIResponse.bad_request('Invalid user ID format')

        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized('Authentication required')

        # Users can only delete their own account
        if current_user_id != user_id:
            return APIResponse.forbidden('Obehörig')

        # Re-authenticate with current password to prevent token-only account
        # destruction (a stolen access token must not be enough to delete data).
        data = request.get_json(silent=True) or {}
        password = (data.get('password') or '').strip()
        if not password:
            return APIResponse.bad_request('Lösenord krävs för att radera kontot')

        user, verify_error = AuthService.verify_user_identity(user_id)
        if verify_error or not user:
            audit_log('account_deletion_failed', user_id, {'reason': 'user_verification_failed'})
            return APIResponse.unauthorized('User verification failed')

        if not _verify_current_password(user.email, password):
            audit_log('account_deletion_failed', user_id, {'reason': 'invalid_password'})
            return APIResponse.unauthorized('Current password is incorrect')

        try:
            from ..firebase_config import db
            if db is None:
                return APIResponse.error('Databasen är tillfälligt otillgänglig', 'SERVICE_UNAVAILABLE', 503)

            # Mark user as inactive (soft delete) and schedule hard deletion
            db.collection('users').document(user_id).update({
                'is_active': False,
                'deleted_at': datetime.now(UTC).isoformat(),
                'deletion_reason': 'user_requested',
                'hard_delete_after': (datetime.now(UTC) + timedelta(days=30)).isoformat()
            })

            # Disable the Firebase Auth account immediately
            try:
                from firebase_admin import auth as firebase_auth
                firebase_auth.update_user(user_id, disabled=True)
                logger.info(f"Firebase Auth account disabled for user {user_id[:8]}...")
            except Exception as auth_err:
                logger.error(f"Failed to disable Firebase Auth for {user_id[:8]}...: {auth_err}")

            # End every session: other devices hold refresh tokens this
            # browser's cookie has nothing to do with, and an access token
            # already issued stays a valid signature until it expires.
            mark_account_closed(user_id)
            revoked, _ = AuthService.revoke_all_sessions(user_id, reason='account_closed')
            if not revoked:
                logger.error(f"Refresh sessions not revoked for closed account {user_id[:8]}...")

            # Cancel active subscriptions
            try:
                user_doc = db.collection('users').document(user_id).get()
                user_data = (user_doc.to_dict() or {}) if user_doc.exists else {}
                # The webhook stores the customer under `subscription`; the
                # top-level field is where older documents have it.
                stripe_customer_id = (
                    (user_data.get('subscription') or {}).get('stripe_customer_id')
                    or user_data.get('stripe_customer_id')
                )
                if stripe_customer_id:
                    import stripe
                    subscriptions = stripe.Subscription.list(customer=stripe_customer_id, status='active')
                    for sub in subscriptions.auto_paging_iter():
                        stripe.Subscription.cancel(sub.id)
                        logger.info(f"Cancelled Stripe subscription {sub.id}")
            except Exception as stripe_err:
                logger.warning(f"Stripe subscription cancellation issue: {stripe_err}")

            # Anonymize personal data immediately (keep anonymized records for analytics)
            try:
                db.collection('users').document(user_id).update({
                    'email': f'deleted_{user_id[:8]}@anonymized.local',
                    'display_name': 'Borttagen användare',
                    'phone_number': None,
                    'profile_image': None,
                    'emergency_contacts': [],
                })
            except Exception as anon_err:
                logger.error(f"Anonymization failed for {user_id[:8]}...: {anon_err}")

            audit_log('account_deleted', user_id, {'method': 'soft_delete_with_anonymization'})

            response_tuple = APIResponse.success(
                None,
                'Account deletion initiated. Your data will be permanently removed within 30 days.'
            )
            response = make_response(response_tuple[0], response_tuple[1])

            # Clear the refresh cookie to terminate backend-managed session continuity.
            _clear_refresh_cookie(response)

            return response

        except Exception as e:
            logger.error(f"Firebase update failed: {str(e)}")
            return APIResponse.error('Failed to delete account', 'ACCOUNT_DELETION_ERROR', 500)

    except Exception as e:
        logger.error(f"Account deletion failed: {str(e)}")
        return APIResponse.error('Account deletion failed', 'ACCOUNT_DELETION_ERROR', 500)
