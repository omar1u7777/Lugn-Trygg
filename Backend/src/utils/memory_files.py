"""The storage files a memory names."""
from __future__ import annotations


def memory_files(memory_data: dict, owner_id: str) -> list[str]:
    """Every storage file a memory names, inside its owner's folder only.

    Old audio memories keep one `file_path`. Journal memories keep
    `media.audio` and `media.photos`, and each photo has a
    `<photo>_thumb.jpg` beside it (multimedia_memory_routes).
    """
    if not owner_id:
        return []
    # Old audio memories were stored in the bucket root as
    # "memories_<uid>_<time>.mp3" (see upload_memory).
    owned = (f"memories/{owner_id}/", f"memories_{owner_id}_")
    media = memory_data.get("media") or {}
    photos = [p for p in (media.get("photos") or []) if isinstance(p, str)]
    named = [memory_data.get("file_path"), media.get("audio"), *photos]
    named += [f"{p.rsplit('.', 1)[0]}_thumb.jpg" for p in photos]
    return [
        p for p in named
        if isinstance(p, str) and p.startswith(owned) and '..' not in p and '\\' not in p
    ]
