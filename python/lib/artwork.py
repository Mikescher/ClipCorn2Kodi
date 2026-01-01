"""
Artwork/cover handling for jClipCorn Kodi addon.

Generates paths to cover images stored in the jClipCorn covers directory.
"""

import os
from typing import Optional


def get_cover_path(cover_id: int, covers_base_path: str) -> Optional[str]:
    """
    Generate the full path to a cover image.

    jClipCorn stores covers as cover_XXXXX.png where XXXXX is
    the zero-padded cover ID.

    Args:
        cover_id: The COVERID from the database
        covers_base_path: Base path to covers directory (from settings)

    Returns:
        Full path to cover file, or None if inputs are invalid
    """
    if cover_id is None or not covers_base_path:
        return None

    # jClipCorn format: cover_XXXXX.png (5 digits, zero-padded)
    filename = f'cover_{cover_id:05d}.png'

    # Handle different path formats
    covers_base = covers_base_path.rstrip('/\\')

    if covers_base.startswith('smb://') or covers_base.startswith('nfs://'):
        # Network path - use forward slash
        return f'{covers_base}/{filename}'
    else:
        # Local path - use os.path.join for platform compatibility
        return os.path.join(covers_base, filename)


def get_cover_path_from_db(db, cover_id: int, covers_base_path: str) -> Optional[str]:
    """
    Get cover path using the filename from the database.

    This method looks up the actual filename in the COVERS table
    instead of generating it from the ID.

    Args:
        db: JCCDatabase instance
        cover_id: The COVERID from the database
        covers_base_path: Base path to covers directory

    Returns:
        Full path to cover file, or None if not found
    """
    if cover_id is None or not covers_base_path:
        return None

    filename = db.get_cover_filename(cover_id)
    if not filename:
        return None

    covers_base = covers_base_path.rstrip('/\\')

    if covers_base.startswith('smb://') or covers_base.startswith('nfs://'):
        return f'{covers_base}/{filename}'
    else:
        return os.path.join(covers_base, filename)


def set_artwork_on_listitem(listitem, cover_path: Optional[str]) -> None:
    """
    Set artwork on a Kodi ListItem.

    Args:
        listitem: xbmcgui.ListItem instance
        cover_path: Path to cover image, or None
    """
    if not cover_path:
        return

    # Set as multiple art types since we only have covers
    listitem.setArt({
        'poster': cover_path,
        'thumb': cover_path,
        'icon': cover_path,
    })


def add_available_artwork(infotag, cover_path: Optional[str]) -> None:
    """
    Add available artwork to an InfoTagVideo.

    Used in getartwork action to provide artwork options.

    Args:
        infotag: ListItem.getVideoInfoTag() result
        cover_path: Path to cover image, or None
    """
    if not cover_path:
        return

    # Add as poster artwork type
    infotag.addAvailableArtwork(cover_path, 'poster')
