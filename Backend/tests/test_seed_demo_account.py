"""The demo account is seeded with data that looks like a real person's fortnight.

Was: the only demo data was what testers typed, notes such as "QA-test".
Now: scripts/seed_demo_account.py builds 9 mood logs over the past 14 days
with Swedish notes, 2 journal entries, and a PHQ-9 and GAD-7 from the last
week, all in the shapes the routes write. It changes nothing unless run with
--apply.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

from scripts import seed_demo_account as seed

NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def test_mood_logs_cover_the_last_fortnight():
    moods = seed.build_moods(NOW)
    assert 7 <= len(moods) <= 10
    for mood in moods:
        when = datetime.fromisoformat(mood['timestamp'])
        assert NOW - timedelta(days=14) <= when <= NOW
        assert isinstance(mood['score'], int) and 1 <= mood['score'] <= 10
        assert mood['note'] and 'qa' not in mood['note'].lower() and 'test' not in mood['note'].lower()
    assert len({m['timestamp'][:10] for m in moods}) == len(moods), 'one log per day'


def test_two_journal_entries_belong_to_the_user():
    entries = seed.build_journal('demo-uid', NOW)
    assert len(entries) == 2
    assert all(e['user_id'] == 'demo-uid' and e['content'] for e in entries)


def test_recent_phq9_and_gad7_without_a_crisis_flag():
    assessments = seed.build_assessments(NOW)
    assert sorted(a['type'] for a in assessments) == ['gad7', 'phq9']
    for a in assessments:
        assert NOW - timedelta(days=7) <= datetime.fromisoformat(a['timestamp']) <= NOW
        assert a['risk_level'] not in ('severe', 'crisis')
    phq9 = next(a for a in assessments if a['type'] == 'phq9')
    assert phq9['self_harm_score'] == 0 and phq9['suicidal_ideation'] is False


def test_user_document_has_consents_and_finished_onboarding():
    doc = seed.build_user_doc('demo@example.test', NOW)
    assert doc['onboarding_completed'] is True
    assert doc['consents'] and all(c['granted'] and not c['withdrawn'] for c in doc['consents'].values())
    assert doc['name'] == 'Demoanvändare'


def test_demo_account_shows_the_premium_features():
    from src.services.subscription_service import SubscriptionService

    doc = seed.build_user_doc('demo@example.test', NOW)
    context = SubscriptionService.get_plan_context(doc, user_id='demo-uid')
    assert context['plan'] == 'premium'


def test_dry_run_writes_nothing(monkeypatch, capsys):
    monkeypatch.setenv('DEMO_EMAIL', 'demo@example.test')
    monkeypatch.setenv('DEMO_PASSWORD', 'a-long-demo-password')
    db, auth = MagicMock(), MagicMock()
    assert seed.main([], db=db, auth=auth, now=NOW) == 0
    db.collection.assert_not_called()
    auth.create_user.assert_not_called()
    assert '--apply' in capsys.readouterr().out
