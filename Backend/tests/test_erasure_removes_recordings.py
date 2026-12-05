"""Erasing an account removes its voice recordings too.

purge_user_data deleted every Firestore collection that holds a person's data
and left their files in the storage bucket: the recordings under
users/{uid}/voice/ outlived the account they belonged to. The files now go
first, before any document, so a failure leaves the account whole and queued
for the next run instead of half erased with nothing left to find it by.
"""

from unittest.mock import MagicMock, Mock, patch

import pytest

from src.routes import privacy_routes as pr

USER_ID = 'user-abcdef123456'


def _storage(*names):
    blobs = [Mock(name=name) for name in names]
    storage = MagicMock()
    storage.bucket.return_value.list_blobs.return_value = blobs
    return storage, blobs


def test_every_file_under_the_users_folder_is_deleted():
    storage, blobs = _storage('users/u/voice/a.webm', 'users/u/voice/b.webm')

    with patch.object(pr, '_storage', return_value=storage):
        pr.delete_user_files(USER_ID)

    prefixes = [call.kwargs['prefix'] for call in storage.bucket.return_value.list_blobs.call_args_list]
    assert f'users/{USER_ID}/' in prefixes
    for blob in blobs:
        assert blob.delete.called


def test_the_folder_is_matched_whole_so_another_users_files_are_not_touched():
    storage, _ = _storage()

    with patch.object(pr, '_storage', return_value=storage):
        pr.delete_user_files('user-1')

    # 'users/user-1' without the slash would also match users/user-10/...;
    # the old root-level recordings end the uid with '_' for the same reason.
    for call in storage.bucket.return_value.list_blobs.call_args_list:
        assert call.kwargs['prefix'].endswith(('user-1/', 'user-1_'))


def test_a_purge_deletes_the_files_before_any_document():
    db = MagicMock()
    db.collection.side_effect = AssertionError('a document was touched before the files were gone')

    with patch.object(pr, 'db', db), patch.object(pr, 'delete_user_files', side_effect=RuntimeError('bucket down')):
        with pytest.raises(RuntimeError, match='bucket down'):
            pr.purge_user_data(USER_ID)
