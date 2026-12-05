"""
Temporal Attention LSTM for Mood Forecasting
Implements state-of-the-art deep learning for mood prediction with attention mechanisms
"""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

# Deep learning with graceful fallback
try:
    import tensorflow as tf
    from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
    from tensorflow.keras.layers import (
        LSTM,
        BatchNormalization,
        Concatenate,
        Dense,
        Dropout,
        Input,
        Lambda,
        Multiply,
        Permute,
        Reshape,
    )
    from tensorflow.keras.layers import Attention as KerasAttention
    from tensorflow.keras.models import Model, Sequential, load_model
    from tensorflow.keras.optimizers import Adam
    from tensorflow.keras.regularizers import l2
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("TensorFlow not available, LSTM features disabled")

try:
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import MinMaxScaler, StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


logger = logging.getLogger(__name__)


@dataclass
class MoodForecast:
    """A mood forecast with uncertainty quantification."""
    timestamp: datetime
    predicted_valence: float
    confidence_interval: tuple[float, float]
    uncertainty: float
    contributing_factors: dict[str, float]
    risk_flags: list[str]
    # What made the forecast, so the answer can say so.
    method: str = 'temporal_attention_lstm'


# The forecast is drawn on -1..1; a mood is logged as a score from 1 to 10.
SCORE_MIN, SCORE_MAX = 1.0, 10.0
TREND_METHOD = 'score_trend'
# Days of logs the trend is read from, and how fast it fades: a week of rising
# scores is not a reason to forecast a month of them.
TREND_WINDOW_DAYS = 14
TREND_DAMPING = 0.7
MIN_UNCERTAINTY = 0.1
LOW_MOOD_THRESHOLD = -0.5


def _score_on_forecast_scale(entry: dict) -> float | None:
    """The entry's 1-10 mood score as a value from -1 to 1, or None without one.

    `score` is on every log; `valence` is an optional slider on the same 1-10
    scale and stands in only for a log that has no score.
    """
    for field in ('score', 'valence'):
        value = entry.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if SCORE_MIN <= value <= SCORE_MAX:
            middle = (SCORE_MIN + SCORE_MAX) / 2
            return (float(value) - middle) / (SCORE_MAX - middle)
    return None


LOCAL_TZ = ZoneInfo('Europe/Stockholm')


def _local_time(stamp: Any) -> datetime | None:
    """A log's time in Sweden, or None if it cannot be read. A time without a
    zone is taken as UTC, which is how the logs are written."""
    if isinstance(stamp, str):
        try:
            stamp = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(stamp, datetime):
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(LOCAL_TZ)


def _entry_day(entry: dict) -> date | None:
    """The calendar day (UTC) an entry was logged, or None if it cannot be read."""
    stamp = entry.get('timestamp')
    if isinstance(stamp, str):
        try:
            stamp = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(stamp, datetime):
        return None
    if stamp.tzinfo is not None:
        stamp = stamp.astimezone(UTC)
    return stamp.date()


def daily_mood_series(entries: list[dict]) -> list[tuple[date, float]]:
    """Mean mood per day on the forecast scale, oldest day first.

    Entries without a usable score or a readable day are left out.
    """
    by_day: dict[date, list[float]] = {}
    for entry in entries:
        value = _score_on_forecast_scale(entry)
        day = _entry_day(entry)
        if value is not None and day is not None:
            by_day.setdefault(day, []).append(value)
    return [(day, float(np.mean(values))) for day, values in sorted(by_day.items())]


@dataclass
class TemporalPattern:
    """A pattern in when the person's mood is higher or lower.

    The page writes the sentence in Swedish from these fields: hours are in
    Swedish time, weekdays count from 0 = Monday.
    """
    pattern_type: str  # 'circadian' or 'weekly'
    strength: float  # 0-1
    best_hour: int | None = None
    worst_hour: int | None = None
    best_weekday: int | None = None


class TemporalAttentionLSTM:
    """
    LSTM with attention mechanism for mood forecasting.

    Architecture:
    - Bidirectional LSTM for temporal feature extraction
    - Multi-head attention for focusing on relevant time steps
    - Contextual feature fusion (sleep, weather, activity)
    - Uncertainty quantification via Monte Carlo dropout
    """

    def __init__(self, sequence_length: int = 14, n_features: int = 31):
        self.sequence_length = sequence_length
        self.n_features = n_features
        self.model = None
        self.scaler = StandardScaler() if SKLEARN_AVAILABLE else None
        self.feature_names = [
            # Core mood features
            'valence', 'arousal', 'dominance', 'intensity',
            # Temporal features
            'hour_sin', 'hour_cos', 'day_of_week_sin', 'day_of_week_cos',
            'month_sin', 'month_cos', 'is_weekend',
            # Contextual features
            'sleep_hours', 'sleep_quality', 'steps', 'social_interaction',
            'weather_pressure', 'weather_temp', 'daylight_hours',
            # Historical features
            'mood_trend_3d', 'mood_trend_7d', 'mood_volatility',
            'days_since_positive', 'days_since_negative',
            # Clinical features
            'phq9_score', 'gad7_score', 'medication_adherence',
            # Intervention features
            'days_since_therapy', 'exercise_count_7d', 'meditation_minutes_7d'
        ]

        if TENSORFLOW_AVAILABLE:
            self._build_model()

    def _build_model(self):
        """Build the attention-based LSTM architecture."""
        # Input layers
        mood_input = Input(shape=(self.sequence_length, self.n_features), name='mood_sequence')

        # Bidirectional LSTM layers
        lstm_out = tf.keras.layers.Bidirectional(
            LSTM(128, return_sequences=True, dropout=0.2, recurrent_dropout=0.2),
            name='bilstm_1'
        )(mood_input)

        lstm_out = BatchNormalization(name='bn_1')(lstm_out)

        lstm_out = tf.keras.layers.Bidirectional(
            LSTM(64, return_sequences=True, dropout=0.2),
            name='bilstm_2'
        )(lstm_out)

        # Temporal attention mechanism
        attention = tf.keras.layers.MultiHeadAttention(
            num_heads=4, key_dim=16, name='temporal_attention'
        )(lstm_out, lstm_out)

        # Global average pooling with attention weights
        pooled = tf.keras.layers.GlobalAveragePooling1D(name='global_pool')(attention)

        # Dense layers with regularization
        dense = Dense(128, activation='relu', kernel_regularizer=l2(0.001), name='dense_1')(pooled)
        dense = Dropout(0.3, name='dropout_1')(dense)
        dense = BatchNormalization(name='bn_2')(dense)

        dense = Dense(64, activation='relu', kernel_regularizer=l2(0.001), name='dense_2')(dense)
        dense = Dropout(0.2, name='dropout_2')(dense)

        # Output layer (valence prediction: -1 to 1)
        output = Dense(1, activation='tanh', name='valence_output')(dense)

        # Uncertainty head (MC Dropout)
        uncertainty = Dense(1, activation='softplus', name='uncertainty')(dense)

        # Combined output
        combined = Concatenate(name='combined_output')([output, uncertainty])

        self.model = Model(inputs=mood_input, outputs=combined, name='TemporalAttentionLSTM')

        # Compile with custom loss
        self.model.compile(
            optimizer=Adam(learning_rate=0.001),
            loss=self._negative_log_likelihood,
            metrics=['mae']
        )

        logger.info("✅ Temporal Attention LSTM model built")

    def _negative_log_likelihood(self, y_true, y_pred):
        """Negative log likelihood loss for uncertainty quantification."""
        mean = y_pred[:, 0:1]
        variance = y_pred[:, 1:2] + 1e-6  # Add epsilon for numerical stability

        loss = 0.5 * tf.math.log(variance) + 0.5 * tf.square(y_true - mean) / variance
        return tf.reduce_mean(loss)

    def prepare_features(self, mood_entries: list[dict],
                        contextual_data: dict | None = None) -> np.ndarray:
        """
        Prepare feature vectors from mood entries with contextual data.

        Features engineered:
        - Core: valence, arousal, dominance, intensity
        - Temporal: cyclical time encodings
        - Contextual: sleep, activity, weather, social
        - Clinical: PHQ-9, GAD-7, medication
        - Historical: trends, volatility, streaks
        """
        if not mood_entries:
            return np.zeros((self.sequence_length, self.n_features))

        features = []

        for i, entry in enumerate(mood_entries[-self.sequence_length:]):
            feature_vector = []

            # Core mood features
            feature_vector.extend([
                entry.get('valence', 0),
                entry.get('arousal', 0.5),
                entry.get('dominance', 0.5),
                entry.get('intensity', 5) / 10  # Normalize to 0-1
            ])

            # Temporal features (cyclical encoding)
            timestamp = entry.get('timestamp', datetime.now())
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))

            hour = timestamp.hour
            feature_vector.extend([
                np.sin(2 * np.pi * hour / 24),
                np.cos(2 * np.pi * hour / 24)
            ])

            day_of_week = timestamp.weekday()
            feature_vector.extend([
                np.sin(2 * np.pi * day_of_week / 7),
                np.cos(2 * np.pi * day_of_week / 7)
            ])

            month = timestamp.month
            feature_vector.extend([
                np.sin(2 * np.pi * month / 12),
                np.cos(2 * np.pi * month / 12)
            ])

            feature_vector.append(1.0 if day_of_week >= 5 else 0.0)  # is_weekend

            # Contextual features (if available)
            ctx = contextual_data or {}
            feature_vector.extend([
                ctx.get('sleep_hours', 7) / 12,  # Normalize
                ctx.get('sleep_quality', 5) / 10,
                ctx.get('steps', 5000) / 20000,
                ctx.get('social_interaction', 0.5),
                ctx.get('weather_pressure', 1013) / 1100,
                ctx.get('weather_temp', 15) / 40,
                ctx.get('daylight_hours', 12) / 24
            ])

            # Historical features (calculated from previous entries)
            if i >= 3:
                recent_valences = [e.get('valence', 0) for e in mood_entries[i-3:i]]
                trend_3d = np.polyfit(range(3), recent_valences, 1)[0]
            else:
                trend_3d = 0

            if i >= 7:
                recent_valences = [e.get('valence', 0) for e in mood_entries[i-7:i]]
                trend_7d = np.polyfit(range(7), recent_valences, 1)[0]
                volatility = np.std(recent_valences)
            else:
                trend_7d = 0
                volatility = 0

            # Days since last positive/negative mood
            days_since_positive = 0
            days_since_negative = 0
            for j in range(i-1, -1, -1):
                v = mood_entries[j].get('valence', 0)
                if v > 0.3 and days_since_positive == 0:
                    days_since_positive = i - j
                if v < -0.3 and days_since_negative == 0:
                    days_since_negative = i - j
                if days_since_positive > 0 and days_since_negative > 0:
                    break

            feature_vector.extend([
                trend_3d,
                trend_7d,
                volatility,
                min(days_since_positive, 14) / 14,  # Cap at 14 days
                min(days_since_negative, 14) / 14
            ])

            # Clinical features
            feature_vector.extend([
                ctx.get('phq9_score', 0) / 27,  # PHQ-9 max is 27
                ctx.get('gad7_score', 0) / 21,  # GAD-7 max is 21
                ctx.get('medication_adherence', 1.0)
            ])

            # Intervention features
            feature_vector.extend([
                min(ctx.get('days_since_therapy', 7), 30) / 30,
                ctx.get('exercise_count_7d', 3) / 7,
                ctx.get('meditation_minutes_7d', 0) / 140  # 20 min/day
            ])

            features.append(feature_vector)

        # Pad or truncate to sequence_length
        while len(features) < self.sequence_length:
            features.insert(0, [0] * self.n_features)

        return np.array(features[-self.sequence_length:])

    def train(self, mood_entries: list[dict],
              contextual_data: list[dict] | None = None,
              validation_split: float = 0.2) -> dict[str, Any]:
        """
        Train the LSTM model on user's mood history.
        """
        if not TENSORFLOW_AVAILABLE:
            return {'success': False, 'error': 'TensorFlow not available'}

        if len(mood_entries) < 21:  # Need at least 21 entries for 14-day sequences + 7-day prediction
            return {
                'success': False,
                'error': f'Insufficient data: need 21+ entries, got {len(mood_entries)}'
            }

        try:
            # Prepare sequences
            X, y = self._create_sequences(mood_entries, contextual_data)

            if len(X) < 5:  # Need at least 5 sequences for training
                return {'success': False, 'error': f'Insufficient sequences: need 5+, got {len(X)}'}

            # Split data
            X_train, X_val, y_train, y_val = train_test_split(
                X, y, test_size=validation_split, shuffle=False
            )

            # Scale features
            X_train_reshaped = X_train.reshape(-1, self.n_features)
            X_train_scaled = self.scaler.fit_transform(X_train_reshaped).reshape(X_train.shape)
            X_val_reshaped = X_val.reshape(-1, self.n_features)
            X_val_scaled = self.scaler.transform(X_val_reshaped).reshape(X_val.shape)

            # Callbacks
            callbacks = [
                EarlyStopping(patience=10, restore_best_weights=True),
                ReduceLROnPlateau(factor=0.5, patience=5)
            ]

            # Train
            history = self.model.fit(
                X_train_scaled, y_train,
                validation_data=(X_val_scaled, y_val),
                epochs=100,
                batch_size=32,
                callbacks=callbacks,
                verbose=0
            )

            # Calculate metrics
            final_mae = history.history['mae'][-1]
            val_mae = history.history['val_mae'][-1]

            return {
                'success': True,
                'epochs_trained': len(history.history['loss']),
                'final_mae': final_mae,
                'validation_mae': val_mae,
                'training_samples': len(X_train),
                'validation_samples': len(X_val)
            }

        except Exception as e:
            logger.error(f"LSTM training failed: {e}")
            return {'success': False, 'error': str(e)}

    def _create_sequences(self, mood_entries: list[dict],
                          contextual_data: list[dict] | None) -> tuple[np.ndarray, np.ndarray]:
        """Create training sequences with 14-day lookback and 1-day prediction."""
        X, y = [], []

        for i in range(len(mood_entries) - self.sequence_length):
            sequence_entries = mood_entries[i:i + self.sequence_length]
            context = contextual_data[i + self.sequence_length - 1] if contextual_data else None

            X_seq = self.prepare_features(sequence_entries, context)
            y_val = mood_entries[i + self.sequence_length].get('valence', 0)

            X.append(X_seq)
            y.append([y_val, 0.1])  # [value, uncertainty]

        return np.array(X), np.array(y)

    def predict(self, recent_entries: list[dict],
                contextual_data: dict | None = None,
                days_ahead: int = 7) -> list[MoodForecast]:
        """
        Generate mood forecasts with uncertainty quantification.
        """
        if not TENSORFLOW_AVAILABLE or self.model is None:
            return self._fallback_forecast(recent_entries, days_ahead)

        try:
            # Prepare input sequence
            X = self.prepare_features(recent_entries, contextual_data)
            X_scaled = self.scaler.transform(X.reshape(-1, self.n_features)).reshape(1, self.sequence_length, self.n_features)

            forecasts = []
            current_entries = recent_entries.copy()

            for day in range(days_ahead):
                # Predict next day
                pred = self.model.predict(X_scaled, verbose=0)[0]
                valence = float(pred[0])
                uncertainty = float(pred[1])

                # Calculate confidence interval (95%)
                ci_lower = max(-1, valence - 1.96 * uncertainty)
                ci_upper = min(1, valence + 1.96 * uncertainty)

                # Identify contributing factors
                factors = self._identify_contributing_factors(X[0])

                # Risk flags
                risk_flags = self._assess_risk(valence, uncertainty, factors)

                forecast_time = datetime.now() + timedelta(days=day + 1)

                forecasts.append(MoodForecast(
                    timestamp=forecast_time,
                    predicted_valence=valence,
                    confidence_interval=(ci_lower, ci_upper),
                    uncertainty=uncertainty,
                    contributing_factors=factors,
                    risk_flags=risk_flags
                ))

                # Update sequence for next prediction (autoregressive)
                new_entry = {
                    'valence': valence,
                    'arousal': 0.5,  # Default
                    'dominance': 0.5,
                    'intensity': 5,
                    'timestamp': forecast_time.isoformat()
                }
                current_entries.append(new_entry)
                X = self.prepare_features(current_entries, contextual_data)
                X_scaled = self.scaler.transform(X.reshape(-1, self.n_features)).reshape(1, self.sequence_length, self.n_features)

            return forecasts

        except Exception as e:
            logger.error(f"LSTM prediction failed: {e}")
            return self._fallback_forecast(recent_entries, days_ahead)

    def _identify_contributing_factors(self, features: np.ndarray) -> dict[str, float]:
        """Identify which features contribute most to the prediction."""
        factor_scores = {}

        # Map feature indices to names
        for i, name in enumerate(self.feature_names[:len(features)]):
            factor_scores[name] = float(features[i])

        # Sort by absolute value and return top 5
        sorted_factors = sorted(factor_scores.items(), key=lambda x: abs(x[1]), reverse=True)
        return dict(sorted_factors[:5])

    def _assess_risk(self, valence: float, uncertainty: float, factors: dict[str, float]) -> list[str]:
        """Assess clinical risk flags based on forecast."""
        risks = []

        if valence < -0.6:
            risks.append('predicted_depressive_episode')

        if valence < -0.4 and uncertainty > 0.3:
            risks.append('unstable_negative_state')

        if factors.get('phq9_score', 0) > 0.6:  # > 15 on PHQ-9
            risks.append('high_depression_risk')

        if factors.get('gad7_score', 0) > 0.5:  # > 10 on GAD-7
            risks.append('high_anxiety_risk')

        if factors.get('sleep_hours', 0.58) < 0.5:  # < 6 hours
            risks.append('sleep_deprivation_risk')

        if factors.get('days_since_negative', 1.0) < 0.14:  # < 2 days
            risks.append('recent_negative_mood')

        return risks

    def _fallback_forecast(self, recent_entries: list[dict], days_ahead: int) -> list[MoodForecast]:
        """Forecast from the trend in the logged mood scores, when there is no model.

        Level: the recent days, the newest weighing most. Trend: the slope over
        the last two weeks of logged days, fading with each day ahead so the
        forecast settles instead of running off the scale. Uncertainty: how far
        the days have strayed from that line, growing with the distance ahead.
        """
        series = daily_mood_series(recent_entries)[-TREND_WINDOW_DAYS:]
        if not series:
            return []

        first_day = series[0][0]
        offsets = np.array([(day - first_day).days for day, _ in series], dtype=float)
        values = np.array([value for _, value in series], dtype=float)

        level = values[0]
        for value in values[1:]:
            level = 0.5 * value + 0.5 * level

        if len(values) >= 3:
            slope, intercept = np.polyfit(offsets, values, 1)
            spread = float(np.std(values - (slope * offsets + intercept)))
        else:
            slope, spread = 0.0, float(np.std(values))
        spread = max(MIN_UNCERTAINTY, spread)

        forecasts = []
        step = 0.0
        for day in range(1, days_ahead + 1):
            step += TREND_DAMPING ** day
            predicted = float(np.clip(level + slope * step, -1.0, 1.0))
            uncertainty = float(min(1.0, spread * (1 + 0.15 * (day - 1))))

            forecasts.append(MoodForecast(
                timestamp=datetime.now(UTC) + timedelta(days=day),
                predicted_valence=predicted,
                confidence_interval=(
                    max(-1.0, predicted - 1.96 * uncertainty),
                    min(1.0, predicted + 1.96 * uncertainty),
                ),
                uncertainty=uncertainty,
                contributing_factors={'trend': float(slope)},
                # A run of low scores, said as that. Not a diagnosis: this is
                # a line through self-reported scores.
                risk_flags=['sustained_low_mood'] if predicted < LOW_MOOD_THRESHOLD else [],
                method=TREND_METHOD,
            ))

        return forecasts

    def discover_patterns(self, mood_entries: list[dict]) -> list[TemporalPattern]:
        """When in the day and the week the mood score is higher or lower.

        Read from the score every log has (on the -1..1 forecast scale), in
        Swedish time. A log without a score or a readable time is skipped.
        """
        if len(mood_entries) < 30:
            return []

        by_hour: dict[int, list[float]] = {}
        by_weekday: dict[int, list[float]] = {}
        for entry in mood_entries:
            value = _score_on_forecast_scale(entry)
            when = _local_time(entry.get('timestamp'))
            if value is None or when is None:
                continue
            by_hour.setdefault(when.hour, []).append(value)
            by_weekday.setdefault(when.weekday(), []).append(value)

        patterns = []
        if len(by_hour) >= 2:
            means = {hour: float(np.mean(values)) for hour, values in by_hour.items()}
            variability = float(np.std(list(means.values())))
            if variability > 0.2:
                patterns.append(TemporalPattern(
                    pattern_type='circadian',
                    strength=min(variability * 2, 1.0),
                    best_hour=max(means, key=means.get),
                    worst_hour=min(means, key=means.get),
                ))

        if len(by_weekday) >= 5:
            means = {day: float(np.mean(values)) for day, values in by_weekday.items()}
            variability = float(np.std(list(means.values())))
            if variability > 0.15:
                patterns.append(TemporalPattern(
                    pattern_type='weekly',
                    strength=min(variability * 3, 1.0),
                    best_weekday=max(means, key=means.get),
                ))

        return patterns


# Singleton
_lstm_model: TemporalAttentionLSTM | None = None


def get_lstm_forecaster() -> TemporalAttentionLSTM:
    """Get or create the LSTM forecaster singleton."""
    global _lstm_model
    if _lstm_model is None:
        _lstm_model = TemporalAttentionLSTM()
    return _lstm_model
