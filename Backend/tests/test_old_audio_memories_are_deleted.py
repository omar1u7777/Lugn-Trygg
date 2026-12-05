"""Old audio memories in the bucket root are deleted with the memory and the account.

Was: POST /memory/upload ran secure_filename over the whole path
"memories/<uid>/<time>.mp3", which turns the slashes into underscores, so
every recording it stored landed in the bucket root as
"memories_<uid>_<time>.mp3" (production holds such files). Erasing an account
looked only under "memories/<uid>/" and left them, and deleting one memory
only deleted files inside that folder, so it left them too.
Now: both also delete "memories_<uid>_..." (the uid followed by "_", so
another person whose uid starts the same is not touched), and new uploads
are stored under "memories/<uid>/".
"""
import io
from unittest.mock import MagicMock, Mock, patch

from src.routes import privacy_routes as pr
from src.routes.memory_routes import memory_files

OWNER = 'testuser1234567890ab'


def test_erasing_an_account_deletes_its_old_root_level_recordings():
    storage = MagicMock()
    old = Mock(name=f'memories_{OWNER}_20250319120843.mp3')
    storage.bucket.return_value.list_blobs.side_effect = (
        lambda prefix: [old] if prefix == f'memories_{OWNER}_' else []
    )

    with patch.object(pr, '_storage', return_value=storage):
        deleted = pr.delete_user_files(OWNER)

    assert old.delete.called
    assert deleted == 1


def test_deleting_an_old_memory_deletes_its_root_level_recording():
    files = memory_files({'file_path': f'memories_{OWNER}_20250319120843.mp3'}, OWNER)

    assert files == [f'memories_{OWNER}_20250319120843.mp3']


def test_another_persons_root_level_recording_is_never_named():
    files = memory_files({'file_path': f'memories_{OWNER}x_20250319120843.mp3'}, OWNER)

    assert files == []


def test_a_new_recording_is_stored_in_the_owners_folder(client, auth_csrf_headers, mock_db, mocker):
    mocker.patch('src.routes.memory_routes.audit_log')
    bucket = MagicMock()
    storage = MagicMock()
    storage.bucket.return_value = bucket
    bucket.blob.return_value.generate_signed_url.return_value = 'https://signed.example/x'
    mocker.patch('src.routes.memory_routes.storage', storage)

    response = client.post(
        '/api/v1/memory/upload',
        data={'audio': (io.BytesIO(b'ID3 audio'), 'note.mp3')},
        headers=auth_csrf_headers,
        content_type='multipart/form-data',
    )

    assert response.status_code in (200, 201), response.get_json()
    path = bucket.blob.call_args.args[0]
    assert path.startswith(f'memories/{OWNER}/') and path.endswith('.mp3'), path
