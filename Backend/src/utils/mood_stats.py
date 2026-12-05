"""Mood statistics by one rule, the same as src/features/mood/moodStats.ts.

Both are tested against shared/mood_stats_cases.json.

A score is on 1-10. Entries written before the score was the person's own
value stored the sentiment scale (-1..1), or 0 with the sentiment beside it;
those are converted rather than read as 0, which is what made the same logs
average 5.0 on one page and 3.2 on another.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo('Europe/Stockholm')
POSITIVE_FROM = 7

# Swedish words in an old entry's label, checked in this order; the dashboard
# used the same table. An unmatched label is neutral.
_LABEL_SCORES: tuple[tuple[tuple[str, ...], float], ...] = (
    (('fantastisk', 'underbar', 'lycklig', 'euforisk', 'strålande'), 9),
    (('glad', 'nöjd', 'bra', 'positiv', 'energisk', 'spännande'), 8),
    (('okej', 'lugn', 'avslappnad', 'stabil'), 7),
    (('neutral', 'så där', 'varken', 'medel'), 5),
    (('trött', 'uttråkad', 'irriterad', 'stressad'), 4),
    (('ledsen', 'orolig', 'nervös', 'ängslig'), 3),
    (('arg', 'frustrerad', 'deprimerad', 'hopplös'), 2),
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None  # NaN


def round_half_up(value: float, places: int = 0) -> float:
    """Round halves up, as JavaScript's Math.round does; Python's round() goes to even."""
    exponent = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(exponent, rounding=ROUND_HALF_UP))


def _from_sentiment(value: float) -> float:
    return round_half_up((value + 1) * 4.5 + 1, 1)


def score_from_label(label: str | None) -> float:
    text = (label or '').lower()
    for words, score in _LABEL_SCORES:
        if any(word in text for word in words):
            return score
    return 5


def normalized_score(entry: dict[str, Any]) -> float | None:
    """The entry's mood on 1-10, or None if it has nothing to score."""
    score = _number(entry.get('score'))
    sentiment = _number(entry.get('sentiment_score'))
    result: float | None = None
    if score is not None:
        if 1 <= score <= 10:
            result = score
        elif score == 0:
            if sentiment is not None and -1 <= sentiment <= 1:
                result = _from_sentiment(sentiment)
            else:
                result = score_from_label(entry.get('mood_text'))
        elif -1 <= score <= 1:
            result = _from_sentiment(score)
    if result is None and sentiment is not None and -1 <= sentiment <= 1:
        result = _from_sentiment(sentiment)
    return None if result is None else max(1.0, min(10.0, result))


def local_day(timestamp: Any) -> date | None:
    """The Swedish calendar day of a stored timestamp."""
    if isinstance(timestamp, str):
        try:
            timestamp = datetime.fromisoformat(timestamp.strip().replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(timestamp, datetime):
        return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return timestamp.astimezone(LOCAL_TZ).date()


def streak_days(days: set[date], today: date) -> int:
    """Consecutive days with a log, ending today, or yesterday if not yet today."""
    day = today if today in days else today - timedelta(days=1)
    count = 0
    while day in days:
        count += 1
        day -= timedelta(days=1)
    return count


def mood_stats(entries: list[dict[str, Any]], now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    scores = [s for s in (normalized_score(e) for e in entries) if s is not None]
    days = {d for d in (local_day(e.get('timestamp')) for e in entries) if d is not None}
    today = (now if now.tzinfo else now.replace(tzinfo=UTC)).astimezone(LOCAL_TZ).date()
    return {
        'total': len(entries),
        'scored': len(scores),
        'average': round_half_up(sum(scores) / len(scores), 1) if scores else None,
        'positivePercentage': int(round_half_up(100 * sum(1 for s in scores if s >= POSITIVE_FROM) / len(scores))) if scores else None,
        'streak': streak_days(days, today),
    }
