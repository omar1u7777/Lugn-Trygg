"""
Privacy & GDPR Compliance Routes
Real backend implementation for data export and deletion
"""

import io
import json
import logging
import os
import re
from datetime import UTC, datetime
from typing import Any

from flask import Blueprint, g, request, send_file

# Import firebase_storage from firebase_config module
from src import firebase_config as _firebase_config
from src.firebase_config import auth, db
from src.services.audit_service import audit_log
from src.services.auth_service import AuthService
from src.services.rate_limiting import rate_limit_by_endpoint
from src.utils.account_status import clear_account_closed, mark_account_closed
from src.utils.response_utils import APIResponse


def verify_current_password(email: str, password: str) -> bool:
    # Imported here: auth_routes imports this module's blueprint siblings.
    from src.routes.auth_routes import verify_current_password as verify
    return verify(email, password)

firebase_storage = getattr(_firebase_config, 'firebase_storage', None)

# Optional service imports with fallback
try:
    from google.cloud.firestore import FieldFilter
except ImportError:
    FieldFilter = None

try:
    from src.services.data_retention_service import data_retention_service
except ImportError:
    data_retention_service = None

try:
    from src.services.consent_service import consent_service
except ImportError:
    consent_service = None

try:
    from src.services.breach_notification_service import breach_notification_service
except ImportError:
    breach_notification_service = None

privacy_bp = Blueprint('privacy', __name__)
logger = logging.getLogger(__name__)




@privacy_bp.route('/settings/<user_id>', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_privacy_settings(user_id: str):
    """Get user's privacy settings from Firestore."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            logger.warning(f"❌ PRIVACY - Unauthorized: {current_user_id[:8]} != {user_id[:8]}")
            return APIResponse.forbidden("Not authorized to view other users' settings")

        if db is None:
            return APIResponse.error("Database connection missing", "DB_ERROR", 503)

        # Get privacy settings from Firestore
        user_doc = db.collection('users').document(user_id).get()

        if not user_doc.exists:
            return APIResponse.not_found("User not found")

        user_data = user_doc.to_dict() or {}
        privacy_settings = user_data.get('privacy_settings', {
            'encryptLocalStorage': True,
            'dataRetentionDays': 365,
            'autoDeleteOldData': False,
            'allowAnalytics': True,
            'shareAnonymizedData': False
        })

        return APIResponse.success({
            'settings': privacy_settings
        }, "Privacy settings retrieved")

    except Exception as e:
        logger.exception(f"Error getting privacy settings: {e}")
        return APIResponse.error("Could not retrieve privacy settings", "FETCH_ERROR", 500)


@privacy_bp.route('/settings/<user_id>', methods=['PUT'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def update_privacy_settings(user_id: str):
    """Update user's privacy settings in Firestore."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            logger.warning(f"❌ PRIVACY - Unauthorized update: {current_user_id[:8]} != {user_id[:8]}")
            return APIResponse.forbidden("Not authorized to modify other users' settings")

        if db is None:
            return APIResponse.error("Database connection missing", "DB_ERROR", 503)

        data = request.get_json(silent=True) or {}
        settings = data.get('settings', {})

        # Validate settings
        allowed_keys = [
            'encryptLocalStorage',
            'dataRetentionDays',
            'autoDeleteOldData',
            'allowAnalytics',
            'shareAnonymizedData'
        ]

        validated_settings = {
            k: v for k, v in settings.items()
            if k in allowed_keys
        }

        # Update in Firestore — merge with existing settings, don't overwrite
        update_fields = {f'privacy_settings.{k}': v for k, v in validated_settings.items()}
        update_fields['updated_at'] = datetime.now(UTC)
        db.collection('users').document(user_id).update(update_fields)

        # Re-read merged settings so we return the full object
        updated_doc = db.collection('users').document(user_id).get()
        merged_settings = (updated_doc.to_dict() or {}).get('privacy_settings', validated_settings)

        logger.info(f"✅ Privacy settings updated for user {user_id[:8]}")
        audit_log('privacy_settings_updated', user_id, validated_settings)

        return APIResponse.success({
            'settings': merged_settings
        }, "Privacy settings updated")

    except Exception as e:
        logger.exception(f"Error updating privacy settings: {e}")
        return APIResponse.error("Could not update privacy settings", "UPDATE_ERROR", 500)


@privacy_bp.route('/export/<user_id>', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def export_user_data(user_id: str):
    """Export ALL user data (GDPR compliance)."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized to export other users' data")

        if db is None:
            return APIResponse.error("Database connection missing", "DB_ERROR", 503)

        logger.info(f"📦 Starting data export for user {user_id[:8]}")

        # Collect all user data from Firestore
        export_data: dict[str, Any] = {
            'exportMetadata': {
                'userId': user_id,
                'exportDate': datetime.now(UTC).isoformat(),
                'exportVersion': '1.0',
                'dataFormat': 'JSON'
            }
        }

        # 1. User Profile
        user_doc = db.collection('users').document(user_id).get()
        if user_doc.exists:
            export_data['userProfile'] = user_doc.to_dict() or {}
            logger.info("  ✓ User profile collected")

        # 2. Mood Entries
        moods_ref = db.collection('users').document(user_id).collection('moods')
        moods = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in moods_ref.stream()]
        export_data['moods'] = moods
        logger.info(f"  ✓ {len(moods)} mood entries collected")

        # 3. Memories — stored as top-level 'memories' collection
        memories_query = db.collection('memories').where(filter=FieldFilter('user_id', '==', user_id))
        memories = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in memories_query.stream()]
        export_data['memories'] = memories
        logger.info(f"  ✓ {len(memories)} memories collected")

        # 4. Chat Sessions (AI conversations)
        chat_sessions_ref = db.collection('users').document(user_id).collection('chat_sessions')
        chat_sessions = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in chat_sessions_ref.stream()]
        export_data['chatSessions'] = chat_sessions
        logger.info(f"  ✓ {len(chat_sessions)} chat sessions collected")

        # 5. Feedback Submissions
        feedback_query = db.collection('feedback').where(filter=FieldFilter('user_id', '==', user_id))
        feedback = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in feedback_query.stream()]
        export_data['feedback'] = feedback
        logger.info(f"  ✓ {len(feedback)} feedback entries collected")

        # 6. Achievements/Rewards
        achievements_ref = db.collection('users').document(user_id).collection('achievements')
        achievements = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in achievements_ref.stream()]
        export_data['achievements'] = achievements
        logger.info(f"  ✓ {len(achievements)} achievements collected")

        # 7. Referral Data (if any)
        referral_query = db.collection('referrals').where(filter=FieldFilter('referrer_id', '==', user_id))
        referrals = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in referral_query.stream()]
        export_data['referrals'] = referrals
        logger.info(f"  ✓ {len(referrals)} referrals collected")

        # 8. AI Conversations (separate from chat_sessions)
        ai_conversations_ref = db.collection('users').document(user_id).collection('ai_conversations')
        ai_conversations = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in ai_conversations_ref.stream()]
        export_data['aiConversations'] = ai_conversations
        logger.info(f"  ✓ {len(ai_conversations)} AI conversations collected")

        # 9. Journal Entries — stored as top-level 'journal_entries' collection
        journal_query = db.collection('journal_entries').where(filter=FieldFilter('user_id', '==', user_id))
        journal_entries = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in journal_query.stream()]
        export_data['journalEntries'] = journal_entries
        logger.info(f"  ✓ {len(journal_entries)} journal entries collected")

        # 10. Wellness Activities
        wellness_ref = db.collection('users').document(user_id).collection('wellness_activities')
        wellness_activities = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in wellness_ref.stream()]
        export_data['wellnessActivities'] = wellness_activities
        logger.info(f"  ✓ {len(wellness_activities)} wellness activities collected")

        # 11. Notifications — subcollection has no real writer (kept as a
        # harmless safety net); the actual notification history written by
        # notifications_routes.py lives in the top-level 'notifications'
        # collection keyed by 'userId'.
        notifications_ref = db.collection('users').document(user_id).collection('notifications')
        notifications = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in notifications_ref.stream()]
        top_level_notifications_query = db.collection('notifications').where(
            filter=FieldFilter('userId', '==', user_id)
        )
        notifications += [
            {**(doc.to_dict() or {}), 'id': doc.id} for doc in top_level_notifications_query.stream()
        ]
        export_data['notifications'] = notifications
        logger.info(f"  ✓ {len(notifications)} notifications collected")

        # 12. Subscription Data
        subscription_doc = db.collection('subscriptions').document(user_id).get()
        if subscription_doc.exists:
            export_data['subscription'] = subscription_doc.to_dict() or {}
            logger.info("  ✓ Subscription data collected")

        # 13. CBT Progress
        cbt_doc = db.collection('cbt_progress').document(user_id).get()
        if cbt_doc.exists:
            export_data['cbtProgress'] = cbt_doc.to_dict() or {}
            logger.info("  ✓ CBT progress collected")

        # 14. Crisis Assessments
        crisis_query = db.collection('crisis_assessments').where(filter=FieldFilter('user_id', '==', user_id))
        crisis_assessments = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in crisis_query.stream()]
        export_data['crisisAssessments'] = crisis_assessments
        logger.info(f"  ✓ {len(crisis_assessments)} crisis assessments collected")

        # 15. Safety Plans
        safety_doc = db.collection('safety_plans').document(user_id).get()
        if safety_doc.exists:
            export_data['safetyPlan'] = safety_doc.to_dict() or {}
            logger.info("  ✓ Safety plan collected")

        # 16. Sync History
        sync_query = db.collection('sync_history').where(filter=FieldFilter('user_id', '==', user_id))
        sync_entries = [{**(doc.to_dict() or {}), 'id': doc.id} for doc in sync_query.stream()]
        export_data['syncHistory'] = sync_entries
        logger.info(f"  ✓ {len(sync_entries)} sync history entries collected")

        # 17. Peer Chat Messages
        # Peer chat messages are keyed by session_id, not user_id — collect via presence
        presence_query = db.collection('peer_chat_presence').where(filter=FieldFilter('user_id', '==', user_id))
        user_sessions = [doc.id for doc in presence_query.stream()]
        peer_messages = []
        for sid in user_sessions:
            msg_query = db.collection('peer_chat_messages').where(filter=FieldFilter('session_id', '==', sid))
            for doc in msg_query.stream():
                peer_messages.append({**(doc.to_dict() or {}), 'id': doc.id})
        export_data['peerChatMessages'] = peer_messages
        logger.info(f"  ✓ {len(peer_messages)} peer chat messages collected")

        # Create JSON file
        json_data = json.dumps(export_data, indent=2, default=str, ensure_ascii=False)

        # Create in-memory file
        file_buffer = io.BytesIO()
        file_buffer.write(json_data.encode('utf-8'))
        file_buffer.seek(0)

        # Generate filename (sanitized to prevent path traversal)
        export_date = datetime.now(UTC).strftime('%Y-%m-%d')
        safe_user_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(user_id)[:16])
        filename = f"lugn-trygg-data-{safe_user_id}-{export_date}.json"

        logger.info("Data export completed for user %s - %d bytes", str(user_id)[:8], len(json_data))
        audit_log('data_exported', user_id, {'size_bytes': len(json_data)})

        # Return file for download
        return send_file(
            file_buffer,
            mimetype='application/json',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        logger.exception(f"Error exporting user data: {e}")
        return APIResponse.error("Could not export data", "EXPORT_ERROR", 500)


@privacy_bp.route('/delete/<user_id>', methods=['DELETE'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def delete_user_data(user_id: str):
    """Delete ALL user data permanently (GDPR compliance)."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized to delete other users' data")

        # Require confirmation parameter
        confirmation = request.args.get('confirm', '').lower()
        if confirmation != 'delete my data':
            return APIResponse.bad_request(
                "Confirmation required. Add: ?confirm=delete my data",
                "CONFIRMATION_REQUIRED"
            )

        # The same proof the account-closing route asks for. This route erases
        # at once, with no grace period, so a signed-in token alone (a phone
        # left unlocked, a stolen token) must not be enough.
        password = ((request.get_json(silent=True) or {}).get('password') or '').strip()
        if not password:
            return APIResponse.bad_request("Password is required", "PASSWORD_REQUIRED")
        user, identity_error = AuthService.verify_user_identity(user_id)
        if identity_error or not user or not verify_current_password(user.email, password):
            audit_log('data_deletion_failed', user_id, {'reason': 'invalid_password'})
            return APIResponse.unauthorized('Current password is incorrect')

        if db is None:
            return APIResponse.error("Database connection missing", "DB_ERROR", 503)

        mark_account_closed(user_id)
        AuthService.revoke_all_sessions(user_id, reason='account_erased')

        try:
            deletion_summary = purge_user_data(user_id)
        except Exception:
            # Not erased: let the person sign in again and retry, instead of
            # refusing their tokens for the rest of their lifetime.
            clear_account_closed(user_id)
            raise

        return APIResponse.success({
            'summary': deletion_summary
        }, "All your data has been permanently deleted")

    except Exception as e:
        logger.exception(f"Error deleting user data: {e}")
        return APIResponse.error("An internal error occurred during data deletion")


# Where a person's files are kept in the bucket: voice logs, and the photos
# and recordings of their memories, and the old audio memories stored in the
# bucket root as "memories_<uid>_<time>.mp3". The trailing "/" or "_" matters:
# without it the prefix for user-1 also matches user-10.
USER_FILE_PREFIXES = ('users/{user_id}/', 'memories/{user_id}/', 'memories_{user_id}_')


def _storage():
    """The storage module the upload routes use. Raises if it cannot be had."""
    from firebase_admin import storage
    return storage


def delete_user_files(user_id: str) -> int:
    """Delete every file the person has in the bucket. Returns the count.

    Raises what the bucket raises, including when it cannot be reached at
    all: "could not look" is not "no files", and the caller must be able to
    stop before it has deleted anything else.
    """
    bucket = _storage().bucket()
    deleted = 0
    for prefix in USER_FILE_PREFIXES:
        for blob in bucket.list_blobs(prefix=prefix.format(user_id=user_id)):
            blob.delete()
            deleted += 1
    return deleted


def purge_user_data(user_id: str) -> dict[str, Any]:
    """Permanently delete ALL data for `user_id` across every collection.

    Extracted from the delete route so it can be reused by an automated
    scheduled deletion job WITHOUT a request context. Contains no auth /
    confirmation logic — callers are responsible for authorization.

    Deletes user-owned subcollections under users/{uid}/*, top-level
    collections filtered by user id, and the crisis-data collections that
    were previously excluded (a GDPR gap for the most sensitive records).
    Returns the deletion summary.
    """
    logger.warning(f"🗑️  Starting PERMANENT data deletion for user {user_id[:8]}")

    deletion_summary: dict[str, Any] = {
        'userId': user_id,
        'deletionDate': datetime.now(UTC).isoformat(),
        'deletedCollections': []
    }

    # Files first (voice recordings). If the bucket fails, nothing has been
    # deleted yet and the account can be retried whole.
    files_deleted = delete_user_files(user_id)
    if files_deleted:
        deletion_summary['deletedCollections'].append({'collection': 'storage_files', 'count': files_deleted})

    def _delete_filtered(collection_name: str, field: str, summary_name: str | None = None):
        """Delete all top-level docs where `field == user_id`."""
        if FieldFilter is not None:
            query = db.collection(collection_name).where(filter=FieldFilter(field, '==', user_id))
        else:
            query = db.collection(collection_name).where(field, '==', user_id)
        docs = list(query.stream())
        for doc in docs:
            doc.reference.delete()
        if docs:
            deletion_summary['deletedCollections'].append({
                'collection': summary_name or collection_name,
                'count': len(docs)
            })
            logger.info(f"  ✓ Deleted {len(docs)} {summary_name or collection_name}")
        return len(docs)

    # 1. Delete Mood Entries
    moods_ref = db.collection('users').document(user_id).collection('moods')
    deleted_moods = _delete_collection(moods_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'moods',
        'count': deleted_moods
    })
    logger.info(f"  ✓ Deleted {deleted_moods} mood entries")

    # 2. Delete Memories — stored as top-level 'memories' collection
    memories_query = db.collection('memories').where(filter=FieldFilter('user_id', '==', user_id))
    memory_docs = list(memories_query.stream())
    for doc in memory_docs:
        doc.reference.delete()
    deleted_memories = len(memory_docs)
    deletion_summary['deletedCollections'].append({
        'collection': 'memories',
        'count': deleted_memories
    })
    logger.info(f"  ✓ Deleted {deleted_memories} memories")

    # 3. Delete Chat Sessions
    chat_ref = db.collection('users').document(user_id).collection('chat_sessions')
    deleted_chats = _delete_collection(chat_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'chat_sessions',
        'count': deleted_chats
    })
    logger.info(f"  ✓ Deleted {deleted_chats} chat sessions")

    # 4. Delete Achievements
    achievements_ref = db.collection('users').document(user_id).collection('achievements')
    deleted_achievements = _delete_collection(achievements_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'achievements',
        'count': deleted_achievements
    })
    logger.info(f"  ✓ Deleted {deleted_achievements} achievements")

    # 5. Delete Feedback
    feedback_query = db.collection('feedback').where(filter=FieldFilter('user_id', '==', user_id))
    feedback_docs = list(feedback_query.stream())
    for doc in feedback_docs:
        doc.reference.delete()
    deletion_summary['deletedCollections'].append({
        'collection': 'feedback',
        'count': len(feedback_docs)
    })
    logger.info(f"  ✓ Deleted {len(feedback_docs)} feedback entries")

    # 6. Delete Referrals
    referral_query = db.collection('referrals').where(filter=FieldFilter('referrer_id', '==', user_id))
    referral_docs = list(referral_query.stream())
    for doc in referral_docs:
        doc.reference.delete()
    deletion_summary['deletedCollections'].append({
        'collection': 'referrals',
        'count': len(referral_docs)
    })
    logger.info(f"  ✓ Deleted {len(referral_docs)} referrals")

    # 7. Delete AI Conversations
    ai_conversations_ref = db.collection('users').document(user_id).collection('ai_conversations')
    deleted_ai_conversations = _delete_collection(ai_conversations_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'ai_conversations',
        'count': deleted_ai_conversations
    })
    logger.info(f"  ✓ Deleted {deleted_ai_conversations} AI conversations")

    # 8. Delete Journal Entries — stored as top-level 'journal_entries' collection
    journal_query = db.collection('journal_entries').where(filter=FieldFilter('user_id', '==', user_id))
    journal_docs = list(journal_query.stream())
    for doc in journal_docs:
        doc.reference.delete()
    deleted_journal = len(journal_docs)
    deletion_summary['deletedCollections'].append({
        'collection': 'journal_entries',
        'count': deleted_journal
    })
    logger.info(f"  ✓ Deleted {deleted_journal} journal entries")

    # 9. Delete Wellness Activities
    wellness_ref = db.collection('users').document(user_id).collection('wellness_activities')
    deleted_wellness = _delete_collection(wellness_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'wellness_activities',
        'count': deleted_wellness
    })
    logger.info(f"  ✓ Deleted {deleted_wellness} wellness activities")

    # 10. Delete Notifications
    # The users/{uid}/notifications subcollection has no actual writer (kept
    # as a harmless no-op safety net); notifications_routes.py's real
    # notification-history writes go to the TOP-LEVEL 'notifications'
    # collection keyed by a 'userId' field — delete both.
    notifications_ref = db.collection('users').document(user_id).collection('notifications')
    deleted_notifications = _delete_collection(notifications_ref, batch_size=50)
    deletion_summary['deletedCollections'].append({
        'collection': 'notifications',
        'count': deleted_notifications
    })
    logger.info(f"  ✓ Deleted {deleted_notifications} notifications")
    _delete_filtered('notifications', 'userId', 'notifications (top-level)')

    # 11. Delete Subscription
    subscription_doc = db.collection('subscriptions').document(user_id)
    if subscription_doc.get().exists:
        subscription_doc.delete()
        deletion_summary['deletedCollections'].append({
            'collection': 'subscriptions',
            'count': 1
        })
        logger.info("  ✓ Deleted subscription")

    # 12. Delete CBT Progress
    cbt_doc = db.collection('cbt_progress').document(user_id)
    if cbt_doc.get().exists:
        cbt_doc.delete()
        deletion_summary['deletedCollections'].append({
            'collection': 'cbt_progress',
            'count': 1
        })
        logger.info("  ✓ Deleted CBT progress")

    # 13. Delete Crisis Assessments
    crisis_query = db.collection('crisis_assessments').where(filter=FieldFilter('user_id', '==', user_id))
    crisis_docs = list(crisis_query.stream())
    for doc in crisis_docs:
        doc.reference.delete()
    if crisis_docs:
        deletion_summary['deletedCollections'].append({
            'collection': 'crisis_assessments',
            'count': len(crisis_docs)
        })
        logger.info(f"  ✓ Deleted {len(crisis_docs)} crisis assessments")

    # 14. Delete Safety Plans
    safety_doc = db.collection('safety_plans').document(user_id)
    if safety_doc.get().exists:
        safety_doc.delete()
        deletion_summary['deletedCollections'].append({
            'collection': 'safety_plans',
            'count': 1
        })
        logger.info("  ✓ Deleted safety plan")

    # 15. Delete Sync History
    sync_query = db.collection('sync_history').where(filter=FieldFilter('user_id', '==', user_id))
    sync_docs = list(sync_query.stream())
    for doc in sync_docs:
        doc.reference.delete()
    if sync_docs:
        deletion_summary['deletedCollections'].append({
            'collection': 'sync_history',
            'count': len(sync_docs)
        })
        logger.info(f"  ✓ Deleted {len(sync_docs)} sync history entries")

    # 16. Delete Peer Chat Data (presence + messages)
    presence_query = db.collection('peer_chat_presence').where(filter=FieldFilter('user_id', '==', user_id))
    presence_docs = list(presence_query.stream())
    user_sessions = [doc.id for doc in presence_docs]
    peer_msg_count = 0
    for sid in user_sessions:
        msg_query = db.collection('peer_chat_messages').where(filter=FieldFilter('session_id', '==', sid))
        for doc in msg_query.stream():
            doc.reference.delete()
            peer_msg_count += 1
    for doc in presence_docs:
        doc.reference.delete()
    if presence_docs or peer_msg_count:
        deletion_summary['deletedCollections'].append({
            'collection': 'peer_chat',
            'count': len(presence_docs) + peer_msg_count
        })
        logger.info(f"  ✓ Deleted {len(presence_docs)} sessions + {peer_msg_count} peer chat messages")

    # 18. Delete AI chat transcripts — the ACTUAL conversation store is
    # users/{uid}/conversations (see chatbot_routes). This was previously
    # NEVER deleted (the code only removed 'ai_conversations'/'chat_sessions'),
    # leaving verbatim therapy transcripts behind after account deletion — a
    # GDPR Art. 17 violation. This is the fix.
    conversations_ref = db.collection('users').document(user_id).collection('conversations')
    deleted_conversations = _delete_collection(conversations_ref, batch_size=50)
    if deleted_conversations:
        deletion_summary['deletedCollections'].append({
            'collection': 'conversations',
            'count': deleted_conversations
        })
        logger.info(f"  ✓ Deleted {deleted_conversations} AI conversation messages")

    # 19. Delete crisis data (verbatim crisis text + escalation records).
    # Previously excluded from deletion entirely. crisis_tasks and dashboard
    # alerts are keyed by user_id; crisis_alerts likewise.
    _delete_filtered('crisis_tasks', 'user_id')
    _delete_filtered('crisis_alerts', 'user_id')
    _delete_filtered('dashboard_alerts', 'user_id')

    # 22. Delete additional user-keyed collections that survived a "complete"
    # GDPR Art. 17 deletion: generated insight text (insights_routes.py),
    # OAuth provider tokens, live refresh-token sessions and WebAuthn
    # credentials/challenges. These were never covered by the original
    # deletion flow.
    _delete_filtered('insights', 'user_id')
    _delete_filtered('oauth_tokens', 'user_id')
    _delete_filtered('refresh_sessions', 'user_id')
    _delete_filtered('webauthn_credentials', 'user_id')

    # Further collections found missing from account-wide erasure: HRV/
    # breathing biofeedback sessions (Art. 9 special-category health data),
    # generated ambient-audio tracks, and the referral program's invitation/
    # history/redemption trail (referral_invitations also carries a third
    # party's invitee_email, but the row itself is keyed to this user as the
    # referrer and must go on this user's own erasure request).
    _delete_filtered('breathing_sessions', 'user_id')
    _delete_filtered('ai_generated_tracks', 'user_id')
    _delete_filtered('referral_invitations', 'referrer_id')
    _delete_filtered('referral_history', 'referrer_id')
    _delete_filtered('reward_redemptions', 'user_id')
    _delete_filtered('proactive_interventions', 'user_id')
    # Snippets of the person's conversations kept for retrieval.
    _delete_filtered('vector_store', 'metadata.user_id')

    # webauthn_challenges and user_devices are keyed by document ID == user_id
    # (not a filterable field), same pattern as subscriptions/cbt_progress
    # below. user_rewards (XP/level/badges — rewards_routes.py/
    # rewards_helper.py), gratitude_challenges (users_routes.py — already had
    # its own standalone delete endpoint but was never invoked from
    # account-wide erasure), integrations (integration_routes.py), and
    # user_challenges (challenges_routes.py) are all doc-ID==user_id too and
    # were previously missing entirely from account deletion.
    for _doc_collection in (
        'webauthn_challenges', 'user_devices', 'user_rewards',
        'gratitude_challenges', 'integrations', 'user_challenges',
    ):
        _doc_ref = db.collection(_doc_collection).document(user_id)
        if _doc_ref.get().exists:
            _doc_ref.delete()
            deletion_summary['deletedCollections'].append({'collection': _doc_collection, 'count': 1})
            logger.info(f"  ✓ Deleted {_doc_collection}")

    # 23. Delete health integration data (Art. 9 special-category data).
    # integration_routes.py uses TWO inconsistent schemas for this collection:
    # (a) health_data/{user_id}/{provider}/{auto_id} — a subcollection per
    #     provider under a document keyed by user_id, and
    # (b) top-level health_data docs carrying a plain 'user_id' field.
    # Both must be purged; Firestore does not cascade-delete subcollections
    # when their parent document is deleted, so provider subcollections are
    # enumerated and cleared explicitly.
    # A failure here stops the purge: the profile is still there, so the
    # account stays findable and the erasure can be run again.
    health_parent_ref = db.collection('health_data').document(user_id)
    for provider_collection in health_parent_ref.collections():
        deleted_provider_docs = _delete_collection(provider_collection, batch_size=50)
        if deleted_provider_docs:
            deletion_summary['deletedCollections'].append({
                'collection': f'health_data/{provider_collection.id}',
                'count': deleted_provider_docs
            })
    if health_parent_ref.get().exists:
        health_parent_ref.delete()
    _delete_filtered('health_data', 'user_id')

    # Everything else kept under the profile. Firestore does not delete a
    # document's subcollections with it, and the list above is only what was
    # known when it was written: voice history, PHQ-9/GAD-7 results, session
    # summaries, stories, forecasts and more were being left behind.
    user_ref = db.collection('users').document(user_id)
    for subcollection in user_ref.collections():
        deleted_docs = _delete_collection(subcollection, batch_size=50)
        if deleted_docs:
            deletion_summary['deletedCollections'].append({
                'collection': f'users/{subcollection.id}', 'count': deleted_docs
            })

    # The sign-in record, then the profile. In that order, and without
    # swallowing a failure: if the sign-in record cannot be deleted the
    # profile is still there to find the account by on the next attempt.
    if auth is not None:
        try:
            auth.delete_user(user_id)
            logger.info("  ✓ Deleted Firebase Auth account")
        except Exception as auth_error:
            if type(auth_error).__name__ != 'UserNotFoundError':
                raise

    user_ref.delete()
    logger.info("  ✓ Deleted user profile")

    # Log audit event
    audit_log('account_permanently_deleted', user_id, deletion_summary)

    logger.warning(f"✅ PERMANENT deletion completed for user {user_id[:8]}")

    return deletion_summary


def _delete_collection(collection_ref, batch_size: int = 50) -> int:
    """Helper to delete all documents in a collection in batches"""
    deleted = 0

    while True:
        # Get batch of documents
        docs = list(collection_ref.limit(batch_size).stream())

        if not docs:
            break

        # Delete batch
        batch = db.batch()
        for doc in docs:
            batch.delete(doc.reference)
        batch.commit()

        deleted += len(docs)

        # If batch was smaller than limit, we're done
        if len(docs) < batch_size:
            break

    return deleted


@privacy_bp.route('/retention/status/<user_id>', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_retention_status(user_id: str):
    """Get data retention status for a user."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        if data_retention_service is None:
            return APIResponse.error("Data retention service unavailable", "SERVICE_UNAVAILABLE", 503)

        status = data_retention_service.get_retention_status(user_id)

        return APIResponse.success(status, "Retention status retrieved")

    except Exception as e:
        logger.exception(f"Error getting retention status: {e}")
        return APIResponse.error("Could not retrieve retention status", "FETCH_ERROR", 500)


@privacy_bp.route('/retention/cleanup/<user_id>', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def manual_retention_cleanup(user_id: str):
    """Manually trigger data retention cleanup for a user."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        if data_retention_service is None:
            return APIResponse.error("Data retention service unavailable", "SERVICE_UNAVAILABLE", 503)

        result = data_retention_service.apply_retention_policy(user_id)
        audit_log('manual_retention_cleanup', user_id, result)

        return APIResponse.success(result, "Retention policy applied")

    except Exception as e:
        logger.exception(f"Error during manual retention cleanup: {e}")
        return APIResponse.error("Could not perform retention cleanup", "CLEANUP_ERROR", 500)


@privacy_bp.route('/retention/cleanup-all', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def system_retention_cleanup():
    """System-wide data retention cleanup (admin only)."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Admin role check - verify user is admin
        user_doc = db.collection('users').document(current_user_id).get()  # type: ignore
        if not user_doc.exists or user_doc.to_dict().get('role') != 'admin':
            return APIResponse.forbidden("Admin privileges required")

        if data_retention_service is None:
            return APIResponse.error("Data retention service unavailable", "SERVICE_UNAVAILABLE", 503)

        result = data_retention_service.apply_retention_policy()
        audit_log('system_retention_cleanup', current_user_id, result)

        return APIResponse.success(result, "System retention cleanup completed")

    except Exception as e:
        logger.exception(f"Error during system retention cleanup: {e}")
        return APIResponse.error("Could not perform system retention cleanup", "CLEANUP_ERROR", 500)


@privacy_bp.route('/consent/<user_id>', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_user_consents(user_id: str):
    """Get all consent records for a user."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        if consent_service is None:
            return APIResponse.error("Consent service unavailable", "SERVICE_UNAVAILABLE", 503)

        consents = consent_service.get_user_consents(user_id)

        return APIResponse.success(consents, "Consents retrieved")

    except Exception as e:
        logger.exception(f"Error getting user consents: {e}")
        return APIResponse.error("Could not retrieve consents", "FETCH_ERROR", 500)


@privacy_bp.route('/consent/<user_id>/<consent_type>', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def grant_consent(user_id: str, consent_type: str):
    """Grant consent for a specific type."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        data = request.get_json(silent=True) or {}
        version = data.get('version', '1.0')

        if consent_service is None:
            return APIResponse.error("Consent service unavailable", "SERVICE_UNAVAILABLE", 503)

        success = consent_service.grant_consent(user_id, consent_type, version)

        if success:
            audit_log('consent_granted', user_id, {'consent_type': consent_type, 'version': version})
            return APIResponse.success({
                'consentType': consent_type,
                'grantedAt': datetime.now(UTC).isoformat()
            }, f"Consent granted for {consent_type}")
        else:
            return APIResponse.error("Could not grant consent", "GRANT_FAILED", 400)

    except Exception as e:
        logger.exception(f"Error granting consent: {e}")
        return APIResponse.error("Could not grant consent", "GRANT_ERROR", 500)


@privacy_bp.route('/consent/<user_id>/<consent_type>', methods=['DELETE'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def withdraw_consent(user_id: str, consent_type: str):
    """Withdraw consent for a specific type."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        if consent_service is None:
            return APIResponse.error("Consent service unavailable", "SERVICE_UNAVAILABLE", 503)

        success = consent_service.withdraw_consent(user_id, consent_type)

        if success:
            audit_log('consent_withdrawn', user_id, {'consent_type': consent_type})
            return APIResponse.success({
                'consentType': consent_type,
                'withdrawnAt': datetime.now(UTC).isoformat()
            }, f"Consent withdrawn for {consent_type}")
        else:
            return APIResponse.error("Could not withdraw consent", "WITHDRAW_FAILED", 400)

    except Exception as e:
        logger.exception(f"Error withdrawing consent: {e}")
        return APIResponse.error("Could not withdraw consent", "WITHDRAW_ERROR", 500)


@privacy_bp.route('/consent/validate/<user_id>/<feature>', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def validate_feature_access(user_id: str, feature: str):
    """Validate if user has required consents for a feature."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Verify user owns this data
        if current_user_id != user_id:
            return APIResponse.forbidden("Not authorized")

        if consent_service is None:
            return APIResponse.error("Consent service unavailable", "SERVICE_UNAVAILABLE", 503)

        validation = consent_service.validate_feature_access(user_id, feature)

        return APIResponse.success(validation, "Feature access validated")

    except Exception as e:
        logger.exception(f"Error validating feature access: {e}")
        return APIResponse.error("Could not validate feature access", "VALIDATION_ERROR", 500)


@privacy_bp.route('/breach/report', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def report_potential_breach():
    """Report a potential data breach for HIPAA compliance."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        data = request.get_json(silent=True) or {}

        incident_details = {
            'reported_by': current_user_id,
            'incident_type': data.get('incident_type', 'unknown'),
            'description': data.get('description', ''),
            'affected_users': data.get('affected_users', 0),
            'data_types': data.get('data_types', []),
            'breach_type': data.get('breach_type', 'unknown'),
            'detected_at': data.get('detected_at', datetime.now(UTC).isoformat()),
            'reported_at': datetime.now(UTC).isoformat()
        }

        if breach_notification_service is None:
            return APIResponse.error("Breach notification service unavailable", "SERVICE_UNAVAILABLE", 503)

        assessment = breach_notification_service.detect_potential_breach(incident_details)
        audit_log('potential_breach_reported', current_user_id, incident_details)

        return APIResponse.success({
            'assessment': assessment,
            'reported': True,
            'breachId': assessment.get('breach_id', 'N/A')
        }, "Potential incident reported")

    except Exception as e:
        logger.exception(f"Error reporting breach: {e}")
        return APIResponse.error("Could not report incident", "REPORT_ERROR", 500)


@privacy_bp.route('/breach/history', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_breach_history():
    """Get breach notification history (admin only)."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        # Admin role check - verify user is admin
        user_doc = db.collection('users').document(current_user_id).get()  # type: ignore
        if not user_doc.exists or user_doc.to_dict().get('role') != 'admin':
            return APIResponse.forbidden("Admin privileges required")

        try:
            limit = min(int(request.args.get('limit', 50)), 100)  # Cap at 100
        except (TypeError, ValueError):
            return APIResponse.bad_request("limit must be an integer")

        if breach_notification_service is None:
            return APIResponse.error("Breach notification service unavailable", "SERVICE_UNAVAILABLE", 503)

        history = breach_notification_service.get_breach_history(limit)

        return APIResponse.success({
            'breachHistory': history,
            'totalCount': len(history)
        }, "Incident history retrieved")

    except ValueError:
        return APIResponse.error("Invalid value for limit", "INVALID_LIMIT", 400)
    except Exception as e:
        logger.exception(f"Error getting breach history: {e}")
        return APIResponse.error("Could not retrieve incident history", "FETCH_ERROR", 500)


@privacy_bp.route('/hipaa/encryption-status', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_encryption_status():
    """Check HIPAA encryption compliance status."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")

        if breach_notification_service is None:
            return APIResponse.error("Breach notification service unavailable", "SERVICE_UNAVAILABLE", 503)

        status = breach_notification_service.validate_encryption_compliance()

        return APIResponse.success(status, "Encryption status retrieved")

    except Exception as e:
        logger.exception(f"Error checking encryption status: {e}")
        return APIResponse.error("Could not check encryption status", "CHECK_ERROR", 500)


@privacy_bp.route('/gdpr/data-residency', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_data_residency_status():
    """Check GDPR data residency compliance status."""
    try:
        current_user_id = g.get('user_id')
        if not current_user_id:
            return APIResponse.unauthorized("Authentication required")
        # Check Firebase configuration for EU residency
        project_id = os.getenv("FIREBASE_PROJECT_ID_EU", os.getenv("FIREBASE_PROJECT_ID", "unknown"))
        database_url = os.getenv("FIREBASE_DATABASE_URL", "")
        storage_bucket = os.getenv("FIREBASE_STORAGE_BUCKET", "")

        eu_compliant = {
            'projectInEu': 'europe-west' in project_id or project_id.endswith('-eu'),
            'databaseInEu': 'europe-west' in database_url,
            'storageInEu': 'europe-west' in storage_bucket,
            'overallCompliant': False
        }

        eu_compliant['overallCompliant'] = all([
            eu_compliant['projectInEu'],
            eu_compliant['databaseInEu'],
            eu_compliant['storageInEu']
        ])

        status = {
            'gdprDataResidency': {
                'compliant': eu_compliant['overallCompliant'],
                'projectId': project_id,
                'databaseUrl': database_url,
                'storageBucket': storage_bucket,
                'details': eu_compliant
            },
            'recommendations': []
        }

        if not eu_compliant['overallCompliant']:
            status['recommendations'] = [
                "Set FIREBASE_PROJECT_ID_EU environment variable to EU project",
                "Ensure FIREBASE_DATABASE_URL contains 'europe-west' region",
                "Ensure FIREBASE_STORAGE_BUCKET contains 'europe-west' region"
            ]

        return APIResponse.success(status, "Data residency status retrieved")

    except Exception as e:
        logger.exception(f"Error checking data residency status: {e}")
        return APIResponse.error("Could not check data residency status", "CHECK_ERROR", 500)
