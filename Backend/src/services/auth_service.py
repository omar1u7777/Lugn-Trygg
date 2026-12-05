import hashlib
import hmac
import json
import logging
import secrets
from datetime import UTC, datetime, timedelta
from functools import wraps
from typing import TYPE_CHECKING, Any

import jwt
import requests
from flask import jsonify, request
from google.cloud.firestore_v1.base_query import FieldFilter
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    UserVerificationRequirement,
)

from src.utils.log_ref import log_ref

from ..config import (
    ACCESS_TOKEN_EXPIRES,
    FIREBASE_WEB_API_KEY,
    JWT_AUDIENCE,
    JWT_ISSUER,
    JWT_REFRESH_SECRET_KEY,
    JWT_SECRET_KEY,
    LOCKOUT_DURATION_MINUTES_FIRST,
    LOCKOUT_DURATION_MINUTES_SECOND,
    LOCKOUT_DURATION_MINUTES_THIRD,
    MAX_FAILED_LOGIN_ATTEMPTS,
    REFRESH_TOKEN_EXPIRES,
    WEBAUTHN_ORIGIN,
    WEBAUTHN_RP_ID,
    WEBAUTHN_RP_NAME,
)
from ..firebase_config import auth as firebase_auth
from ..firebase_config import db
from ..models.user import User
from ..repositories import AuthRepository
from ..services.audit_service import AuditService
from ..utils import convert_email_to_punycode  # Flyttad till utils.py
from ..utils.error_handling import (
    ValidationError,
    handle_service_errors,
)
from .tamper_detection_service import tamper_detection_service

# Type checking imports for Pylance
if TYPE_CHECKING:
    from firebase_admin import auth as _firebase_auth_type
    from google.cloud.firestore import Client as _FirestoreClient

# Runtime type hints with None fallback for lazy initialization
_db: "_FirestoreClient" = db  # type: ignore[assignment]
_auth: "_firebase_auth_type" = firebase_auth  # type: ignore[assignment]


from src.utils.account_status import is_account_closed

logger = logging.getLogger(__name__)

# Sign-in error codes from Firebase that login_user acts on. The reply belongs
# to a request that carried the user's password, so none of its text is logged
# or re-raised: the code returned is always one of these strings, or OTHER.
_FIREBASE_SIGNIN_ERRORS = (
    'INVALID_LOGIN_CREDENTIALS',
    'INVALID_PASSWORD',
    'EMAIL_NOT_FOUND',
    'INVALID_EMAIL',
    'USER_DISABLED',
    'OPERATION_NOT_ALLOWED',
    'TOO_MANY_ATTEMPTS_TRY_LATER',
)


def _firebase_signin_error(response: Any) -> str:
    """The known error code in a failed Firebase sign-in reply, or OTHER."""
    try:
        message = str(response.json()['error']['message'])
    except (ValueError, KeyError, TypeError):
        return 'OTHER'
    # Some codes carry an explanation: "TOO_MANY_ATTEMPTS_TRY_LATER : Access ..."
    for code in _FIREBASE_SIGNIN_ERRORS:
        if message == code or message.startswith(code + ' '):
            return code
    return 'OTHER'


def _mask_email(email: str) -> str:
    """Mask email for safe logging: user@example.com -> u***@example.com"""
    if not email or '@' not in email:
        return '***'
    local, domain = email.rsplit('@', 1)
    masked_local = local[0] + '***' if local else '***'
    return f"{masked_local}@{domain}"

class AuthService:
    @staticmethod
    @handle_service_errors
    def register_user(email: str, password: str, profile_data: dict[str, Any] | None = None) -> User:
        """
        Register a new user in Firebase Authentication

        Args:
            email: User's email address
            password: User's password

        Returns:
            User object on success

        Raises:
            ValidationError: If email or password is invalid
            ServiceError: If registration fails
        """
        from firebase_admin import auth as firebase_auth_module

        from ..utils.error_handling import ServiceError as _ServiceError

        # Validate required fields
        if not email or not password:
            raise ValidationError("Email and password are required")

        # Create user in Firebase Authentication
        try:
            firebase_user = _auth.create_user(email=email, password=password)
        except firebase_auth_module.EmailAlreadyExistsError as err:
            raise _ServiceError(
                "En användare med denna e-postadress finns redan",
                "EMAIL_ALREADY_EXISTS"
            ) from err
        except firebase_auth_module.InvalidDynamicLinkDomainError as err:
            raise _ServiceError(
                "Ogiltig e-postadress",
                "INVALID_EMAIL"
            ) from err
        except Exception as firebase_error:
            logger.error(f"Firebase create_user failed: {type(firebase_error).__name__}: {firebase_error}")
            # The reply is shown to the person registering; the cause stays in the log.
            raise _ServiceError("Registrering misslyckades", "FIREBASE_ERROR") from firebase_error

        # Convert email to Punycode and persist profile atomically with rollback
        punycode_email = convert_email_to_punycode(email)
        user_data = {
            "email": email,
            "email_punycode": punycode_email,
            "created_at": datetime.now(UTC).isoformat(),
            "last_login": None,
        }
        if profile_data:
            user_data.update(profile_data)

        try:
            repo = AuthRepository()
            repo.create_user_profile(str(firebase_user.uid), user_data)
        except Exception as firestore_error:
            logger.error(
                "Firestore profile creation failed during registration, rolling back Firebase user %s: %s",
                str(firebase_user.uid),
                str(firestore_error),
            )
            try:
                _auth.delete_user(firebase_user.uid)
            except Exception as rollback_error:
                logger.critical(
                    "Registration rollback failed for Firebase user %s: %s",
                    str(firebase_user.uid),
                    str(rollback_error),
                )
            raise _ServiceError(
                "Registrering misslyckades vid datalagring. Inga partiella konton skapades.",
                "REGISTRATION_ATOMICITY_ERROR",
            ) from firestore_error

        user = User(uid=str(firebase_user.uid), email=str(email))
        logger.info("✅ User registered: %s", log_ref(firebase_user.uid))

        # Audit log
        AuthService._audit_log("USER_REGISTER", str(firebase_user.uid), {"email": _mask_email(email)})

        return user

    @staticmethod
    def verify_user_identity(user_id: str) -> tuple[User | None, str | None]:
        """Verify user identity for account changes"""
        try:
            # Get user record from Firebase Auth
            user_record = _auth.get_user(user_id)
            user = User(uid=str(user_record.uid), email=str(user_record.email))
            return user, None

        except Exception as e:
            logger.error(f"User verification failed for user {user_id}: {str(e)}")
            return None, "User could not be verified"

    @staticmethod
    def login_user(email: str, password: str) -> tuple[User | None, str | None, str | None, str | None]:
        """
        Login user with email and password

        Args:
            email: User's email address
            password: User's password

        Returns:
            Tuple of (user, error, access_token, refresh_token)
        """
        logger.info(f"🔐 Starting login attempt for email: {_mask_email(email)}")
        try:
            # Check for account lockout
            is_locked, lockout_message = AuthService.check_account_lockout(email)
            if is_locked:
                logger.warning(f"🚫 Login attempt blocked for locked account: {_mask_email(email)}")
                logger.info(f"🔐 Account lockout detected for {_mask_email(email)}")

                # Record security event for locked account access attempt
                tamper_detection_service.record_event(
                    event_type='LOCKED_ACCOUNT_ACCESS',
                    message=f'Login attempt on locked account: {_mask_email(email)}',
                    severity='high',
                    metadata={
                        'email_masked': _mask_email(email),
                        'ip': request.remote_addr if request else 'unknown',
                        'lockout_message': lockout_message
                    }
                )

                return None, lockout_message, None, None
            logger.info(f"🔐 No account lockout for {_mask_email(email)}")

            # Sign in using Firebase REST API (Admin SDK doesn't support password auth)
            firebase_signin_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
            signin_response = requests.post(firebase_signin_url, json={
                "email": email,
                "password": password,
                "returnSecureToken": True
            }, timeout=10)

            if signin_response.status_code != 200:
                error_code = _firebase_signin_error(signin_response)
                logger.warning("Firebase login failed: %s", error_code)
                raise Exception(f"Firebase auth failed: {error_code}")

            signin_data = signin_response.json()
            user_uid = signin_data.get("localId")
            user_email = signin_data.get("email")

            if not user_uid:
                raise Exception("No user ID returned from Firebase")

            # Reset failed attempts on successful login
            AuthService.reset_failed_attempts(email)

            # Generate tokens
            access_token, refresh_token = AuthService.issue_session_tokens(user_uid)

            try:
                AuthRepository().update_last_login(user_uid)
            except Exception:
                logger.warning("Failed to update last_login for %s", log_ref(user_uid))

            user = User(uid=str(user_uid), email=str(user_email))
            logger.info("Login successful for %s", log_ref(user_uid))

            # Audit log
            AuthService._audit_log("USER_LOGIN", str(user_uid), {"email": _mask_email(email)})

            return user, None, access_token, refresh_token

        except Exception as e:
            # Only record failed attempts for credential errors, not infrastructure issues.
            # SECURITY: Firebase's MODERN error code for a wrong password/unknown
            # user is INVALID_LOGIN_CREDENTIALS (it stopped returning the legacy
            # INVALID_PASSWORD / EMAIL_NOT_FOUND codes to avoid user enumeration).
            # Without it in this list no failed attempt was ever recorded, so
            # account lockout — and therefore brute-force protection — NEVER
            # triggered. TOO_MANY_ATTEMPTS_TRY_LATER is Firebase's own throttle
            # signal and must also count.
            error_str = str(e).lower()
            is_credential_error = any(
                code in error_str
                for code in ('invalid_login_credentials', 'invalid_password',
                             'email_not_found', 'invalid_email', 'user_disabled',
                             'operation_not_allowed', 'too_many_attempts_try_later')
            )
            if is_credential_error:
                AuthService.record_failed_attempt(email)

            # Record security event for failed login
            tamper_detection_service.record_event(
                event_type='FAILED_LOGIN',
                message=f'Failed login attempt for: {_mask_email(email)}',
                severity='low',
                metadata={
                    'email_masked': _mask_email(email),
                    'ip': request.remote_addr if request else 'unknown',
                    'error': str(e)[:100]
                }
            )

            logger.exception(f"🔥 Login failed for {_mask_email(email)}")
            return None, "Invalid email or password", None, None

    @staticmethod
    def login_with_id_token(id_token: str) -> tuple[User | None, str | None, str | None, str | None]:
        """Verifierar Firebase ID-token och genererar JWT tokens med account lockout protection"""
        try:
            # Verify ID token with Firebase Admin SDK FIRST — do not trust
            # unverified JWT claims for security decisions (lockout check).
            decoded_token = _auth.verify_id_token(id_token)
            user_id = decoded_token['uid']
            email = decoded_token.get('email')

            # Check for account lockout AFTER token verification using trusted email
            if email:
                is_locked, lockout_message = AuthService.check_account_lockout(email)
                if is_locked:
                    logger.warning(f"🚫 Login attempt blocked for locked account: {_mask_email(email)}")

                    # Record security event for locked account access attempt
                    tamper_detection_service.record_event(
                        event_type='LOCKED_ACCOUNT_ACCESS',
                        message=f'ID token login attempt on locked account: {_mask_email(email)}',
                        severity='high',
                        metadata={
                            'email_masked': _mask_email(email),
                            'ip': request.remote_addr if request else 'unknown',
                            'lockout_message': lockout_message
                        }
                    )

                    return None, f"Account is locked out due to too many failed attempts. {lockout_message}", None, None

            # Get user data from Firebase Authentication
            user_record = _auth.get_user(user_id)

            # Reset failed attempts on successful login
            if email:
                AuthService.reset_failed_attempts(email)

            # Generate JWT access + refresh token session pair
            access_token, refresh_token = AuthService.issue_session_tokens(user_id)

            try:
                AuthRepository().update_last_login(user_id)
            except Exception:
                logger.warning("Failed to update last_login for user %s", user_id)

            user = User(uid=str(user_record.uid), email=str(user_record.email))
            logger.info("✅ Login successful for %s", log_ref(user_record.uid))

            # Audit log
            AuthService._audit_log("USER_LOGIN", str(user_record.uid), {"email": _mask_email(str(user_record.email))})

            return user, None, access_token, refresh_token

        except Exception as e:
            # Do NOT extract email from unverified token for failed attempt
            # recording — an attacker could craft tokens with a victim's email
            # to lock out their account (DoS).
            logger.exception(f"🔥 ID token verification failed: {str(e)}")
            return None, "Invalid ID token", None, None


    @staticmethod
    def generate_access_token(user_id: str) -> str:
        """Generate JWT access token"""
        return jwt.encode({
            "sub": user_id,
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + ACCESS_TOKEN_EXPIRES,
            "type": "access",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        }, JWT_SECRET_KEY, algorithm="HS256")

    @staticmethod
    def generate_pending_2fa_token(user_id: str) -> str:
        """Generate a short-lived token that ONLY authorizes the /verify-2fa
        exchange — never normal API access.

        When a user has 2FA enabled, login must not hand out a full session
        before the second factor is proven. This token has type
        'pending_2fa', which verify_token (which requires type == 'access')
        rejects for every protected route. It expires in 5 minutes.
        """
        return jwt.encode({
            "sub": user_id,
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "type": "pending_2fa",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        }, JWT_SECRET_KEY, algorithm="HS256")

    @staticmethod
    def verify_pending_2fa_token(token: str) -> tuple[str | None, str | None]:
        """Verify a pending-2fa token and return (user_id, error).

        Only accepts tokens of type 'pending_2fa'. Used exclusively by the
        /verify-2fa endpoint to identify the half-authenticated user.
        """
        try:
            if not token or token.count(".") != 2:
                return None, "Invalid token format"
            payload = jwt.decode(
                token,
                JWT_SECRET_KEY,
                algorithms=["HS256"],
                options={"require": ["exp", "sub", "type"]},
                issuer=JWT_ISSUER,
                audience=JWT_AUDIENCE,
            )
            if payload.get("type") != "pending_2fa":
                return None, "Invalid token type"
            user_id = payload.get("sub")
            if not isinstance(user_id, str) or len(user_id) < 10:
                return None, "Invalid user ID in token"
            return user_id, None
        except jwt.ExpiredSignatureError:
            return None, "2FA session expired, please log in again"
        except jwt.InvalidTokenError:
            return None, "Invalid 2FA token"
        except Exception:
            logger.exception("Pending 2FA token verification failed")
            return None, "Internal error during token verification"

    @staticmethod
    def generate_refresh_token(user_id: str) -> str:
        """Generate JWT refresh token with unique jti for single-use enforcement"""
        return jwt.encode({
            "sub": user_id,
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + REFRESH_TOKEN_EXPIRES,
            "jti": secrets.token_hex(16),
            "type": "refresh",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        }, JWT_REFRESH_SECRET_KEY, algorithm="HS256")

    @staticmethod
    def _decode_refresh_token(refresh_token: str, verify_exp: bool = True) -> dict[str, Any]:
        return jwt.decode(
            refresh_token,
            JWT_REFRESH_SECRET_KEY,
            algorithms=["HS256"],
            options={"verify_exp": verify_exp},
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
        )

    @staticmethod
    def _refresh_expiry_from_payload(payload: dict[str, Any]) -> datetime:
        exp = payload.get("exp")
        if isinstance(exp, int | float):
            return datetime.fromtimestamp(exp, UTC)
        if isinstance(exp, datetime):
            return exp.astimezone(UTC)
        raise ValueError("Refresh token saknar giltig exp-claim")

    @staticmethod
    def issue_session_tokens(user_id: str) -> tuple[str, str]:
        """Issue access + refresh token and persist hashed refresh session."""
        refresh_token = AuthService.generate_refresh_token(user_id)
        payload = AuthService._decode_refresh_token(refresh_token, verify_exp=False)
        jti = str(payload.get("jti", ""))
        if not jti:
            raise ValueError("Refresh token saknar jti")

        expires_at = AuthService._refresh_expiry_from_payload(payload)
        AuthRepository().store_refresh_session(user_id, jti, refresh_token, expires_at)
        access_token = AuthService.generate_access_token(user_id)
        return access_token, refresh_token

    @staticmethod
    def _validate_refresh_session(refresh_token: str) -> tuple[str | None, str | None, dict[str, Any] | None, str | None]:
        """Validate refresh token against JWT claims, blacklist and stored hashed session."""
        try:
            payload = AuthService._decode_refresh_token(refresh_token)
        except jwt.ExpiredSignatureError:
            return None, None, None, "Refresh token has expired"
        except jwt.InvalidTokenError:
            return None, None, None, "Invalid refresh token"

        user_id = str(payload.get("sub", "")).strip()
        jti = str(payload.get("jti", "")).strip()
        if not user_id or not jti:
            return None, None, None, "Invalid refresh token"

        repo = AuthRepository()
        if repo.is_refresh_jti_blacklisted(jti):
            return None, None, None, "Refresh token has been revoked"

        session = repo.get_refresh_session(user_id, jti)
        if not session:
            return None, None, None, "Refresh token session not found"

        if bool(session.get("revoked")):
            return None, None, None, "Refresh token has been revoked"

        expected_hash = str(session.get("token_hash", ""))
        actual_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        if not expected_hash or not hmac.compare_digest(expected_hash, actual_hash):
            try:
                expires_at = AuthService._refresh_expiry_from_payload(payload)
                repo.blacklist_refresh_jti(user_id, jti, expires_at, "token_hash_mismatch")
                repo.revoke_all_user_sessions(user_id, "token_hash_mismatch")
            except Exception:
                logger.warning("Failed to apply defensive revocation for user %s", user_id)
            return None, None, None, "Refresh token has been revoked"

        # A closed account gets no new tokens, whatever sessions it still has.
        if repo.get_user_profile(user_id).get("is_active") is False:
            return None, None, None, "Account is closed"

        return user_id, jti, payload, None

    @staticmethod
    def rotate_refresh_token(refresh_token: str) -> tuple[dict[str, str] | None, str | None]:
        """Rotate refresh token and return a new access+refresh pair."""
        try:
            user_id, old_jti, old_payload, error = AuthService._validate_refresh_session(refresh_token)
            if error or not user_id or not old_jti or not old_payload:
                return None, error or "Invalid refresh token"

            repo = AuthRepository()
            old_expiry = AuthService._refresh_expiry_from_payload(old_payload)
            repo.blacklist_refresh_jti(user_id, old_jti, old_expiry, "rotated")
            repo.revoke_refresh_session(user_id, old_jti, "rotated")

            new_access_token, new_refresh_token = AuthService.issue_session_tokens(user_id)
            return {
                "user_id": user_id,
                "access_token": new_access_token,
                "refresh_token": new_refresh_token,
            }, None
        except Exception as e:
            logger.exception("Refresh rotation failed: %s", str(e))
            return None, "Internal error during token refresh"

    @staticmethod
    def revoke_refresh_token(refresh_token: str, reason: str = "logout") -> tuple[bool, str | None]:
        """Revoke a specific refresh token and blacklist its jti."""
        try:
            user_id, jti, payload, error = AuthService._validate_refresh_session(refresh_token)
            if error or not user_id or not jti or not payload:
                return False, error or "Invalid refresh token"

            repo = AuthRepository()
            expiry = AuthService._refresh_expiry_from_payload(payload)
            repo.blacklist_refresh_jti(user_id, jti, expiry, reason)
            repo.revoke_refresh_session(user_id, jti, reason)
            return True, None
        except Exception as e:
            logger.exception("Refresh token revocation failed: %s", str(e))
            return False, "Internal error during token revocation"

    @staticmethod
    def revoke_all_sessions(user_id: str, reason: str = "security_event") -> tuple[bool, str | None]:
        """Revoke all active refresh sessions for a user."""
        try:
            AuthRepository().revoke_all_user_sessions(user_id, reason)
            return True, None
        except Exception as e:
            logger.exception("Failed to revoke all sessions for user %s: %s", user_id, str(e))
            return False, "Internal error during session revocation"

    @staticmethod
    def logout(user_id: str, refresh_token: str | None = None) -> tuple[str | None, str | None]:
        """Remove refresh token on logout"""
        try:
            if refresh_token:
                _, revoke_error = AuthService.revoke_refresh_token(refresh_token, reason="logout")
                if revoke_error:
                    logger.warning("Targeted refresh token revoke failed for %s: %s", log_ref(user_id), type(revoke_error).__name__)
                    AuthRepository().revoke_all_user_sessions(user_id, "logout_fallback")
            else:
                AuthRepository().revoke_all_user_sessions(user_id, "logout")

            logger.info(f"✅ User with UID: {user_id} has been logged out successfully.")

            # Audit log
            AuthService._audit_log("USER_LOGOUT", user_id, {})

            return "Logout successful", None
        except Exception as e:
            logger.exception(f"🔥 Error during logout: {str(e)}")
            return None, "Internal error during logout"

    @staticmethod
    def verify_token(token: str) -> tuple[str | None, str | None]:
        """Verify JWT token and return user_id if valid"""
        # CRITICAL FIX: Enhanced token validation with security checks
        try:
            # CRITICAL FIX: Validate token format before decoding
            if not token or len(token) < 20:
                logger.warning("⚠️ Invalid token format (too short)")
                return None, "Invalid token format"

            # CRITICAL FIX: Validate token structure (JWT has 3 parts separated by dots)
            if token.count('.') != 2:
                logger.warning("⚠️ Invalid token structure")
                return None, "Invalid token format"

            # Decode and verify token — require mandatory claims (exp, sub, type)
            payload = jwt.decode(
                token,
                JWT_SECRET_KEY,
                algorithms=["HS256"],
                options={"require": ["exp", "sub", "type"]},
                issuer=JWT_ISSUER,
                audience=JWT_AUDIENCE,
            )
            user_id = payload.get("sub")

            # Verify token type claim — only access tokens are accepted
            token_type = payload.get("type")
            if token_type != "access":
                logger.warning("⚠️ Invalid token type: %s", token_type)
                return None, "Invalid token type"

            if not user_id:
                logger.warning("⚠️ Token missing user_id (sub claim)")
                return None, "Invalid token content"

            # CRITICAL FIX: Validate user_id format (should be alphanumeric)
            if not isinstance(user_id, str) or len(user_id) < 10:
                logger.warning(f"⚠️ Invalid user_id format: {user_id}")
                return None, "Invalid user ID in token"

            # A token issued before its account was closed is still a valid
            # signature. No database read: see account_status.
            if is_account_closed(user_id):
                return None, "Account is closed"

            return user_id, None

        except jwt.ExpiredSignatureError:
            logger.warning("⚠️ Token expired")
            return None, "Token has expired"
        except jwt.InvalidTokenError as e:
            logger.warning(f"⚠️ Invalid token: {str(e)}")
            return None, "Invalid token"
        except Exception as e:
            logger.exception(f"🔥 Token verification failed: {str(e)}")
            return None, "Internal error during token verification"

    @staticmethod
    def jwt_required(f):
        """Decorator requiring valid JWT token - OPTIMIZED for performance"""
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask import g, request

            # Fast-path for OPTIONS preflight requests
            if request.method == 'OPTIONS':
                return ('', 204)

            # Get and validate authorization header
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid Authorization header"}), 401

            token = auth_header.split(" ")[1]
            user_id, error = AuthService.verify_token(token)
            if error:
                return jsonify({"error": error}), 401

            # Set user_id in Flask g context
            g.user_id = user_id

            # The shared demo account is read-only (utils/demo_account.py).
            from ..utils.demo_account import blocks_write
            if blocks_write(user_id, request.method, request.path):
                return jsonify({
                    "success": False,
                    "error": "DEMO_READ_ONLY",
                    "message": "The demo account is read-only",
                }), 403

            return f(*args, **kwargs)
        return decorated_function

    # WebAuthn 2FA Methods
    @staticmethod
    def generate_webauthn_challenge(user_id: str) -> dict[str, Any]:
        """Generate WebAuthn challenge for registration using proper WebAuthn library"""
        try:
            # Generate registration options using webauthn library
            registration_options = generate_registration_options(
                rp_id=WEBAUTHN_RP_ID,
                rp_name=WEBAUTHN_RP_NAME,
                user_id=user_id.encode('utf-8'),
                user_name=user_id,
                user_display_name=user_id,
                authenticator_selection=AuthenticatorSelectionCriteria(
                    user_verification=UserVerificationRequirement.REQUIRED
                ),
            )

            # Store challenge temporarily
            challenge_b64 = bytes_to_base64url(registration_options.challenge)
            _db.collection("webauthn_challenges").document(user_id).set({
                "challenge": challenge_b64,
                "created_at": datetime.now(UTC).isoformat(),
                "type": "registration"
            })

            # Convert to dict for JSON response
            options_dict = json.loads(options_to_json(registration_options))
            return options_dict

        except Exception as e:
            logger.error(f"Failed to generate WebAuthn challenge: {str(e)}")
            raise

    @staticmethod
    def register_webauthn_credential(user_id: str, credential_data: dict[str, Any]) -> bool:
        """Register WebAuthn credential with full cryptographic verification"""
        try:
            # Get stored challenge
            challenge_doc = _db.collection("webauthn_challenges").document(user_id).get()
            if not challenge_doc.exists:
                logger.warning(f"No challenge found for user {user_id}")
                return False

            challenge_data = challenge_doc.to_dict()
            if not challenge_data:
                logger.warning(f"Empty challenge data for user {user_id}")
                return False

            stored_challenge_b64 = challenge_data.get("challenge")
            if not stored_challenge_b64:
                logger.warning(f"No challenge stored for user {user_id}")
                return False

            # Convert stored challenge back to bytes
            expected_challenge = base64url_to_bytes(stored_challenge_b64)

            # Verify the registration response using webauthn library
            verification = verify_registration_response(
                credential=credential_data,
                expected_challenge=expected_challenge,
                expected_origin=WEBAUTHN_ORIGIN,
                expected_rp_id=WEBAUTHN_RP_ID,
                require_user_verification=True
            )

            # Store verified credential
            credential_id_b64 = bytes_to_base64url(verification.credential_id)
            public_key_b64 = bytes_to_base64url(verification.credential_public_key)

            _db.collection("webauthn_credentials").document(credential_id_b64).set({
                "user_id": user_id,
                "credential_id": credential_id_b64,
                "public_key": public_key_b64,
                "sign_count": verification.sign_count,
                "created_at": datetime.now(UTC).isoformat()
            })

            # Clean up challenge
            _db.collection("webauthn_challenges").document(user_id).delete()

            # Audit log
            audit_service = AuditService()
            audit_service.log_event("WEBAUTHN_REGISTER", user_id, {"credential_id": credential_id_b64})

            logger.info("WebAuthn credential registered for %s", log_ref(user_id))
            return True

        except Exception as e:
            logger.error(f"WebAuthn registration failed: {str(e)}")
            return False

    @staticmethod
    def authenticate_webauthn(user_id: str) -> dict[str, Any] | None:
        """Generate WebAuthn authentication options"""
        try:
            # Get stored credentials for this user
            credentials_query = _db.collection("webauthn_credentials").where(filter=FieldFilter("user_id", "==", user_id)).stream()
            credential_ids = []
            for doc in credentials_query:
                cred_data = doc.to_dict()
                credential_ids.append(base64url_to_bytes(cred_data["credential_id"]))

            if not credential_ids:
                logger.warning("No WebAuthn credentials found for %s", log_ref(user_id))
                return None

            # Generate authentication options using webauthn library
            auth_options = generate_authentication_options(
                rp_id=WEBAUTHN_RP_ID,
                challenge=secrets.token_bytes(32),
                allow_credentials=credential_ids,
                user_verification=UserVerificationRequirement.REQUIRED
            )

            # Store challenge temporarily
            challenge_b64 = bytes_to_base64url(auth_options.challenge)
            _db.collection("webauthn_challenges").document(user_id).set({
                "challenge": challenge_b64,
                "created_at": datetime.now(UTC).isoformat(),
                "type": "authentication"
            })

            # Convert to dict for JSON response
            options_dict = json.loads(options_to_json(auth_options))
            return options_dict

        except Exception as e:
            logger.error(f"WebAuthn auth challenge generation failed: {str(e)}")
            return None

    @staticmethod
    def verify_webauthn_assertion(user_id: str, assertion_data: dict[str, Any]) -> bool:
        """Verify WebAuthn assertion with full cryptographic verification"""
        try:
            # Get stored challenge
            challenge_doc = _db.collection("webauthn_challenges").document(user_id).get()
            if not challenge_doc.exists:
                logger.warning(f"No challenge found for user {user_id}")
                return False

            challenge_data = challenge_doc.to_dict()
            if not challenge_data:
                logger.warning(f"Empty challenge data for user {user_id}")
                return False

            stored_challenge_b64 = challenge_data.get("challenge")
            if not stored_challenge_b64:
                logger.warning(f"No challenge stored for user {user_id}")
                return False

            # Get the credential being used
            credential_id_b64 = assertion_data.get("id")
            if not credential_id_b64:
                logger.warning("No credential ID in assertion")
                return False

            # Get stored credential
            credential_doc = _db.collection("webauthn_credentials").document(credential_id_b64).get()
            if not credential_doc.exists:
                logger.warning(f"Credential {credential_id_b64} not found")
                return False

            cred_data = credential_doc.to_dict()
            if not cred_data:
                logger.warning(f"Empty credential data for {credential_id_b64}")
                return False

            if cred_data.get("user_id") != user_id:
                logger.warning(f"Credential does not belong to user {user_id}")
                return False

            # Convert stored data back to bytes
            expected_challenge = base64url_to_bytes(stored_challenge_b64)
            credential_public_key = base64url_to_bytes(cred_data["public_key"])
            # credential_id already validated, no need to convert again
            # base64url_to_bytes(cred_data["credential_id"])

            # Verify the authentication response using webauthn library
            verification = verify_authentication_response(
                credential=assertion_data,
                expected_challenge=expected_challenge,
                expected_origin=WEBAUTHN_ORIGIN,
                expected_rp_id=WEBAUTHN_RP_ID,
                credential_public_key=credential_public_key,
                credential_current_sign_count=cred_data.get("sign_count", 0),
                require_user_verification=True
            )

            # Update sign count
            _db.collection("webauthn_credentials").document(credential_id_b64).update({
                "sign_count": verification.new_sign_count,
                "last_used": datetime.now(UTC).isoformat()
            })

            # Clean up challenge
            _db.collection("webauthn_challenges").document(user_id).delete()

            # Audit log
            audit_service = AuditService()
            audit_service.log_event("WEBAUTHN_AUTH", user_id, {"success": True, "credential_id": credential_id_b64})

            logger.info(f"WebAuthn authentication successful for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"WebAuthn assertion verification failed: {str(e)}")
            return False

    # Account Lockout Methods
    @staticmethod
    def check_account_lockout(email: str) -> tuple[bool, str | None]:
        """Check if account is currently locked out"""
        try:
            # Get failed attempts document (keyed by email hash)
            email_hash = hashlib.sha256(email.lower().encode()).hexdigest()
            doc_ref = _db.collection("failed_login_attempts").document(email_hash)
            doc = doc_ref.get()

            if not doc.exists:
                return False, None

            data = doc.to_dict()
            if not data:
                return False, None

            lockout_until = data.get("lockout_until")

            if lockout_until:
                # Parse the lockout_until timestamp
                from ..utils.timestamp_utils import parse_iso_timestamp
                lockout_time = parse_iso_timestamp(lockout_until, default_to_now=False)
                current_time = datetime.now(UTC)

                if current_time < lockout_time:
                    remaining_minutes = int((lockout_time - current_time).total_seconds() / 60)
                    return True, f"Account is locked out. Try again in {remaining_minutes} minutes."
                else:
                    # Lockout has expired, reset attempts
                    AuthService.reset_failed_attempts(email)
                    return False, None

            return False, None

        except Exception as e:
            logger.error(f"Error checking account lockout for {_mask_email(email)}: {str(e)}")
            return False, None

    @staticmethod
    def record_failed_attempt(email: str):
        """Record a failed login attempt.

        Uses a Firestore transaction so that the read-modify-write of
        attempt_count is atomic. Without this, concurrent failed logins could
        each read the same count and overwrite each other, letting an attacker
        bypass the lockout via parallel requests.
        """
        try:
            from google.cloud import firestore

            # Hash email to create a safe Firestore document ID
            # (raw emails contain dots/@ which can cause issues)
            email_hash = hashlib.sha256(email.lower().encode()).hexdigest()
            doc_ref = _db.collection("failed_login_attempts").document(email_hash)
            current_time = datetime.now(UTC).isoformat()

            transaction = _db.transaction()

            @firestore.transactional
            def _record_in_transaction(txn) -> int:
                snapshot = doc_ref.get(transaction=txn)
                if snapshot.exists:
                    data = snapshot.to_dict() or {}
                    attempt_count = data.get("attempt_count", 0) + 1

                    # Calculate lockout duration based on attempt count
                    lockout_until = None
                    if attempt_count >= MAX_FAILED_LOGIN_ATTEMPTS:
                        if attempt_count < MAX_FAILED_LOGIN_ATTEMPTS * 2:
                            lockout_minutes = LOCKOUT_DURATION_MINUTES_FIRST
                        elif attempt_count < MAX_FAILED_LOGIN_ATTEMPTS * 3:
                            lockout_minutes = LOCKOUT_DURATION_MINUTES_SECOND
                        else:
                            lockout_minutes = LOCKOUT_DURATION_MINUTES_THIRD

                        lockout_until = (datetime.now(UTC) + timedelta(minutes=lockout_minutes)).isoformat()

                    txn.update(doc_ref, {
                        "attempt_count": attempt_count,
                        "last_attempt": current_time,
                        "lockout_until": lockout_until,
                    })
                    return attempt_count

                txn.set(doc_ref, {
                    "email_hash": email_hash,
                    "attempt_count": 1,
                    "last_attempt": current_time,
                    "lockout_until": None,
                    "created_at": current_time,
                })
                return 1

            attempt_count = _record_in_transaction(transaction)
            logger.warning(f"Failed login attempt recorded for {_mask_email(email)}, count: {attempt_count}")

        except Exception as e:
            logger.error(f"Error recording failed attempt for {_mask_email(email)}: {str(e)}")

    @staticmethod
    def reset_failed_attempts(email: str):
        """Reset failed attempts after successful login"""
        try:
            email_hash = hashlib.sha256(email.lower().encode()).hexdigest()
            doc_ref = _db.collection("failed_login_attempts").document(email_hash)
            doc_ref.delete()
            logger.info(f"Failed attempts reset for {_mask_email(email)}")
        except Exception as e:
            logger.error(f"Error resetting failed attempts for {_mask_email(email)}: {str(e)}")

    # Password Reset Token Methods
    @staticmethod
    def generate_password_reset_token(user_id: str) -> str:
        """Generate a secure password reset token"""
        # Generate a cryptographically secure random token
        token = secrets.token_urlsafe(32)

        # Create token hash for storage (never store plain token)
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        # Store token in database with expiry (1 hour)
        expiry = (datetime.now(UTC) + timedelta(hours=1)).isoformat()

        try:
            _db.collection('password_reset_tokens').document(token_hash).set({
                'user_id': user_id,
                'created_at': datetime.now(UTC).isoformat(),
                'expires_at': expiry,
                'used': False
            })
            logger.info(f"Password reset token created for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to store password reset token: {str(e)}")
            raise

        return token

    @staticmethod
    def verify_password_reset_token(token: str) -> tuple[str | None, str | None]:
        """Verify a password reset token and return user_id if valid.

        The validity check and the "used" marking run inside a Firestore
        transaction so a token can only be consumed once even if two requests
        with the same token arrive concurrently.
        """

        # Hash the provided token
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        try:
            from google.cloud import firestore

            doc_ref = _db.collection('password_reset_tokens').document(token_hash)
            transaction = _db.transaction()

            @firestore.transactional
            def _consume(txn) -> tuple[str | None, str | None]:
                snapshot = doc_ref.get(transaction=txn)
                if not snapshot.exists:
                    return None, "Invalid or expired reset token"

                token_data = snapshot.to_dict() or {}
                if not token_data:
                    return None, "Invalid reset token"

                # Check if token is already used
                if token_data.get('used', False):
                    return None, "Reset token has already been used"

                # Check expiry
                expires_at = token_data.get('expires_at')
                if expires_at:
                    expiry_time = datetime.fromisoformat(expires_at) if isinstance(expires_at, str) else expires_at
                    if not hasattr(expiry_time, 'tzinfo') or expiry_time.tzinfo is None:
                        expiry_time = expiry_time.replace(tzinfo=UTC)
                    if datetime.now(UTC) > expiry_time:
                        return None, "Reset token has expired"

                user_id = token_data.get('user_id')
                if not user_id:
                    return None, "Invalid reset token"

                # Atomically mark token as used
                txn.update(doc_ref, {
                    'used': True,
                    'used_at': datetime.now(UTC).isoformat(),
                })
                return user_id, None

            user_id, error = _consume(transaction)
            if error:
                logger.warning("Password reset token rejected: %s", error)
            else:
                logger.info(f"Password reset token verified for user {user_id}")
            return user_id, error

        except Exception as e:
            logger.error(f"Failed to verify password reset token: {str(e)}")
            return None, "Token verification failed"

    # Audit Integration
    @staticmethod
    def _audit_log(event_type: str, user_id: str, details: dict[str, Any]):
        """Internal audit logging"""
        try:
            from flask import request
            audit_service = AuditService()
            audit_service.log_event(event_type, user_id, details,
                                   ip_address=request.remote_addr if request else None,
                                   user_agent=request.headers.get("User-Agent") if request else None)
        except Exception as e:
            logger.error(f"Audit logging failed: {str(e)}")
