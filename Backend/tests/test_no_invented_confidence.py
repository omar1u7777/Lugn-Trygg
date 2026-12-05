"""AI insights carry no made-up confidence, and the model is not cast as a psychologist.

Was: the weekly analysis answered `confidence: 0.85` whatever the data, the
AI recommendations 0.85 and the AI weekly insights 0.8, and /weekly-analysis
showed it as "85 %". Nothing measured them. The prompts also told the model
"Du är en erfaren psykolog", which the app is not.
The weekly text for a week with logs was also English ("Your mood has been
relatively neutral this week").
Now: those answers have no confidence field (the page hides the bar when
there is none), and the model is a supportive assistant that is not a
psychologist or therapist.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.services.ai.insight_generator import InsightGenerator


def _doc(i, score, sentiment):
    doc = MagicMock()
    doc.id = f'm{i}'
    doc.to_dict.return_value = {
        'score': score, 'sentiment': sentiment, 'timestamp': f'2026-12-0{i + 1}T09:00:00+00:00',
    }
    return doc


def test_weekly_analysis_has_no_confidence(client, auth_headers):
    db = MagicMock()
    moods = db.collection.return_value.document.return_value.collection.return_value
    moods.where.return_value.order_by.return_value.limit.return_value.stream.return_value = [
        _doc(0, 7, 'POSITIVE'), _doc(1, 5, 'NEUTRAL'), _doc(2, 3, 'NEGATIVE'),
    ]
    with patch('src.routes.mood_routes.db', db):
        data = client.get('/api/v1/mood/weekly-analysis', headers=auth_headers).get_json()['data']

    assert data['totalMoods'] == 3
    assert 'confidence' not in data
    assert data['insights'].startswith('Ditt humör har varit ganska neutralt den här veckan (5.0/10).')
    assert 'Your' not in data['insights'] and 'logs this week' not in data['insights']


def _svc(reply='Ett svar.'):
    svc = MagicMock()
    svc.openai_available = True
    svc._get_model_name.return_value = 'test-model'
    svc._rate_limit_error = type('RateLimit', (Exception,), {})
    svc.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=reply))],
    )
    return svc


def _system_prompt(svc):
    messages = svc.client.chat.completions.create.call_args.kwargs['messages']
    return next(m['content'] for m in messages if m['role'] == 'system')


def test_recommendations_have_no_confidence_and_no_psychologist():
    svc = _svc()
    result = InsightGenerator(svc).generate_personalized_recommendations([], 'lugn')
    assert result['ai_generated'] is True
    assert 'confidence' not in result
    assert 'psykolog' not in _system_prompt(svc).lower().replace('inte psykolog', '')


def test_weekly_insights_have_no_confidence_and_no_psychologist():
    for locale, word in (('sv', 'psykolog'), ('en', 'psychologist'), ('no', 'psykolog')):
        svc = _svc()
        result = InsightGenerator(svc).generate_weekly_insights({'moods': []}, locale)
        assert result['ai_generated'] is True
        assert 'confidence' not in result
        prompt = _system_prompt(svc).lower()
        assert f'erfaren {word}' not in prompt and f'experienced {word}' not in prompt
