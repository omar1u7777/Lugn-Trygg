"""
Voice Routes - Real speech-to-text and voice analysis endpoints
Uses Google Cloud Speech-to-Text API for transcription
"""
import base64
import logging

from flask import Blueprint, g, request
from google.cloud import firestore

from ..services.audit_service import audit_log
from ..services.auth_service import AuthService
from ..services.consent_service import consent_service
from ..services.rate_limiting import rate_limit_by_endpoint
from ..utils.input_sanitization import sanitize_text
from ..utils.response_utils import APIResponse
from ..utils.speech_utils import initialize_google_speech, transcribe_audio_google

# Supported voice languages
SUPPORTED_VOICE_LANGUAGES = {'sv-SE', 'en-US', 'en-GB', 'de-DE', 'fr-FR', 'no-NO', 'da-DK', 'fi-FI'}

# Valid energy/pace/volume enumerations
VALID_ENERGY_LEVELS = {'low', 'medium', 'high'}
VALID_SPEAKING_PACES = {'slow', 'normal', 'fast'}
VALID_VOLUME_VARIATIONS = {'low', 'moderate', 'high'}

voice_bp = Blueprint('voice', __name__)
logger = logging.getLogger(__name__)

# [F1] Run credential check at module load so the startup log shows Google Speech status.
_GOOGLE_SPEECH_READY = initialize_google_speech()

# Import professional voice emotion analyzer (after logger is defined)
try:
    from ..services.voice_emotion_service import analyze_voice_emotion_professional, get_voice_emotion_analyzer
    PROFESSIONAL_VOICE_ANALYSIS = True
except ImportError:
    PROFESSIONAL_VOICE_ANALYSIS = False
    logger.warning("Professional voice emotion service not available")


# ============================================================================
# OPTIONS Handlers (CORS Preflight)
# ============================================================================







# ============================================================================
# Voice Transcription
# ============================================================================
# ============================================================================
# Voice Transcription
# ============================================================================

@voice_bp.route('/transcribe', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
@consent_service.require_consent(['ai_processing', 'voice_processing'])
def transcribe_audio():
    """
    Transcribe audio to text using Google Cloud Speech-to-Text

    Request body:
        audio_data: Base64-encoded audio data (WAV, WEBM, OGG)
        language: Language code (default: 'sv-SE')

    Returns:
        transcript: The transcribed text
        confidence: Confidence score (0-1)
    """
    user_id = g.get('user_id')
    if not user_id:
        return APIResponse.unauthorized("Authentication required")
    data = request.get_json(silent=True)

    if not data:
        return APIResponse.bad_request("No data provided")

    audio_base64 = data.get('audio_data')
    language = sanitize_text(data.get('language', 'sv-SE'), max_length=10)

    if not isinstance(audio_base64, str):
        return APIResponse.bad_request("audio_data must be a base64 string")

    if not audio_base64:
        return APIResponse.bad_request("audio_data is required")

    if language not in SUPPORTED_VOICE_LANGUAGES:
        language = 'sv-SE'

    # Validate base64 size before decoding (max 10MB)
    MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB
    if len(audio_base64) > MAX_AUDIO_SIZE * 4 // 3:  # Base64 is ~33% larger
        logger.warning(f"Audio data too large: {len(audio_base64)} chars from user {user_id}")
        return APIResponse.bad_request("Audio data too large (max 10MB)")

    # Decode base64 audio
    try:
        audio_bytes = base64.b64decode(audio_base64)
        if len(audio_bytes) > MAX_AUDIO_SIZE:
            logger.warning(f"Decoded audio too large: {len(audio_bytes)} bytes from user {user_id}")
            return APIResponse.bad_request("Audio data too large (max 10MB)")
        logger.info(f"📦 Received audio: {len(audio_bytes)} bytes from user {user_id}")
    except Exception as decode_error:
        logger.error(f"❌ Failed to decode base64 audio: {decode_error}")
        return APIResponse.bad_request("Invalid base64 audio data")

    try:
        # Transcribe using Google Cloud Speech-to-Text
        transcript = transcribe_audio_google(audio_bytes, language)

        if transcript:
            audit_log(
                event_type="VOICE_TRANSCRIPTION_SUCCESS",
                user_id=user_id,
                details={
                    "transcript_length": len(transcript),
                    "language": language,
                    "audio_size_bytes": len(audio_bytes)
                }
            )

            logger.info(f"✅ Transcription successful for user {user_id}: {len(transcript)} chars")
            return APIResponse.success({
                "transcript": transcript,
                "confidence": 0.85,
                "language": language
            }, "Transcription successful")
        else:
            # Google Speech could not transcribe — tell frontend to fall back to Web Speech API.
            import os as _os
            if _os.getenv('FLASK_ENV', 'development').lower() == 'production':
                logger.warning(
                    "[F1] Google Speech-to-Text returned no transcript — "
                    "may indicate credentials issue or unsupported audio format. "
                    "Frontend will fall back to Web Speech API."
                )
            else:
                logger.warning(f"⚠️ Transcription failed for user {user_id}, suggesting client fallback")
            return APIResponse.success({
                "transcript": None,
                "fallback": "web_speech_api",
                "message": "Google Speech-to-Text could not transcribe. Try speaking more clearly."
            }, "Transcription failed, use client fallback")

    except Exception as e:
        logger.exception(f"❌ Voice transcription error: {e}")
        audit_log(
            event_type="VOICE_TRANSCRIPTION_ERROR",
            user_id=user_id,
            details={"error": str(e), "language": language}
        )
        return APIResponse.error("Voice transcription failed", "TRANSCRIPTION_ERROR", 500)


# ============================================================================
# Voice Emotion Analysis
# ============================================================================

@voice_bp.route('/analyze-emotion', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
@consent_service.require_consent(['ai_processing', 'voice_processing'])
def analyze_voice_emotion():
    """
    Analyze emotion from voice recording using audio features

    This uses basic audio analysis (volume, pitch patterns) combined
    with text sentiment if transcription is available.

    Request body:
        audio_data: Base64-encoded audio data
        transcript: Optional transcript for combined analysis

    Returns:
        emotions: Detected emotions with confidence scores
        energy_level: Overall energy/intensity level
        speaking_pace: Fast/normal/slow speaking pace
    """
    user_id = g.get('user_id')
    if not user_id:
        return APIResponse.unauthorized("Authentication required")
    data = request.get_json(silent=True)

    if not data:
        return APIResponse.bad_request("No data provided")

    audio_base64 = data.get('audio_data')
    transcript = sanitize_text(data.get('transcript', ''), max_length=10000) if data.get('transcript') else ''

    if not isinstance(audio_base64, str):
        return APIResponse.bad_request("audio_data must be a base64 string")

    if not audio_base64:
        return APIResponse.bad_request("audio_data is required")

    # Validate base64 size before decoding (max 10MB)
    MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB
    if len(audio_base64) > MAX_AUDIO_SIZE * 4 // 3:  # Base64 is ~33% larger
        logger.warning(f"Audio data too large: {len(audio_base64)} chars from user {user_id}")
        return APIResponse.bad_request("Audio data too large (max 10MB)")

    # Decode audio
    try:
        audio_bytes = base64.b64decode(audio_base64)
        if len(audio_bytes) > MAX_AUDIO_SIZE:
            logger.warning(f"Decoded audio too large: {len(audio_bytes)} bytes from user {user_id}")
            return APIResponse.bad_request("Audio data too large (max 10MB)")
    except Exception:
        return APIResponse.bad_request("Invalid base64 audio data")

    try:
        # Use professional voice emotion analysis if available
        if PROFESSIONAL_VOICE_ANALYSIS:
            from ..services.voice_emotion_service import analyze_voice_emotion_professional

            result = analyze_voice_emotion_professional(audio_bytes, transcript)

            # Convert dataclass to response format
            emotions_dict = {
                "happy": result.emotion_confidences.get("happy", 0),
                "sad": result.emotion_confidences.get("sad", 0),
                "angry": result.emotion_confidences.get("angry", 0),
                "anxious": result.emotion_confidences.get("anxious", 0),
                "calm": result.emotion_confidences.get("calm", 0),
                "neutral": result.emotion_confidences.get("neutral", 0)
            }

            audit_log(
                event_type="VOICE_EMOTION_ANALYZED_PROFESSIONAL",
                user_id=user_id,
                details={
                    "primary_emotion": result.primary_emotion,
                    "confidence": result.confidence,
                    "analysis_method": result.analysis_method,
                    "has_transcript": bool(transcript),
                    "audio_size_bytes": len(audio_bytes),
                    "valence": result.valence,
                    "arousal": result.arousal
                }
            )

            logger.info(f"✅ Professional voice emotion analysis for user {user_id}: "
                       f"primary={result.primary_emotion}, confidence={result.confidence:.2f}, "
                       f"method={result.analysis_method}")

            # Determine energy level from prosodic features
            if result.prosody.intensity_mean > 0.6:
                energy_level = "high"
            elif result.prosody.intensity_mean > 0.4:
                energy_level = "medium"
            else:
                energy_level = "low"

            # Determine speaking pace
            if result.prosody.syllables_per_second > 5.5:
                pace = "fast"
            elif result.prosody.syllables_per_second > 4.0:
                pace = "normal"
            else:
                pace = "slow"

            # Crisis detection from transcript (independent of audio emotion)
            crisis_level = 0
            crisis_message = None
            if transcript:
                try:
                    from ..services.crisis_intervention import crisis_intervention_service
                    assessment = crisis_intervention_service.assess_text_crisis_risk(transcript)
                    if assessment.overall_risk_level in ('critical', 'high'):
                        crisis_level = 2 if assessment.overall_risk_level == 'critical' else 1
                        crisis_message = "Om du mår mycket dåligt: ring 112 eller Mind 90101 (dygnet runt)."
                        logger.warning(
                            "🚨 Crisis detected in voice transcript for user %s: risk=%s score=%.2f",
                            user_id, assessment.overall_risk_level, assessment.risk_score
                        )
                        # DURABILITY: the crisisLevel/crisisMessage fields above are
                        # only a same-response hint — if the client is offline,
                        # killed, or ignores the field, the backend previously
                        # recorded and escalated nothing. Route through the same
                        # durable /crisis_tasks queue as chat/mood-log/WebSocket.
                        from datetime import UTC, datetime

                        from ..services.crisis_escalation import CrisisAlert
                        from ..services.crisis_task_queue import (
                            CrisisQueueUnavailableError,
                            enqueue_crisis_escalation,
                        )
                        voice_crisis_alert = CrisisAlert(
                            user_id=user_id,
                            risk_level=assessment.overall_risk_level,
                            risk_score=assessment.risk_score,
                            detected_indicators=[
                                ind.swedish_description for ind in assessment.active_indicators
                            ],
                            text_snippet=transcript[:200],
                            timestamp=datetime.now(UTC),
                            requires_immediate_action=assessment.overall_risk_level == 'critical',
                        )
                        try:
                            enqueue_crisis_escalation(voice_crisis_alert)
                        except CrisisQueueUnavailableError:
                            logger.critical(
                                "🚨 Voice-transcript crisis escalation could not be "
                                "queued for user=%s. REQUIRES MANUAL REVIEW.", user_id,
                            )
                except Exception as crisis_err:
                    logger.warning(f"Crisis detection error: {crisis_err}")

            return APIResponse.success({
                "emotions": emotions_dict,
                "primaryEmotion": result.primary_emotion,
                "energyLevel": energy_level,
                "speakingPace": pace,
                "volumeVariation": "high" if result.prosody.intensity_range > 0.3 else "moderate",
                "acousticFeatures": {
                    "pitchMean": result.prosody.pitch_mean,
                    "pitchRange": result.prosody.pitch_range,
                    "intensityMean": result.prosody.intensity_mean,
                    "speakingRate": result.prosody.syllables_per_second,
                    "voiceQuality": result.prosody.hnr
                },
                "valence": result.valence,
                "arousal": result.arousal,
                "dominance": result.dominance,
                "analysisMethod": result.analysis_method,
                "confidence": result.confidence,
                "crisisLevel": crisis_level,
                "crisisMessage": crisis_message
            }, "Voice emotion analysis successful (professional)")

        else:
            # Fallback to legacy analysis
            audio_analysis = analyze_audio_features(audio_bytes)

            text_sentiment = None
            if transcript:
                text_sentiment = analyze_text_sentiment(transcript)

            emotions = combine_emotion_analysis(audio_analysis, text_sentiment)

            audit_log(
                event_type="VOICE_EMOTION_ANALYZED_LEGACY",
                user_id=user_id,
                details={
                    "primary_emotion": emotions['primary'],
                    "has_transcript": bool(transcript),
                    "audio_size_bytes": len(audio_bytes)
                }
            )

            logger.info(f"⚠️ Legacy voice emotion analysis for user {user_id}: primary={emotions['primary']}")

            return APIResponse.success({
                "emotions": emotions['all'],
                "primaryEmotion": emotions['primary'],
                "energyLevel": audio_analysis['energy_level'],
                "speakingPace": audio_analysis['pace'],
                "volumeVariation": audio_analysis['volume_variation'],
                "analysisMethod": "legacy_basic",
                "confidence": 0.5
            }, "Voice emotion analysis successful (legacy)")

    except Exception as e:
        logger.exception(f"❌ Voice emotion analysis error: {e}")
        return APIResponse.error("Voice emotion analysis failed", "ANALYSIS_ERROR", 500)


# ============================================================================
# Helper Functions
# ============================================================================

def analyze_audio_features(audio_bytes: bytes) -> dict:
    """
    Analyze basic audio features from raw audio bytes

    In production, this would use librosa for proper audio analysis.
    This is a simplified version that works without extra dependencies.
    Improved with RMS calculation and better normalization.
    """
    try:
        # Calculate basic statistics from audio bytes
        # Convert bytes to amplitude values (16-bit PCM)
        amplitudes = [int.from_bytes(audio_bytes[i:i+2], 'little', signed=True)
                     for i in range(0, min(len(audio_bytes), 100000), 2)]

        if not amplitudes:
            return {
                'energy_level': 'medium',
                'pace': 'normal',
                'volume_variation': 'moderate'
            }

        # Calculate RMS (Root Mean Square) for more accurate energy estimation
        rms = (sum(a * a for a in amplitudes) / len(amplitudes)) ** 0.5

        # Calculate basic statistics
        avg_amplitude = sum(abs(a) for a in amplitudes) / len(amplitudes)
        max_amplitude = max(abs(a) for a in amplitudes)

        # Estimate energy level using RMS (more accurate than average)
        # Normalized thresholds based on typical 16-bit audio
        if rms > 5000:
            energy = 'high'
        elif rms > 1500:
            energy = 'medium'
        else:
            energy = 'low'

        # Estimate volume variation using coefficient of variation
        if avg_amplitude > 0:
            cv = (rms / avg_amplitude) if avg_amplitude > 0 else 0
            if cv > 0.8:
                variation = 'high'
            elif cv > 0.4:
                variation = 'moderate'
            else:
                variation = 'low'
        else:
            variation = 'low'

        # Pace estimation (based on zero crossings)
        zero_crossings = sum(1 for i in range(1, len(amplitudes))
                            if (amplitudes[i] > 0) != (amplitudes[i-1] > 0))
        crossing_rate = zero_crossings / len(amplitudes)

        # Improved thresholds for speech pace
        if crossing_rate > 0.25:
            pace = 'fast'
        elif crossing_rate > 0.08:
            pace = 'normal'
        else:
            pace = 'slow'

        return {
            'energy_level': energy,
            'pace': pace,
            'volume_variation': variation,
            'avg_amplitude': avg_amplitude,
            'max_amplitude': max_amplitude,
            'rms': rms
        }

    except Exception as e:
        logger.warning(f"Audio analysis fallback: {e}")
        return {
            'energy_level': 'medium',
            'pace': 'normal',
            'volume_variation': 'moderate'
        }


def analyze_text_sentiment(text: str) -> dict:
    """
    Analyze sentiment from transcript text

    Uses keyword matching for Swedish emotional words.
    In production, this could use OpenAI or a Swedish NLP model.
    Enhanced with more comprehensive keywords and weighted scoring.
    """
    text_lower = text.lower()

    # Swedish emotion keywords (expanded with more variations)
    emotion_keywords = {
        'happy': [
            'glad', 'lycklig', 'nöjd', 'fantastisk', 'underbar', 'bra', 'toppen', 'superbra',
            'joy', 'glädje', 'tacksam', 'positiv', 'energisk', 'motiverad', 'entusiastisk',
            'fint', 'härligt', 'underbart', 'perfekt', 'fantastiskt', 'utmärkt'
        ],
        'sad': [
            'ledsen', 'sorgsen', 'nedstämd', 'deprimerad', 'olycklig', 'tråkig', 'melankolisk',
            'sorg', 'tungt', 'mörkt', 'ensam', 'hoppaslös', 'bedrövad', 'känslig',
            'gråter', 'gråt', 'sorglig', 'trist', 'dyster'
        ],
        'anxious': [
            'orolig', 'nervös', 'ångest', 'rädd', 'spänd', 'stressad', 'panik',
            'oro', 'skräck', 'äcklig', 'orolig', 'ångestfull', 'hyperventilerar',
            'bång', 'skrämd', 'fobisk', 'spänd'
        ],
        'angry': [
            'arg', 'irriterad', 'frustrerad', 'upprörd', 'ilsken', 'förbannad',
            'ilska', 'rasande', 'förbannelse', 'vrede', 'grym', 'argt',
            'ilsk', 'rasande', 'furiös'
        ],
        'calm': [
            'lugn', 'avslappnad', 'fridfull', 'stilla', 'ro', 'harmonisk',
            'sinnad', 'balanserad', 'frid', 'tyst', 'lugnt', 'avslappnat',
            'stillhet', 'rofylld'
        ],
        'tired': [
            'trött', 'utmattad', 'sliten', 'orkeslös', 'sömnig', 'dränerad',
            'uttröttad', 'trött', 'sover', 'sömn', 'utmattning', 'tröttare',
            'sömnbrist', 'dåsig'
        ],
        'fearful': [
            'rädd', 'skräck', 'fara', 'hot', 'farlig', 'skrämd', 'panikartad',
            'livrädd', 'förfärlig', 'skräckslagen'
        ],
        'surprised': [
            'förvånad', 'överraskad', 'chockerad', 'häpnad', 'förvåning',
            'överraskning', 'chock', 'häpnadsväckande'
        ]
    }

    # Count emotion matches with weighted scoring (full word match = 2, partial = 1)
    emotion_scores = {}
    for emotion, keywords in emotion_keywords.items():
        score = 0
        for kw in keywords:
            # Full word match (higher weight)
            if f' {kw} ' in f' {text_lower} ' or text_lower.startswith(kw + ' ') or text_lower.endswith(' ' + kw):
                score += 2
            # Partial match (lower weight)
            elif kw in text_lower:
                score += 1
        if score > 0:
            emotion_scores[emotion] = score

    if not emotion_scores:
        return {'primary': 'neutral', 'scores': {'neutral': 0.5}}

    # Normalize scores
    total = sum(emotion_scores.values())
    normalized = {e: s/total for e, s in emotion_scores.items()}
    primary = max(emotion_scores.keys(), key=lambda k: emotion_scores[k])  # type: ignore

    return {
        'primary': primary,
        'scores': normalized
    }


def combine_emotion_analysis(audio: dict, text: dict | None) -> dict:
    """
    Combine audio and text analysis for final emotion prediction
    """
    # Default emotions
    emotions = {
        'happy': 0.0,
        'sad': 0.0,
        'anxious': 0.0,
        'angry': 0.0,
        'calm': 0.0,
        'neutral': 0.5
    }

    # Adjust based on audio energy
    energy = audio.get('energy_level', 'medium')
    if energy == 'high':
        emotions['angry'] += 0.2
        emotions['anxious'] += 0.15
        emotions['happy'] += 0.1
    elif energy == 'low':
        emotions['sad'] += 0.2
        emotions['calm'] += 0.15
        emotions['tired'] = 0.15

    # Adjust based on pace
    pace = audio.get('pace', 'normal')
    if pace == 'fast':
        emotions['anxious'] += 0.2
        emotions['angry'] += 0.1
    elif pace == 'slow':
        emotions['sad'] += 0.15
        emotions['calm'] += 0.1

    # Incorporate text sentiment if available
    if text and isinstance(text, dict):
        text_scores = text.get('scores', {})
        for emotion, score in text_scores.items():
            if emotion in emotions:
                emotions[emotion] += score * 0.5
            else:
                emotions[emotion] = score * 0.5

    # Normalize
    total = sum(emotions.values())
    if total > 0:
        emotions = {e: round(s/total, 2) for e, s in emotions.items()}

    # Find primary emotion
    primary = max(emotions.keys(), key=lambda k: emotions[k])  # type: ignore

    return {
        'all': emotions,
        'primary': primary
    }


# ============================================================================
# Service Status
# ============================================================================

@voice_bp.route('/status', methods=['GET'])
@rate_limit_by_endpoint
def voice_service_status():
    """Check if voice services are available"""
    try:
        from ..utils.speech_utils import initialize_google_speech
        google_available = initialize_google_speech()

        return APIResponse.success({
            "googleSpeech": google_available,
            "webSpeechFallback": True,
            "emotionAnalysis": True,
            "supportedLanguages": ['sv-SE', 'en-US', 'en-GB', 'de-DE', 'fr-FR']
        }, "Voice service status retrieved")
    except Exception as e:
        logger.error(f"Voice status check failed: {e}")
        return APIResponse.success({
            "googleSpeech": False,
            "webSpeechFallback": True,
            "emotionAnalysis": True,
            "error": "Speech service status unavailable"
        }, "Voice service status retrieved with errors")


# ============================================================================
# Save Voice Recording
# ============================================================================

@voice_bp.route('/save-recording', methods=['POST'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def save_voice_recording():
    """
    Save voice recording analysis to Firestore

    Request body:
        transcript: Transcribed text
        primary_emotion: Primary emotion detected
        emotion_confidences: Dict of emotion confidence scores
        energy_level: Energy level (low/medium/high)
        speaking_pace: Speaking pace (slow/normal/fast)
        volume_variation: Volume variation (low/moderate/high)
        valence: Valence score (-1 to 1)
        arousal: Arousal score (-1 to 1)
        audio_duration_ms: Audio duration in milliseconds
        language: Language code
    """
    user_id = g.get('user_id')
    if not user_id:
        return APIResponse.unauthorized("Authentication required")

    data = request.get_json(silent=True)
    if not data:
        return APIResponse.bad_request("No data provided")

    try:
        from ..firebase_config import db

        # Validate and sanitize recording fields
        emotion_confidences = data.get('emotion_confidences', {})
        if not isinstance(emotion_confidences, dict):
            emotion_confidences = {}
        else:
            emotion_confidences = {
                str(k): float(v) if isinstance(v, int | float) and 0 <= v <= 1 else 0.0
                for k, v in emotion_confidences.items()
            }

        audio_duration_ms = data.get('audio_duration_ms', 0)
        try:
            audio_duration_ms = int(audio_duration_ms)
        except (TypeError, ValueError):
            audio_duration_ms = 0
        if audio_duration_ms < 0 or audio_duration_ms > 3_600_000:  # max 1 hour
            audio_duration_ms = 0

        energy_level = data.get('energy_level', 'medium')
        if energy_level not in VALID_ENERGY_LEVELS:
            energy_level = 'medium'

        speaking_pace = data.get('speaking_pace', 'normal')
        if speaking_pace not in VALID_SPEAKING_PACES:
            speaking_pace = 'normal'

        volume_variation = data.get('volume_variation', 'moderate')
        if volume_variation not in VALID_VOLUME_VARIATIONS:
            volume_variation = 'moderate'

        valence = data.get('valence')
        if isinstance(valence, int | float) and -1 <= valence <= 1:
            valence = float(valence)
        else:
            valence = None

        arousal = data.get('arousal')
        if isinstance(arousal, int | float) and -1 <= arousal <= 1:
            arousal = float(arousal)
        else:
            arousal = None

        recording_data = {
            'transcript': sanitize_text(data.get('transcript', ''), max_length=10000),
            'primary_emotion': sanitize_text(data.get('primary_emotion', ''), max_length=64),
            'emotion_confidences': emotion_confidences,
            'energy_level': energy_level,
            'speaking_pace': speaking_pace,
            'volume_variation': volume_variation,
            'valence': valence,
            'arousal': arousal,
            'audio_duration_ms': audio_duration_ms,
            'language': sanitize_text(data.get('language', 'sv-SE'), max_length=16),
            'created_at': firestore.SERVER_TIMESTAMP
        }

        # Save to Firestore
        db.collection('users').document(user_id)\
            .collection('voice_recordings')\
            .add(recording_data)

        audit_log(
            event_type="VOICE_RECORDING_SAVED",
            user_id=user_id,
            details={
                "primary_emotion": recording_data['primary_emotion'],
                "transcript_length": len(recording_data['transcript']),
                "audio_duration_ms": recording_data['audio_duration_ms']
            }
        )

        logger.info(f"✅ Voice recording saved for user {user_id}")

        return APIResponse.success({
            "message": "Voice recording saved successfully"
        }, "Voice recording saved")

    except Exception as e:
        logger.exception(f"❌ Failed to save voice recording: {e}")
        audit_log(
            event_type="VOICE_RECORDING_SAVE_FAILED",
            user_id=user_id,
            details={"error": str(e)}
        )
        return APIResponse.error("Failed to save voice recording", "SAVE_ERROR", 500)


# ============================================================================
# Get Voice Recordings History
# ============================================================================

@voice_bp.route('/recordings', methods=['GET'])
@AuthService.jwt_required
@rate_limit_by_endpoint
def get_voice_recordings():
    """
    Get voice recordings history for user

    Query params:
        limit: Maximum number of recordings (default: 50, max: 100)
    """
    user_id = g.get('user_id')
    if not user_id:
        return APIResponse.unauthorized("Authentication required")

    try:
        from ..firebase_config import db

        try:
            limit = min(int(request.args.get('limit', 50)), 100)
        except (TypeError, ValueError):
            limit = 50
        if limit < 1:
            # Firestore raises InvalidArgument on a negative .limit(); fall
            # back to the default, matching how this route treats bad input.
            limit = 50

        recordings_ref = db.collection('users').document(user_id)\
            .collection('voice_recordings')\
            .order_by('created_at', direction='DESCENDING')\
            .limit(limit)

        recordings = recordings_ref.stream()

        recordings_list = []
        for doc in recordings:
            data = doc.to_dict()
            data['id'] = doc.id
            if 'created_at' in data and hasattr(data['created_at'], 'isoformat'):
                data['created_at'] = data['created_at'].isoformat()
            recordings_list.append(data)

        logger.info(f"Retrieved {len(recordings_list)} voice recordings for user {user_id}")

        return APIResponse.success({
            "recordings": recordings_list,
            "count": len(recordings_list)
        }, "Voice recordings retrieved")

    except Exception as e:
        logger.exception(f"❌ Failed to get voice recordings: {e}")
        return APIResponse.error("Failed to get voice recordings", "GET_ERROR", 500)
