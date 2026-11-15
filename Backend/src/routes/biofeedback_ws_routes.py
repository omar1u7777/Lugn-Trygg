"""
Biofeedback WebSocket Routes - Real-time breathing guidance
Socket.IO endpoints for live HRV data and visual feedback
"""

import logging
from datetime import datetime, timedelta

from flask import Blueprint, g, request

from src.services.auth_service import AuthService
from src.services.biofeedback_breathing_service import SOCKETIO_AVAILABLE, BreathingPattern, get_biofeedback_service
from src.utils.log_ref import log_ref
from src.utils.response_utils import APIResponse

logger = logging.getLogger(__name__)

biofeedback_ws_bp = Blueprint("biofeedback_ws", __name__)

# WebSocket event handlers (registered if SocketIO available)
def register_biofeedback_websocket_handlers(socketio):
    """Register WebSocket event handlers for biofeedback."""

    if not SOCKETIO_AVAILABLE:
        logger.warning("SocketIO not available - biofeedback WebSocket disabled")
        return

    @socketio.on('connect', namespace='/biofeedback')
    def handle_connect():
        """Client connected to biofeedback namespace."""
        logger.info(f"Client connected to biofeedback: {request.sid}")

        # Verify auth via JWT in query param or header
        try:
            token = request.args.get('token') or request.headers.get('Authorization', '').replace('Bearer ', '')
            if token:
                from src.services.auth_service import AuthService
                # verify_token returns (user_id, error), not a dict — a
                # 2-tuple is always truthy, so the old `if payload:` check
                # always passed regardless of validity, then `.get()` on a
                # tuple raised AttributeError (silently swallowed below),
                # meaning request.user_id was NEVER set for any connection.
                user_id, error = AuthService.verify_token(token)
                if user_id and not error:
                    request.user_id = user_id
                    # Join user-specific room
                    from flask_socketio import join_room
                    join_room(user_id)
                    logger.info("%s joined biofeedback room", log_ref(user_id))
                    return None
        except Exception as e:
            logger.warning(f"Auth failed for biofeedback connection: {e}")
        # No valid token: refuse the connection.
        return False

    @socketio.on('disconnect', namespace='/biofeedback')
    def handle_disconnect():
        """Client disconnected."""
        logger.info(f"Client disconnected from biofeedback: {request.sid}")

    @socketio.on('start_session', namespace='/biofeedback')
    def handle_start_session(data):
        """Start new breathing session with biofeedback."""
        try:
            user_id = getattr(request, 'user_id', None)
            if not user_id:
                return {'error': 'Authentication required'}

            pattern = data.get('pattern', 'coherence')
            duration = data.get('duration', 5)

            service = get_biofeedback_service(socketio)
            session = service.start_session(user_id, pattern, duration)

            logger.info(f"Biofeedback session started: {session.session_id}")

            return {
                'session_id': session.session_id,
                'pattern': session.pattern.value,
                'target_duration': duration,
                'pattern_config': service.patterns.get(session.pattern, {})
            }

        except Exception as e:
            logger.error(f"Failed to start biofeedback session: {e}")
            return {'error': 'Failed to start session'}

    @socketio.on('heart_rate_data', namespace='/biofeedback')
    def handle_heart_rate_data(data):
        """Receive heart rate data from wearable."""
        try:
            user_id = getattr(request, 'user_id', None)
            if not user_id:
                return {'error': 'Authentication required'}

            session_id = data.get('session_id')
            rr_intervals = data.get('rr_intervals', [])  # R-R intervals in ms
            timestamps = data.get('timestamps', [])

            if not session_id or not rr_intervals:
                return {'error': 'Missing data'}

            # Convert timestamps
            from datetime import datetime
            parsed_timestamps = []
            for ts in timestamps:
                if isinstance(ts, str):
                    parsed_timestamps.append(datetime.fromisoformat(ts))
                else:
                    parsed_timestamps.append(datetime.now())

            # Process in service
            service = get_biofeedback_service(socketio)
            if service.owned_by_another_user(session_id, user_id):
                return {'error': 'Session not found'}
            service.process_heart_rate_data(
                session_id, rr_intervals, parsed_timestamps
            )

            # Return immediate acknowledgment
            return {'status': 'processed'}

        except Exception as e:
            logger.error(f"Failed to process heart rate data: {e}")
            return {'error': 'Processing failed'}

    @socketio.on('end_session', namespace='/biofeedback')
    def handle_end_session(data):
        """End breathing session and get summary."""
        try:
            user_id = getattr(request, 'user_id', None)
            if not user_id:
                return {'error': 'Authentication required'}

            session_id = data.get('session_id')
            if not session_id:
                return {'error': 'Missing session_id'}

            service = get_biofeedback_service(socketio)
            if service.owned_by_another_user(session_id, user_id):
                return {'error': 'Session not found'}
            summary = service.end_session(session_id)

            return summary

        except Exception as e:
            logger.error(f"Failed to end session: {e}")
            return {'error': 'Failed to end session'}

    @socketio.on('join_room', namespace='/biofeedback')
    def handle_join_room(data):
        """Join user-specific room for targeted updates."""
        try:
            # Only your own room: a room carries that user's private updates.
            user_id = getattr(request, 'user_id', None)
            if not user_id or (data or {}).get('user_id') not in (None, user_id):
                return {'status': 'error', 'error': 'Not authorised for that room'}
            from flask_socketio import join_room
            join_room(user_id)
            return {'status': 'joined', 'room': user_id}
        except Exception as e:
            logger.error(f"Failed to join room: {e}")
            return {'error': 'Join failed'}

    logger.info("✅ Biofeedback WebSocket handlers registered")


# REST API endpoints for biofeedback (fallback when WebSocket unavailable)
@biofeedback_ws_bp.route('/patterns', methods=['GET'])
@AuthService.jwt_required
def get_breathing_patterns():
    """Get available breathing patterns with physiological targets."""
    try:
        service = get_biofeedback_service()

        patterns = []
        for pattern, config in service.patterns.items():
            total_cycle = config['inhale'] + config['hold'] + \
                         config['exhale'] + config['hold_empty']
            breath_rate = 60.0 / total_cycle if total_cycle > 0 else 0

            patterns.append({
                'id': pattern.value,
                'name': pattern.name,
                'description': config.get('description', ''),
                'durations': {
                    'inhale': config['inhale'],
                    'hold': config['hold'],
                    'exhale': config['exhale'],
                    'hold_empty': config['hold_empty']
                },
                'breaths_per_minute': round(breath_rate, 1),
                'target_hrv_resonance': pattern == BreathingPattern.COHERENCE_6BPM,
                'recommended_for': _get_recommendation(pattern)
            })

        return APIResponse.success(
            data={
                'patterns': patterns,
                'note': 'Coherence 6bpm optimized for HRV resonance (0.1Hz)'
            },
            message='Breathing patterns retrieved'
        )

    except Exception:
        logger.exception("Failed to get breathing patterns")
        return APIResponse.error('Failed to retrieve patterns', 'INTERNAL_ERROR', 500)


@biofeedback_ws_bp.route('/start', methods=['POST'])
@AuthService.jwt_required
def start_session_rest():
    """REST endpoint to start session (WebSocket alternative)."""
    try:
        user_id = g.get('user_id')
        data = request.get_json(silent=True) or {}

        pattern = data.get('pattern', 'coherence')
        duration = data.get('duration', 5)

        service = get_biofeedback_service()
        session = service.start_session(user_id, pattern, duration)

        return APIResponse.success(
            data={
                'session_id': session.session_id,
                'pattern': session.pattern.value,
                'ws_namespace': '/biofeedback' if SOCKETIO_AVAILABLE else None
            },
            message='Biofeedback session started'
        )

    except ValueError as e:
        logger.warning("Invalid session parameters: %s", e)
        return APIResponse.bad_request('Invalid session parameters')
    except Exception:
        logger.exception("Failed to start biofeedback session")
        return APIResponse.error('Failed to start session', 'INTERNAL_ERROR', 500)


@biofeedback_ws_bp.route('/data/<session_id>', methods=['POST'])
@AuthService.jwt_required
def submit_heart_rate_data(session_id: str):
    """REST endpoint to submit HRV data (WebSocket alternative)."""
    try:
        data = request.get_json(silent=True) or {}
        rr_intervals = data.get('rr_intervals', [])

        if not rr_intervals:
            return APIResponse.bad_request('No RR intervals provided')

        # Create timestamps
        timestamps = [datetime.now() - timedelta(seconds=i)
                     for i in range(len(rr_intervals))]

        service = get_biofeedback_service()
        if service.owned_by_another_user(session_id, g.get('user_id')):
            return APIResponse.not_found('Session not found')
        feedback = service.process_heart_rate_data(
            session_id, rr_intervals, timestamps
        )

        return APIResponse.success(
            data={
                'feedback': {
                    'phase': feedback.phase,
                    'phase_progress': feedback.phase_progress,
                    'coherence': feedback.coherence_indicator,
                    'resonance': feedback.resonance_indicator,
                    'guidance': feedback.guidance,
                    'visualization': feedback.visualization_data
                }
            },
            message='Heart rate data processed'
        )

    except ValueError as e:
        logger.warning("Invalid HRV data for session %s: %s", session_id, e)
        return APIResponse.bad_request('Invalid heart rate data')
    except Exception:
        logger.exception("Failed to process heart rate data for session %s", session_id)
        return APIResponse.error('Failed to process heart rate data', 'INTERNAL_ERROR', 500)


@biofeedback_ws_bp.route('/end/<session_id>', methods=['POST'])
@AuthService.jwt_required
def end_session_rest(session_id: str):
    """REST endpoint to end session (WebSocket alternative)."""
    try:
        service = get_biofeedback_service()
        if service.owned_by_another_user(session_id, g.get('user_id')):
            return APIResponse.not_found('Session not found')
        summary = service.end_session(session_id)

        return APIResponse.success(
            data={'summary': summary},
            message='Biofeedback session ended'
        )

    except ValueError as e:
        logger.warning("Invalid session end request for %s: %s", session_id, e)
        return APIResponse.bad_request('Invalid session end request')
    except Exception:
        logger.exception("Failed to end biofeedback session %s", session_id)
        return APIResponse.error('Failed to end session', 'INTERNAL_ERROR', 500)


@biofeedback_ws_bp.route('/history', methods=['GET'])
@AuthService.jwt_required
def get_session_history():
    """Get user's breathing session history with HRV trends."""
    try:
        user_id = g.get('user_id')

        from google.cloud.firestore import FieldFilter

        from src.firebase_config import db

        # [D3] Cursor-based pagination: configurable limit + start_after
        try:
            page_size = min(int(request.args.get('limit', 30)), 100)
        except (TypeError, ValueError):
            page_size = 30
        if page_size < 1:
            # Guard the negative case too: .limit(page_size + 1) below would
            # hand Firestore a negative bound and raise InvalidArgument,
            # surfacing as a 500 instead of degrading to the default.
            page_size = 30
        page_token = request.args.get('page_token')

        query = (
            db.collection('breathing_sessions')
            .where(filter=FieldFilter('user_id', '==', user_id))
            .order_by('start_time', direction='DESCENDING')
            .limit(page_size + 1)  # fetch one extra to detect whether another page exists
        )
        if page_token:
            cursor_doc = db.collection('breathing_sessions').document(page_token).get()
            if cursor_doc.exists:
                query = query.start_after(cursor_doc)

        docs = list(query.stream())
        has_next = len(docs) > page_size
        docs = docs[:page_size]

        history = []
        for doc in docs:
            data = doc.to_dict()
            history.append({
                'session_id': data.get('session_id'),
                'start_time': data.get('start_time').isoformat() if data.get('start_time') else None,
                'pattern': data.get('pattern'),
                'summary': data.get('summary'),
                'resonance_achieved': data.get('summary', {}).get('resonance_achieved')
            })

        return APIResponse.success(
            data={
                'sessions': history,
                'total': len(history),
                'nextPageToken': docs[-1].id if has_next and docs else None,
                'hasMore': has_next
            },
            message='Session history retrieved'
        )

    except Exception:
        logger.exception("Failed to get biofeedback session history")
        return APIResponse.error('Failed to get session history', 'INTERNAL_ERROR', 500)


def _get_recommendation(pattern: BreathingPattern) -> list[str]:
    """Get clinical recommendations for each pattern."""
    recommendations = {
        BreathingPattern.COHERENCE_6BPM: [
            'stress_reduction',
            'hrv_optimization',
            'emotional_regulation'
        ],
        BreathingPattern.RELAX_478: [
            'anxiety_relief',
            'panic_prevention',
            'general_relaxation'
        ],
        BreathingPattern.ENERGIZE_555: [
            'focus_enhancement',
            'performance_preparation',
            'energy_boost'
        ],
        BreathingPattern.SLEEP_446: [
            'sleep_onset',
            'insomnia_support',
            'bedtime_routine'
        ]
    }
    return recommendations.get(pattern, [])
