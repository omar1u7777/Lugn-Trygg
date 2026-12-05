"""The sound library names its categories in Swedish.

Was: every category had a Swedish name except "Ambient", shown as is.
Now: it is called "Ljudlandskap"; the English name stays in name_en.
"""
from src.routes import audio_routes


def test_every_category_has_a_swedish_name():
    library = audio_routes.AUDIO_LIBRARY
    assert [c['id'] for c in library.values() if c['name'] == 'Ambient'] == []
    assert library['ambient']['name'] == 'Ljudlandskap'
