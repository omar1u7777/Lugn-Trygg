import logging
from datetime import UTC, datetime, time

from flask import Blueprint, g, request

from src.firebase_config import db
from src.services.audit_service import audit_log
from src.services.auth_service import AuthService
from src.services.rate_limiting import rate_limit_by_endpoint
from src.utils.input_sanitization import sanitize_text
from src.utils.response_utils import APIResponse

notifications_bp = Blueprint('notifications', __name__)
logger = logging.getLogger(__name__)

_VALID_NOTIFICATION_TYPES = {'daily', 'reminder', 'exercise', 'mood', 'mood_check', 'streak', 'weekly', 'custom'}


@notifications_bp.route('/fcm-token', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def save_fcm_token():
    """Save FCM push notification token for user."""
    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('User ID missing from context')

        data = request.get_json(silent=True) or {}
        token = data.get('fcmToken')

        if not token:
            return APIResponse.bad_request("FCM token is missing")

        # Sanitize token
        token = sanitize_text(token, max_length=500)

        # Save FCM token to Firestore
        if db is None:
            return APIResponse.error("Database connection unavailable", "DB_ERROR", 503)

        user_ref = db.collection('users').document(user_id)
        user_ref.set({
            'fcmToken': token,
            'fcmTokenUpdated': datetime.now(UTC)
        }, merge=True)

        logger.info(f"✅ FCM token saved for user: {user_id[:8]}...")
        audit_log("fcm_token_saved", user_id, {"token_prefix": token[:20] + "..."})

        return APIResponse.success({
            "tokenSaved": True
        }, "Token saved successfully")

    except Exception as e:
        logger.exception(f"❌ Failed to save FCM token: {e}")
        return APIResponse.error("Failed to save token", "SAVE_ERROR", 500)


@notifications_bp.route('/settings', methods=['GET', 'POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def notification_settings():
    """Get or update notification settings."""
    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('User ID missing from context')

        if db is None:
            return APIResponse.error("Database connection unavailable", "DB_ERROR", 503)

        user_ref = db.collection('users').document(user_id)
        user_doc = user_ref.get()

        if request.method == 'GET':
            # Get current settings
            if user_doc.exists:
                user_data = user_doc.to_dict() or {}
                settings = {
                    'dailyRemindersEnabled': user_data.get('dailyRemindersEnabled', False),
                    'reminderTime': user_data.get('reminderTime', '09:00'),
                    'hasFcmToken': bool(user_data.get('fcmToken')),
                    'lastReminderSent': user_data.get('lastReminderSent')
                }
            else:
                settings = {
                    'dailyRemindersEnabled': False,
                    'reminderTime': '09:00',
                    'hasFcmToken': False,
                    'lastReminderSent': None
                }

            return APIResponse.success({
                "settings": settings
            }, "Notification settings retrieved")

        elif request.method == 'POST':
            # Update settings
            data = request.get_json(silent=True) or {}
            enabled = data.get('dailyRemindersEnabled')
            reminder_time = data.get('reminderTime')

            update_data: dict = {
                'notificationSettingsUpdated': datetime.now(UTC)
            }

            if enabled is not None:
                update_data['dailyRemindersEnabled'] = bool(enabled)
            if reminder_time:
                reminder_time = sanitize_text(reminder_time, max_length=10)
                # Validate time format
                try:
                    time.fromisoformat(reminder_time)
                    update_data['reminderTime'] = reminder_time
                except ValueError:
                    return APIResponse.bad_request("Invalid time format. Use HH:MM")

            user_ref.set(update_data, merge=True)

            logger.info(f"✅ Notification settings updated for user: {user_id[:8]}")
            audit_log("notification_settings_updated", user_id, update_data)

            return APIResponse.success({
                "updated": True
            }, "Notification settings updated")

        return APIResponse.error("Invalid method", "INVALID_METHOD", 400)

    except Exception as e:
        logger.exception(f"❌ Failed to handle notification settings: {e}")
        return APIResponse.error("Failed to handle notification settings", "SETTINGS_ERROR", 500)
