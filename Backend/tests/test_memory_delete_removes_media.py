"""Deleting a memory deletes its recording, photos and thumbnails.

Was: DELETE /memory/list/<id> removed only `file_path`, the field of the old
audio-only memories. Memories made on the journal page keep their files in
`media.audio` and `media.photos`, with a `<photo>_thumb.jpg` next to each
photo, so the document went and the person's recording and photos stayed in
storage.
Now: every file the memory names is deleted, with the photo thumbnails, and
only files in the owner's own folder.
"""
from unittest.mock import MagicMock

OWNER = 'testuser1234567890ab'
MEMORY_ID = f'{OWNER}_20261205120000'
FOLDER = f'memories/{OWNER}'


def _delete(client, headers, mock_db, mocker, memory):
    mocker.patch('src.routes.memory_routes.audit_log')
    snap = MagicMock(exists=True)
    snap.to_dict.return_value = {'user_id': OWNER, **memory}
    mock_db.collection('memories').document.return_value.get.return_value = snap

    deleted = []
    bucket = MagicMock()

    def blob(path):
        b = MagicMock()
        b.exists.return_value = True
        b.delete.side_effect = lambda: deleted.append(path)
        return b
    bucket.blob.side_effect = blob
    storage = MagicMock()
    storage.bucket.return_value = bucket
    mocker.patch('src.routes.memory_routes.storage', storage)

    response = client.delete(f'/api/v1/memory/list/{MEMORY_ID}', headers=headers)
    return response, deleted


def test_deleting_a_journal_memory_deletes_its_recording_photos_and_thumbnails(client, auth_csrf_headers, mock_db, mocker):
    response, deleted = _delete(client, auth_csrf_headers, mock_db, mocker, {'media': {
        'audio': f'{FOLDER}/memory_20261205120000.webm',
        'photos': [f'{FOLDER}/photo_20261205120000_ab12cd34.jpg', f'{FOLDER}/photo_20261205120001_ef56ab78.png'],
    }})

    assert response.status_code == 200
    assert sorted(deleted) == sorted([
        f'{FOLDER}/memory_20261205120000.webm',
        f'{FOLDER}/photo_20261205120000_ab12cd34.jpg',
        f'{FOLDER}/photo_20261205120000_ab12cd34_thumb.jpg',
        f'{FOLDER}/photo_20261205120001_ef56ab78.png',
        f'{FOLDER}/photo_20261205120001_ef56ab78_thumb.jpg',
    ])


def test_deleting_an_old_audio_memory_still_deletes_its_file(client, auth_csrf_headers, mock_db, mocker):
    response, deleted = _delete(client, auth_csrf_headers, mock_db, mocker, {'file_path': f'{FOLDER}/20250101120000.mp3'})

    assert response.status_code == 200
    assert deleted == [f'{FOLDER}/20250101120000.mp3']


def test_a_memory_never_deletes_files_outside_its_owners_folder(client, auth_csrf_headers, mock_db, mocker):
    response, deleted = _delete(client, auth_csrf_headers, mock_db, mocker, {'media': {
        'audio': 'memories/someoneelse1234567890/memory.webm',
        'photos': [f'{FOLDER}/../someoneelse1234567890/photo_1.jpg'],
    }})

    assert response.status_code == 200
    assert deleted == []
