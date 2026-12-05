"""Deleting a mood entry deletes its recording and is seen at once.

DELETE /mood/{id} removed the Firestore document and left the voice recording
the entry pointed at in the bucket. It also left the cached list alone, so the
entry the person had just deleted was still in their list until the cache
expired.
"""

from unittest.mock import MagicMock

import pytest

from tests.test_mood_routes import mock_firestore  # noqa: F401  (fixture)

URL = '/api/mood/abcdefghij1234567890'


@pytest.fixture
def delete(client, auth_csrf_headers, mock_auth_service, mock_firestore, mocker):  # noqa: F811
    mocker.patch('src.routes.mood_routes.db', mock_firestore)
    entry = mock_firestore.collection.return_value.document.return_value.collection.return_value.document.return_value
    blob = MagicMock()
    storage = mocker.patch('src.routes.mood_routes.firebase_storage')
    storage.bucket.return_value.blob.return_value = blob
    invalidate = mocker.patch('src.routes.mood_routes.invalidate_mood_cache')

    def run(fields):
        entry.get.return_value = MagicMock(exists=True, to_dict=lambda: fields)
        return client.delete(URL, headers=auth_csrf_headers), entry, storage, blob, invalidate
    return run


def test_the_recording_goes_with_the_entry(delete):
    path = 'users/testuser1234567890ab/voice/20261115_x.webm'

    response, entry, storage, blob, _ = delete({'score': 4, 'voice_path': path})

    assert response.status_code == 200
    storage.bucket.return_value.blob.assert_called_once_with(path)
    blob.delete.assert_called_once_with()
    entry.delete.assert_called_once_with()


def test_only_a_recording_in_the_users_own_folder_is_deleted(delete):
    _, entry, _, blob, _ = delete({'score': 4, 'voice_path': 'users/someone-else/voice/x.webm'})

    blob.delete.assert_not_called()
    entry.delete.assert_called_once_with()


def test_an_entry_is_kept_when_its_recording_cannot_be_deleted(delete, mocker):
    path = 'users/testuser1234567890ab/voice/20261115_x.webm'
    mocker.patch('src.routes.mood_routes.firebase_storage').bucket.side_effect = RuntimeError('bucket down')

    response, entry, *_ = delete({'score': 4, 'voice_path': path})

    assert response.status_code == 500
    entry.delete.assert_not_called()


def test_an_entry_without_a_recording_touches_no_storage(delete):
    response, _, storage, _, _ = delete({'score': 4})

    assert response.status_code == 200
    storage.bucket.assert_not_called()


def test_the_cached_list_is_dropped(delete):
    _, _, _, _, invalidate = delete({'score': 4})

    invalidate.assert_called_once_with('testuser1234567890ab')


def test_a_recording_that_is_already_gone_does_not_block_the_delete(delete, mocker):
    class NotFound(Exception):
        pass

    path = 'users/testuser1234567890ab/voice/20261115_x.webm'
    storage = mocker.patch('src.routes.mood_routes.firebase_storage')
    storage.bucket.return_value.blob.return_value.delete.side_effect = NotFound()

    response, entry, *_ = delete({'score': 4, 'voice_path': path})

    assert response.status_code == 200
    entry.delete.assert_called_once_with()
