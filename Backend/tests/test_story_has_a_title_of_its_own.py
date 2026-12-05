"""A generated story comes with a title, a text and a length, as separate fields.

The model was asked for a story as free text, so the app guessed the title
from the first line: a "### Rubrik", or the whole first sentence, which then
opened the text as well. The model is now asked for JSON with a title, the
story and its length in minutes; a reply that is not JSON is still used, with
a heading line taken out as its title. The title is stored and sent with the
story and in the history.
"""

from unittest.mock import MagicMock

import pytest

from src.services.ai.story_generator import parse_story_response


def test_a_json_reply_gives_title_story_and_minutes():
    reply = '{"title": "Fyren i dimman", "story": "Det var en gång en fyr.", "durationMinutes": 4}'

    assert parse_story_response(reply) == {
        'title': 'Fyren i dimman', 'story': 'Det var en gång en fyr.', 'durationMinutes': 4}


def test_markdown_is_taken_out_of_title_and_story():
    reply = '{"title": "**Fyren**", "story": "### Fyren\\n\\n**Fyren** lyste.", "durationMinutes": 3}'

    parsed = parse_story_response(reply)

    assert parsed['title'] == 'Fyren'
    assert parsed['story'] == 'Fyren lyste.'


def test_a_reply_that_is_not_json_still_gives_a_title_not_repeated_in_the_text():
    parsed = parse_story_response('### Vandraren\n\nVandraren gick genom skogen. Det var tyst.')

    assert parsed['title'] == 'Vandraren'
    assert parsed['story'] == 'Vandraren gick genom skogen. Det var tyst.'
    assert parsed['durationMinutes'] >= 1


@pytest.mark.parametrize('minutes', [0, -2, 'fem', None, 90])
def test_a_length_that_makes_no_sense_is_worked_out_from_the_text(minutes):
    reply = '{"title": "T", "story": "' + 'ord ' * 260 + '", "durationMinutes": ' + \
        ('null' if minutes is None else f'"{minutes}"' if isinstance(minutes, str) else str(minutes)) + '}'

    assert parse_story_response(reply)['durationMinutes'] == 2


def test_the_model_is_asked_for_json(mocker):
    from src.services.ai.story_generator import StoryGenerator

    svc = MagicMock()
    svc.openai_available = True
    svc._analyze_mood_for_story.return_value = {
        'avg_sentiment': 6, 'dominant_emotions': ['lugn'], 'pattern_description': 'stabilt', 'dominant_mood': 'calm'}
    svc.client.chat.completions.create.return_value.choices = [
        MagicMock(message=MagicMock(content='{"title": "Stigen", "story": "Stigen ledde uppåt.", "durationMinutes": 3}'))]

    result = StoryGenerator(svc).generate_personalized_therapeutic_story([], None, 'sv')

    kwargs = svc.client.chat.completions.create.call_args.kwargs
    assert kwargs['response_format'] == {'type': 'json_object'}
    assert 'erfaren terapeut' not in kwargs['messages'][0]['content']
    assert (result['title'], result['story'], result['duration_minutes']) == ('Stigen', 'Stigen ledde uppåt.', 3)


def test_the_route_stores_and_sends_the_title(client, auth_csrf_headers, mocker):
    db = MagicMock()
    mocker.patch('src.routes.ai_routes._get_db', return_value=db)
    mocker.patch('src.routes.ai_routes._check_premium_access', return_value=None)
    ai = mocker.patch('src.services.ai_service.ai_services')
    ai.generate_personalized_therapeutic_story.return_value = {
        'title': 'Stigen', 'story': 'Stigen ledde uppåt.', 'duration_minutes': 3,
        'ai_generated': True, 'mood_summary': {'dominant_mood': 'calm'}}

    response = client.post('/api/v1/ai/story', json={'user_id': 'testuser1234567890ab', 'locale': 'sv'},
                           headers=auth_csrf_headers)

    data = response.get_json()['data']
    assert (data['title'], data['durationMinutes']) == ('Stigen', 3)
    stored = db.collection.return_value.document.return_value.collection.return_value.document.return_value.set.call_args.args[0]
    assert (stored['title'], stored['duration_minutes']) == ('Stigen', 3)
