"""
Advanced Mood Routes - Professional API Endpoints
Integrates Swedish mood text analysis, LSTM forecasting, and clinical assessments
"""

import logging
from datetime import UTC, datetime, timedelta

from flask import Blueprint, g, request
from pydantic import BaseModel, field_validator

from src.firebase_config import db
from src.services.audit_service import audit_log
from src.services.auth_service import AuthService
from src.services.rate_limiting import rate_limit_by_endpoint
from src.utils.context_cache import invalidate_user_context
from src.utils.response_utils import APIResponse

# Import new professional services
try:
    from src.ml.temporal_lstm import TENSORFLOW_AVAILABLE, TREND_METHOD, get_lstm_forecaster
    LSTM_AVAILABLE = True
except ImportError:
    LSTM_AVAILABLE = False

# Mood entries a forecast is made from, at the least.
MIN_FORECAST_ENTRIES = 14
# The newest entries a forecast reads.
FORECAST_HISTORY_ENTRIES = 60

try:
    from src.services.clinical_assessment import (
        ClinicalRiskStratification,
        GAD7Assessment,
        GAD7Result,
        PHQ9Assessment,
        PHQ9Result,
        RiskLevel,
        assess_clinical_risk,
        calculate_gad7,
        calculate_phq9,
    )
    CLINICAL_AVAILABLE = True
except ImportError:
    CLINICAL_AVAILABLE = False

try:
    from src.services.micro_journaling import get_micro_journaling_service, get_streak_gamification
    JOURNALING_AVAILABLE = True
except ImportError:
    JOURNALING_AVAILABLE = False

try:
    from src.services.mood_nlp_service import get_mood_nlp
    NLP_AVAILABLE = True
except ImportError:
    NLP_AVAILABLE = False

logger = logging.getLogger(__name__)

# --- Pydantic request models for clinical assessments ---

PHQ9_VALID_KEYS = {
    'little_interest', 'feeling_down', 'sleep_problems', 'feeling_tired',
    'appetite', 'feeling_bad', 'concentration', 'moving_slowly', 'self_harm'
}

GAD7_VALID_KEYS = {
    'feeling_nervous', 'cant_control_worry', 'worrying_too_much',
    'trouble_relaxing', 'restless', 'easily_annoyed', 'afraid'
}


class PHQ9Request(BaseModel):
    responses: dict[str, int]

    @field_validator('responses')
    @classmethod
    def validate_phq9_responses(cls, v: dict[str, int]) -> dict[str, int]:
        if not v:
            raise ValueError('responses must not be empty')
        unknown = set(v.keys()) - PHQ9_VALID_KEYS
        if unknown:
            raise ValueError(f'Unknown question keys: {", ".join(sorted(unknown))}')
        missing = PHQ9_VALID_KEYS - set(v.keys())
        if missing:
            raise ValueError(f'Missing question keys: {", ".join(sorted(missing))}')
        for key, score in v.items():
            if not isinstance(score, int) or score < 0 or score > 3:
                raise ValueError(f'Score for {key} must be an integer 0-3, got {score!r}')
        return v


class GAD7Request(BaseModel):
    responses: dict[str, int]

    @field_validator('responses')
    @classmethod
    def validate_gad7_responses(cls, v: dict[str, int]) -> dict[str, int]:
        if not v:
            raise ValueError('responses must not be empty')
        unknown = set(v.keys()) - GAD7_VALID_KEYS
        if unknown:
            raise ValueError(f'Unknown question keys: {", ".join(sorted(unknown))}')
        missing = GAD7_VALID_KEYS - set(v.keys())
        if missing:
            raise ValueError(f'Missing question keys: {", ".join(sorted(missing))}')
        for key, score in v.items():
            if not isinstance(score, int) or score < 0 or score > 3:
                raise ValueError(f'Score for {key} must be an integer 0-3, got {score!r}')
        return v


advanced_mood_bp = Blueprint('advanced_mood', __name__)


# =============================================================================
# Swedish Mood Text Analysis
# =============================================================================

@advanced_mood_bp.route('/analyze', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def analyze_mood_text():
    """
    Analyze Swedish mood text, including clinical risk markers.

    Request:
        text: str - Mood description in Swedish
        include_clinical: bool - Include clinical markers

    Response:
        valence: float (-1 to 1)
        arousal: float (0 to 1)
        dominance: float (0 to 1)
        primary_emotion: str
        intensity: int (1-10)
        clinical_indicators: dict
        confidence: float
    """
    if not NLP_AVAILABLE:
        return APIResponse.error("NLP service unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        data = request.get_json(silent=True) or {}
        text = data.get('text', '').strip()

        if not text:
            return APIResponse.bad_request("Text is required")

        user_id = g.get('user_id')

        # Analyze the text
        nlp = get_mood_nlp()
        analysis = nlp.analyze_mood_text(text)

        # Log analysis (without storing text for privacy)
        audit_log('mood_nlp_analysis', user_id, {
            'valence': analysis.valence,
            'primary_emotion': analysis.primary_emotion,
            'clinical_risk_sum': sum(analysis.clinical_indicators.values())
        })

        # Check for high clinical risk
        high_risk = any(v > 0.5 for v in analysis.clinical_indicators.values())

        return APIResponse.success({
            'valence': analysis.valence,
            'arousal': analysis.arousal,
            'dominance': analysis.dominance,
            'primary_emotion': analysis.primary_emotion,
            'secondary_emotions': analysis.secondary_emotions,
            'intensity': analysis.intensity,
            'clinical_indicators': analysis.clinical_indicators,
            'confidence': analysis.confidence,
            'mood_score': nlp.extract_mood_score(text),  # 1-10 scale
            'high_clinical_risk': high_risk
        })

    except Exception as e:
        logger.error(f"Mood analysis failed: {e}")
        return APIResponse.error("Analysis failed", "ANALYSIS_ERROR", 500)


# =============================================================================
# Temporal LSTM Forecasting
# =============================================================================

@advanced_mood_bp.route('/forecast', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_advanced_forecast():
    """
    Get advanced mood forecast using Temporal Attention LSTM.

    Query params:
        days: int (1-14, default 7)
        include_patterns: bool (discover temporal patterns)

    Response:
        forecasts: list of daily predictions with confidence intervals
        temporal_patterns: discovered patterns (if requested)
        model_confidence: overall forecast confidence
    """
    if not LSTM_AVAILABLE:
        # Fallback to basic forecasting
        return _fallback_forecast_endpoint()

    try:
        user_id = g.get('user_id')
        try:
            days = min(int(request.args.get('days', 7)), 14)
        except (TypeError, ValueError):
            return APIResponse.bad_request("days must be an integer")
        include_patterns = request.args.get('include_patterns', 'false').lower() == 'true'

        # Get user's mood history
        # The newest 60, oldest first. Ascending with a limit read the first 60
        # logs the person ever made, however long ago that was.
        mood_docs = db.collection('users').document(user_id)\
            .collection('moods')\
            .order_by('timestamp', direction='DESCENDING')\
            .limit(FORECAST_HISTORY_ENTRIES)\
            .get()

        mood_entries = [doc.to_dict() for doc in mood_docs][::-1]

        if len(mood_entries) < MIN_FORECAST_ENTRIES:
            # An answer, not an error. This was a 400 with an English sentence
            # ("Need at least 14 mood entries for LSTM forecast, got 4") that
            # the page showed as it came; and not having logged enough yet is
            # where every new user starts, not a bad request.
            return APIResponse.success({
                'forecasts': [],
                'insufficient_data': True,
                'entries_required': MIN_FORECAST_ENTRIES,
                'entries_logged': len(mood_entries),
            })

        # Get contextual data
        contextual_data = _get_contextual_data(user_id)

        # Generate forecast
        forecaster = get_lstm_forecaster()

        # Train if needed (or load pre-trained)
        if TENSORFLOW_AVAILABLE and len(mood_entries) >= 21:
            training_result = forecaster.train(mood_entries)
            if not training_result.get('success'):
                logger.warning(f"LSTM training failed: {training_result.get('error')}")

        forecasts = forecaster.predict(mood_entries, contextual_data, days)

        response = {
            'forecasts': [
                {
                    'date': f.timestamp.isoformat(),
                    'predicted_valence': f.predicted_valence,
                    'confidence_interval': {
                        'lower': f.confidence_interval[0],
                        'upper': f.confidence_interval[1]
                    },
                    'uncertainty': f.uncertainty,
                    'contributing_factors': f.contributing_factors,
                    'risk_flags': f.risk_flags
                }
                for f in forecasts
            ],
            # What made it: the page says so, and it is the score trend
            # wherever TensorFlow is not installed.
            'model_type': forecasts[0].method if forecasts else TREND_METHOD,
            'training_samples': len(mood_entries)
        }

        # Discover patterns if requested
        if include_patterns:
            patterns = forecaster.discover_patterns(mood_entries)
            response['temporal_patterns'] = [
                {
                    'type': p.pattern_type,
                    'strength': p.strength,
                    'best_hour': p.best_hour,
                    'worst_hour': p.worst_hour,
                    'best_weekday': p.best_weekday,
                }
                for p in patterns
            ]

        # Log forecast
        audit_log('lstm_forecast', user_id, {
            'days': days,
            'risk_flags': [f for forecast in forecasts for f in forecast.risk_flags]
        })

        return APIResponse.success(response)

    except Exception as e:
        logger.error(f"Forecast failed: {e}")
        return APIResponse.error("Forecast generation failed", "FORECAST_ERROR", 500)


def _fallback_forecast_endpoint():
    """Fallback to basic statistical forecasting."""
    try:
        from src.services.predictive_service import predictive_service

        user_id = g.get('user_id')
        try:
            days = min(int(request.args.get('days', 7)), 14)
        except (TypeError, ValueError):
            return APIResponse.bad_request("days must be an integer")

        mood_docs = db.collection('users').document(user_id)\
            .collection('moods')\
            .order_by('timestamp')\
            .get()

        mood_data = [doc.to_dict() for doc in mood_docs]
        result = predictive_service.predict_mood_trend(mood_data, days)

        return APIResponse.success({
            'forecasts': result.get('predictions', []),
            'model_type': 'statistical_fallback',
            'note': 'LSTM unavailable - using statistical model'
        })

    except Exception:
        return APIResponse.error("Forecast unavailable", "FORECAST_ERROR", 503)


# =============================================================================
# Clinical Assessments (PHQ-9, GAD-7)
# =============================================================================

@advanced_mood_bp.route('/assess/phq9', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def assess_phq9():
    """
    Calculate PHQ-9 depression score.

    Request:
        responses: dict with keys matching PHQ9 questions, values 0-3

    Response:
        total_score, severity, risk_level, recommendations
    """
    if not CLINICAL_AVAILABLE:
        return APIResponse.error("Clinical assessment unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        data = request.get_json(silent=True) or {}

        try:
            validated = PHQ9Request.model_validate(data)
        except Exception:
            # Pydantic's text quotes the input and links its own docs.
            return APIResponse.bad_request(
                "Invalid PHQ-9 input: answer all nine questions with a whole number from 0 to 3"
            )

        responses = validated.responses
        result = calculate_phq9(responses)

        # Store assessment (important for tracking over time)
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        assessment_data = {
            'timestamp': datetime.now(UTC).isoformat(),
            'type': 'phq9',
            'total_score': result.total_score,
            'severity': result.severity,
            'risk_level': result.risk_level.value,
            'suicidal_ideation': result.suicidal_ideation_flag,
            'self_harm_score': result.self_harm_score,
            'item_scores': result.item_scores,
            'interpretation': result.interpretation,
            'follow_up_timeframe': result.follow_up_timeframe,
            'recommendations': result.recommendations
        }

        try:
            db.collection('users').document(user_id)\
                .collection('clinical_assessments')\
                .add(assessment_data)
            invalidate_user_context(user_id)
        except Exception as db_error:
            logger.error(f"Failed to store PHQ-9 assessment for user {user_id}: {db_error}")
            audit_log('phq9_storage_failed', user_id, {'error': str(db_error)})
            # Return result anyway but flag storage issue

        # High risk alert
        if result.risk_level.value in ['severe', 'crisis']:
            audit_log('high_phq9_score', user_id, {
                'score': result.total_score,
                'suicidal': result.suicidal_ideation_flag
            })

        return APIResponse.success({
            'total_score': result.total_score,
            'severity': result.severity,
            'risk_level': result.risk_level.value,
            'suicidal_ideation': result.suicidal_ideation_flag,
            'self_harm_score': result.self_harm_score,
            'item_scores': result.item_scores,
            'interpretation': result.interpretation,
            'recommendations': result.recommendations,
            'follow_up_timeframe': result.follow_up_timeframe
        })

    except Exception as e:
        logger.error(f"PHQ-9 assessment failed: {e}", exc_info=True)
        return APIResponse.error("Assessment failed", "ASSESSMENT_ERROR", 500)


@advanced_mood_bp.route('/assess/gad7', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def assess_gad7():
    """
    Calculate GAD-7 anxiety score.

    Request:
        responses: dict with keys matching GAD7 questions, values 0-3

    Response:
        total_score, severity, risk_level, recommendations
    """
    if not CLINICAL_AVAILABLE:
        return APIResponse.error("Clinical assessment unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        data = request.get_json(silent=True) or {}

        try:
            validated = GAD7Request.model_validate(data)
        except Exception:
            return APIResponse.bad_request(
                "Invalid GAD-7 input: answer all seven questions with a whole number from 0 to 3"
            )

        responses = validated.responses
        result = calculate_gad7(responses)

        # Store assessment
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')
        assessment_data = {
            'timestamp': datetime.now(UTC).isoformat(),
            'type': 'gad7',
            'total_score': result.total_score,
            'severity': result.severity,
            'risk_level': result.risk_level.value,
            'item_scores': result.item_scores,
            'interpretation': result.interpretation,
            'follow_up_timeframe': result.follow_up_timeframe,
            'recommendations': result.recommendations
        }

        try:
            db.collection('users').document(user_id)\
                .collection('clinical_assessments')\
                .add(assessment_data)
            invalidate_user_context(user_id)
        except Exception as db_error:
            logger.error(f"Failed to store GAD-7 assessment for user {user_id}: {db_error}")
            audit_log('gad7_storage_failed', user_id, {'error': str(db_error)})
            # Return result anyway but flag storage issue

        return APIResponse.success({
            'total_score': result.total_score,
            'severity': result.severity,
            'risk_level': result.risk_level.value,
            'item_scores': result.item_scores,
            'interpretation': result.interpretation,
            'recommendations': result.recommendations,
            'follow_up_timeframe': result.follow_up_timeframe
        })

    except Exception as e:
        logger.error(f"GAD-7 assessment failed: {e}", exc_info=True)
        return APIResponse.error("Assessment failed", "ASSESSMENT_ERROR", 500)


@advanced_mood_bp.route('/assess/history', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_assessment_history():
    """[F9] Return the N most recent clinical assessments (PHQ-9 and GAD-7) for the
    authenticated user, ordered most-recent first."""
    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')

        assessment_type = request.args.get('type')  # optional filter: 'phq9' | 'gad7'
        try:
            limit = min(int(request.args.get('limit', 20)), 50)
        except (ValueError, TypeError):
            limit = 20
        if limit < 1:
            limit = 20

        # Build query: apply .where() BEFORE .limit() — Firestore does not allow
        # chaining .where() after .limit() has already been applied.
        base = (
            db.collection('users').document(user_id)
            .collection('clinical_assessments')
            .order_by('timestamp', direction='DESCENDING')
        )
        if assessment_type in ('phq9', 'gad7'):
            base = base.where('type', '==', assessment_type)
        query = base.limit(limit)

        docs = query.stream()
        history = [{'id': doc.id, **doc.to_dict()} for doc in docs]
        return APIResponse.success({'history': history, 'total': len(history)})

    except Exception as e:
        logger.error(f"Assessment history failed: {e}")
        return APIResponse.error("Could not retrieve assessment history", "HISTORY_ERROR", 500)


# PHQ-9 and GAD-7 ask about the last two weeks. A result older than this says
# nothing about how the person is now, so it is left out of the composite
# risk and the client asks for a new one instead. Without a window, one Q9
# answer above 0 kept the card on "Akut risk" for good (UI audit S-2).
ASSESSMENT_WINDOW_DAYS = 30


def _is_current(assessment: dict, now: datetime) -> bool:
    """Whether a stored assessment falls inside the window.

    A missing or unreadable timestamp counts as current: dropping a result
    that may carry a suicidal-ideation flag on a parsing failure would be the
    unsafe direction.
    """
    raw = assessment.get('timestamp')
    if isinstance(raw, datetime):
        taken = raw if raw.tzinfo else raw.replace(tzinfo=UTC)
    else:
        try:
            taken = datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
        except (TypeError, ValueError):
            return True
        if taken.tzinfo is None:
            taken = taken.replace(tzinfo=UTC)
    return now - taken <= timedelta(days=ASSESSMENT_WINDOW_DAYS)


@advanced_mood_bp.route('/assess/comprehensive', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def comprehensive_clinical_assessment():
    """
    Get comprehensive clinical risk assessment combining PHQ-9, GAD-7, and mood history.

    Response:
        Full clinical risk assessment with interventions
    """
    if not CLINICAL_AVAILABLE:
        return APIResponse.error("Clinical assessment unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        user_id = g.get('user_id')
        if not user_id:
            return APIResponse.unauthorized('Authentication required')

        # Get recent PHQ-9 and GAD-7
        assessments = db.collection('users').document(user_id)\
            .collection('clinical_assessments')\
            .order_by('timestamp', direction='DESCENDING')\
            .limit(10)\
            .get()

        phq9_data = None
        gad7_data = None

        for doc in assessments:
            data = doc.to_dict()
            if data.get('type') == 'phq9' and not phq9_data:
                phq9_data = data
            elif data.get('type') == 'gad7' and not gad7_data:
                gad7_data = data

        now = datetime.now(UTC)
        stale_assessments = []
        for kind, data in (('phq9', phq9_data), ('gad7', gad7_data)):
            if data and not _is_current(data, now):
                stale_assessments.append({'type': kind, 'timestamp': data.get('timestamp')})
        stale_types = {entry['type'] for entry in stale_assessments}

        # Get recent mood entries
        mood_docs = db.collection('users').document(user_id)\
            .collection('moods')\
            .order_by('timestamp', direction='DESCENDING')\
            .limit(14)\
            .get()

        recent_moods = [doc.to_dict() for doc in mood_docs]

        # Reconstruct typed result objects from stored dicts so that
        # ClinicalRiskStratification receives real PHQ9Result / GAD7Result
        # instances (not raw question-response dicts which assess_clinical_risk expects).
        phq9_obj: PHQ9Result | None = None
        if phq9_data and 'phq9' not in stale_types:
            try:
                phq9_obj = PHQ9Result(
                    total_score=int(phq9_data.get('total_score', 0)),
                    severity=phq9_data.get('severity', 'minimal'),
                    risk_level=RiskLevel(phq9_data.get('risk_level', 'none')),
                    item_scores=phq9_data.get('item_scores', {}),
                    suicidal_ideation_flag=bool(phq9_data.get('suicidal_ideation', False)),
                    self_harm_score=int(phq9_data.get('self_harm_score', phq9_data.get('item_scores', {}).get('self_harm', 0)) or 0),
                    interpretation=phq9_data.get('interpretation', ''),
                    recommendations=phq9_data.get('recommendations', []),
                    follow_up_timeframe=phq9_data.get('follow_up_timeframe', 'routine'),
                )
            except Exception as re:
                logger.warning(f"Could not reconstruct PHQ9Result: {re}")

        gad7_obj: GAD7Result | None = None
        if gad7_data and 'gad7' not in stale_types:
            try:
                gad7_obj = GAD7Result(
                    total_score=int(gad7_data.get('total_score', 0)),
                    severity=gad7_data.get('severity', 'minimal'),
                    risk_level=RiskLevel(gad7_data.get('risk_level', 'none')),
                    item_scores=gad7_data.get('item_scores', {}),
                    interpretation=gad7_data.get('interpretation', ''),
                    recommendations=gad7_data.get('recommendations', []),
                    follow_up_timeframe=gad7_data.get('follow_up_timeframe', 'routine'),
                )
            except Exception as re:
                logger.warning(f"Could not reconstruct GAD7Result: {re}")

        assessment = ClinicalRiskStratification.assess_comprehensive_risk(
            user_id=user_id,
            phq9_result=phq9_obj,
            gad7_result=gad7_obj,
            recent_moods=recent_moods,
        )

        return APIResponse.success({
            'timestamp': assessment.timestamp.isoformat(),
            'composite_risk': assessment.composite_risk.value,
            'risk_factors': assessment.risk_factors,
            'protective_factors': assessment.protective_factors,
            'immediate_concerns': assessment.immediate_concerns,
            'suggested_interventions': assessment.suggested_interventions,
            'patient_interventions': assessment.patient_interventions,
            'risk_factor_details': assessment.risk_factor_details,
            'protective_factor_details': assessment.protective_factor_details,
            'follow_up_recommended': assessment.follow_up_recommended,
            'follow_up_timeframe': assessment.follow_up_timeframe,
            'stale_assessments': stale_assessments,
            'assessment_window_days': ASSESSMENT_WINDOW_DAYS,
            'latest_phq9': phq9_data,
            'latest_gad7': gad7_data
        })

    except Exception as e:
        logger.error(f"Comprehensive assessment failed: {e}")
        return APIResponse.error("Assessment failed", "ASSESSMENT_ERROR", 500)


# =============================================================================
# Micro-Journaling API
# =============================================================================

@advanced_mood_bp.route('/journal/smart-prompts', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_smart_prompts():
    """
    Get AI-powered journaling prompts based on context and history.
    """
    if not JOURNALING_AVAILABLE:
        return APIResponse.error("Service unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        user_id = g.get('user_id')
        journaling = get_micro_journaling_service(user_id)

        prompts = journaling.get_smart_prompts(n=3)

        return APIResponse.success({
            'prompts': [
                {
                    'type': p.type,
                    'content': p.content,
                    'context': p.context,
                    'confidence': p.confidence
                }
                for p in prompts
            ],
            'time_context': datetime.now().hour
        })

    except Exception as e:
        logger.error(f"Smart prompts failed: {e}")
        return APIResponse.error("Failed to get prompts", "PROMPT_ERROR", 500)


@advanced_mood_bp.route('/journal/quick-options', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_quick_log_options():
    """
    Get one-tap mood logging options with emojis and pre-filled suggestions.
    """
    if not JOURNALING_AVAILABLE:
        return APIResponse.error("Service unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        user_id = g.get('user_id')
        journaling = get_micro_journaling_service(user_id)

        options = journaling.get_quick_log_options()

        return APIResponse.success({'options': options})

    except Exception as e:
        logger.error(f"Quick options failed: {e}")
        return APIResponse.error("Failed to get options", "OPTIONS_ERROR", 500)


@advanced_mood_bp.route('/journal/suggest-tags', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def suggest_tags():
    """
    Get AI-suggested tags based on journal note content.

    Request:
        note: str
        current_tags: list (optional)
    """
    if not JOURNALING_AVAILABLE:
        return APIResponse.error("Service unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        data = request.get_json(silent=True) or {}
        note = data.get('note', '')
        current_tags = data.get('current_tags', [])

        user_id = g.get('user_id')
        journaling = get_micro_journaling_service(user_id)

        suggestions = journaling.suggest_tags(note, current_tags)

        return APIResponse.success({
            'suggested_tags': [
                {
                    'tag': s.content,
                    'category': s.context,
                    'confidence': s.confidence
                }
                for s in suggestions
            ]
        })

    except Exception as e:
        logger.error(f"Tag suggestion failed: {e}")
        return APIResponse.error("Failed to suggest tags", "TAG_ERROR", 500)


@advanced_mood_bp.route('/streak', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_streak_status():
    """
    Get current streak with psychologically-informed messaging.
    """
    if not JOURNALING_AVAILABLE:
        return APIResponse.error("Service unavailable", "SERVICE_UNAVAILABLE", 503)

    try:
        user_id = g.get('user_id')
        gamification = get_streak_gamification(user_id)

        streak = gamification.calculate_streak()

        return APIResponse.success(streak)

    except Exception as e:
        logger.error(f"Streak calculation failed: {e}")
        return APIResponse.error("Failed to get streak", "STREAK_ERROR", 500)


# =============================================================================
# Helper Functions
# =============================================================================

def _get_contextual_data(user_id: str) -> dict | None:
    """Get contextual data for mood forecasting."""
    try:
        # Get latest sleep data
        sleep_data = db.collection('users').document(user_id)\
            .collection('biometric_data')\
            .where('type', '==', 'sleep')\
            .order_by('timestamp', direction='DESCENDING')\
            .limit(1)\
            .get()

        sleep_hours = 7
        if sleep_data:
            sleep_doc = sleep_data[0].to_dict()
            sleep_hours = sleep_doc.get('hours', 7)

        # Get latest activity
        activity_data = db.collection('users').document(user_id)\
            .collection('biometric_data')\
            .where('type', '==', 'steps')\
            .order_by('timestamp', direction='DESCENDING')\
            .limit(1)\
            .get()

        steps = 5000
        if activity_data:
            activity_doc = activity_data[0].to_dict()
            steps = activity_doc.get('steps', 5000)

        return {
            'sleep_hours': sleep_hours,
            'steps': steps,
            'daylight_hours': 12  # Default
        }

    except Exception as e:
        logger.warning(f"Could not get contextual data: {e}")
        return None
