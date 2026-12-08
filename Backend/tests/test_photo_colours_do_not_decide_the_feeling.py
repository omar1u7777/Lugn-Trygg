"""A memory's feeling comes from what the person wrote, not from photo colours.

Was: each photo got an "emotion" guessed from its colours and faces (warm
tones -> joy, cool -> calm), and it was added to the memory's emotions with
weight 0.5. Text emotions are confidences below 1, so a sad memory with a
warm photo was shown as "Glädje", and a photo-only memory got a feeling
nobody expressed.
Now: photos keep their caption and tags, but only the person's own words
decide the memory's feeling; without words it is neutral.
"""
from types import SimpleNamespace
from unittest.mock import patch

from src.routes import multimedia_memory_routes as mm

WARM_PHOTO = {'analysis': {'emotion': 'joy', 'caption': 'Glädje fångad på bild', 'tags': ['joy']}}


def _analyse(content, photos):
    text = SimpleNamespace(emotions={'sadness': 0.4}, themes=['loss'], sentiment_score=-0.6,
                           significance_score=0.8)
    service = SimpleNamespace(analyze_text_memory=lambda _content: text)
    with patch.object(mm, 'get_memory_analysis_service', return_value=service):
        return mm._analyze_multimodal_memory(content, None, photos)


def test_a_sad_memory_with_a_warm_photo_stays_sad():
    result = _analyse('Begravningen idag. Allt kändes tungt.', [WARM_PHOTO])

    assert result['primary_emotion'] == 'sadness'
    assert result['emotions'] == {'sadness': 0.4}


def test_a_photo_only_memory_is_neutral():
    result = _analyse('', [WARM_PHOTO])

    assert result['primary_emotion'] == 'neutral'
    assert result['emotions'] == {}


def test_the_photo_caption_is_still_kept():
    result = _analyse('', [WARM_PHOTO])

    assert result['photo_insights'] == [WARM_PHOTO['analysis']]
