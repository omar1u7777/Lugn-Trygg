"""Seed (or reset) the shared demo account behind "Testa demo".

Writes, for the account DEMO_EMAIL / DEMO_PASSWORD:
  - the Firebase Auth user, created if it does not exist
  - users/{uid}: name, consents, finished onboarding, wellness goals
  - 9 mood logs over the past 14 days, with Swedish notes
  - 2 journal entries
  - a PHQ-9 and a GAD-7 from the past week

Earlier demo data for that account (moods, journal entries, assessments,
chat history) is deleted first, so running it again resets the account.

Without --apply it only prints what it would do. Run from Backend/:

    DEMO_EMAIL=... DEMO_PASSWORD=... python scripts/seed_demo_account.py --apply

then set DEMO_LOGIN_ENABLED=true, DEMO_EMAIL, DEMO_PASSWORD and the printed
DEMO_USER_ID on the backend.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

MIN_PASSWORD_LENGTH = 12

# (days ago, hour, score, valence, arousal, note, tags)
_MOODS: list[tuple[int, int, int, int, int, str, list[str]]] = [
    (13, 8, 5, 5, 4, 'Sov dåligt, men en promenad i morse hjälpte lite.', ['sömn', 'promenad']),
    (11, 19, 6, 6, 5, 'Lugn kväll med en bok och te.', ['vila']),
    (10, 12, 4, 4, 6, 'Stressigt möte på jobbet, svårt att släppa det.', ['jobb', 'stress']),
    (8, 21, 6, 6, 4, 'Ringde en vän och pratade länge. Kändes bra.', ['vänner']),
    (7, 9, 7, 7, 6, 'Gjorde andningsövningen innan frukost.', ['andning']),
    (5, 18, 5, 5, 5, 'Trött efter en lång dag, tog det lugnt.', ['trötthet']),
    (3, 7, 7, 7, 7, 'Sov åtta timmar för första gången på länge.', ['sömn']),
    (2, 16, 8, 8, 6, 'Fika med kollegor i solen.', ['vänner', 'jobb']),
    (0, 8, 7, 7, 5, 'Morgonpromenad och en plan för dagen.', ['promenad']),
]

_JOURNAL: list[tuple[int, str, str, list[str]]] = [
    (9, 'Jobbet tar mycket energi just nu. Jag märker att jag sover sämre när jag '
        'tänker på mejl på kvällen. Ska prova att stänga av notiserna efter klockan sju.',
     'stressad', ['jobb', 'sömn']),
    (1, 'Bättre vecka. Promenaderna på morgonen gör skillnad, och samtalet med Sara '
        'påminde mig om att jag inte behöver lösa allt själv.',
     'hoppfull', ['promenad', 'vänner']),
]

# Answers 0-3 per question: mild symptoms, no thoughts of self-harm.
_PHQ9 = {
    'little_interest': 1, 'feeling_down': 1, 'sleep_problems': 2, 'feeling_tired': 1,
    'appetite': 0, 'feeling_bad': 1, 'concentration': 1, 'moving_slowly': 0, 'self_harm': 0,
}
_GAD7 = {
    'feeling_nervous': 1, 'cant_control_worry': 1, 'worrying_too_much': 2,
    'trouble_relaxing': 1, 'restless': 0, 'easily_annoyed': 1, 'afraid': 0,
}

WELLNESS_GOALS = ['Bättre sömn', 'Minska stress', 'Mer rörelse']


def _at(now: datetime, days_ago: int, hour: int) -> datetime:
    return (now - timedelta(days=days_ago)).replace(hour=hour, minute=0, second=0, microsecond=0)


def build_moods(now: datetime) -> list[dict[str, Any]]:
    moods = []
    for days_ago, hour, score, valence, arousal, note, tags in _MOODS:
        when = min(_at(now, days_ago, hour), now)
        moods.append({
            'mood_text': note,
            'note': note,
            'timestamp': when.isoformat(),
            'score': score,
            'valence': valence,
            'arousal': arousal,
            'sentiment': 'POSITIVE' if score >= 7 else 'NEGATIVE' if score <= 4 else 'NEUTRAL',
            'sentiment_score': 0,
            'emotions_detected': [],
            'tags': tags,
            'context': None,
        })
    return moods


def build_journal(user_id: str, now: datetime) -> list[dict[str, Any]]:
    entries = []
    for days_ago, content, mood, tags in _JOURNAL:
        when = _at(now, days_ago, 21).isoformat()
        entries.append({
            'user_id': user_id, 'content': content, 'mood': mood, 'tags': tags,
            'created_at': when, 'updated_at': when,
        })
    return entries


def build_assessments(now: datetime) -> list[dict[str, Any]]:
    from src.services.clinical_assessment import calculate_gad7, calculate_phq9

    phq9 = calculate_phq9(_PHQ9)
    gad7 = calculate_gad7(_GAD7)
    common = lambda r: {  # noqa: E731 - the shared fields of both results
        'total_score': r.total_score, 'severity': r.severity, 'risk_level': r.risk_level.value,
        'item_scores': r.item_scores, 'interpretation': r.interpretation,
        'follow_up_timeframe': r.follow_up_timeframe, 'recommendations': r.recommendations,
    }
    return [
        {'timestamp': (now - timedelta(days=4)).isoformat(), 'type': 'phq9', **common(phq9),
         'suicidal_ideation': phq9.suicidal_ideation_flag, 'self_harm_score': phq9.self_harm_score},
        {'timestamp': (now - timedelta(days=4, minutes=-10)).isoformat(), 'type': 'gad7', **common(gad7)},
    ]


def build_user_doc(email: str, now: datetime) -> dict[str, Any]:
    from src.services.consent_service import ConsentService

    consents = {
        name: {'granted': True, 'granted_at': now.isoformat(), 'version': meta['version'], 'withdrawn': False}
        for name, meta in ConsentService().required_consents.items()
    }
    return {
        'email': email,
        'name': 'Demoanvändare',
        'is_demo': True,
        'consents': consents,
        'onboarding_completed': True,
        'onboarding_completed_at': now.isoformat(),
        'wellnessGoals': WELLNESS_GOALS,
        # So the demo shows the premium features too. No payment is attached.
        'subscription': {'plan': 'premium', 'status': 'active'},
        'language': 'sv',
        'created_at': (now - timedelta(days=21)).isoformat(),
    }


def _delete_all(query) -> int:
    count = 0
    for doc in query.stream():
        doc.reference.delete()
        count += 1
    return count


def _apply(db, auth, email: str, password: str, now: datetime) -> str:
    try:
        uid = auth.get_user_by_email(email).uid
    except Exception:  # noqa: BLE001 - firebase_admin raises UserNotFoundError
        uid = auth.create_user(email=email, password=password, display_name='Demoanvändare').uid
    else:
        auth.update_user(uid, password=password)

    user_ref = db.collection('users').document(uid)
    for sub in ('moods', 'clinical_assessments', 'conversations'):
        _delete_all(user_ref.collection(sub))
    _delete_all(db.collection('journal_entries').where('user_id', '==', uid))

    user_ref.set(build_user_doc(email, now), merge=True)
    for mood in build_moods(now):
        user_ref.collection('moods').add(mood)
    for entry in build_journal(uid, now):
        db.collection('journal_entries').add(entry)
    for assessment in build_assessments(now):
        user_ref.collection('clinical_assessments').add(assessment)
    return uid


def main(argv: list[str] | None = None, *, db=None, auth=None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description='Seed or reset the shared demo account.')
    parser.add_argument('--apply', action='store_true', help='write to Firebase (default: only print the plan)')
    args = parser.parse_args(argv)

    email = os.getenv('DEMO_EMAIL', '').strip().lower()
    password = os.getenv('DEMO_PASSWORD', '')
    if not email or len(password) < MIN_PASSWORD_LENGTH:
        print(f'Set DEMO_EMAIL and DEMO_PASSWORD (at least {MIN_PASSWORD_LENGTH} characters).')
        return 2
    now = now or datetime.now(UTC)

    print(f'Demo account: {len(build_moods(now))} mood logs, {len(_JOURNAL)} journal entries, '
          'a PHQ-9 and a GAD-7; earlier demo data is deleted first.')
    if not args.apply:
        print('Dry run: nothing was written. Run again with --apply to write.')
        return 0

    if db is None or auth is None:
        from src.firebase_config import auth as firebase_auth
        from src.firebase_config import db as firestore_db
        db, auth = db or firestore_db, auth or firebase_auth
    uid = _apply(db, auth, email, password, now)
    print('Done. Set these on the backend:')
    print('  DEMO_LOGIN_ENABLED=true')
    print(f'  DEMO_USER_ID={uid}')
    print('  DEMO_EMAIL and DEMO_PASSWORD as used here')
    return 0


if __name__ == '__main__':
    sys.exit(main())
