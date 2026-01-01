"""
jClipCorn Movie Metadata Scraper for Kodi

This scraper reads movie metadata from a jClipCorn SQLite database.
Matches movies by path suffix or title search.
"""

import sys
import os
import json
import urllib.parse

import xbmc
import xbmcgui
import xbmcplugin
import xbmcaddon

from pathlib import Path

# Add lib directory to path
ADDON = xbmcaddon.Addon()
ADDON_PATH = ADDON.getAddonInfo('path')
ADDON_ID = ADDON.getAddonInfo('id')
sys.path.insert(0, os.path.join(ADDON_PATH, 'python', 'lib'))

from database import JCCDatabase, MovieResult
from genres import decode_genres, fsk_to_mpaa
from artwork import get_cover_path, set_artwork_on_listitem, add_available_artwork


def log(msg, level=xbmc.LOGINFO):
    """Log a message with the addon prefix."""
    xbmc.log(f'[{ADDON_ID}] {msg}', level)


def get_params():
    """Parse plugin URL parameters."""
    params = {}
    if len(sys.argv) > 2 and sys.argv[2]:
        params = dict(urllib.parse.parse_qsl(sys.argv[2].lstrip('?')))
    return params


def get_settings(params):
    """Get addon settings."""
    path_settings = params.get('pathSettings', '{}')

    log(f'Path settings: {path_settings}', xbmc.LOGINFO)

    ps = json.loads(path_settings)

    database_path = ps['database_path'] if 'database_path' in ps else ''
    covers_path = Path(database_path).parent.parent / 'cover' if database_path else ''

    log(f'Database path: {database_path}', xbmc.LOGINFO)
    log(f'Covers path: {covers_path}', xbmc.LOGINFO)

    return {
        'database_path': database_path,
        'covers_path': str(covers_path),
    }


def get_database(params):
    """Create database connection from settings."""
    settings = get_settings(params)
    db_path = settings['database_path']
    if not db_path:
        log('Database path not configured!', xbmc.LOGWARNING)
        return None
    return JCCDatabase(db_path)


def extract_filename_from_params(params):
    """
    Try to extract the actual filename from Kodi params.

    Kodi may pass the filename in various ways depending on the action.
    """
    # Check pathSettings for movie path
    path_settings = params.get('pathSettings', '')
    if path_settings:
        try:
            ps = json.loads(path_settings)
            if 'file' in ps:
                return ps['file']
        except json.JSONDecodeError:
            pass

    # The title often contains the filename (without extension)
    title = params.get('title', '')
    return title


def handle_find(params, handle):
    """
    Search for movies by title (and optionally year).

    Called by Kodi when scanning library or manual search.
    """
    title = params.get('title', '')
    year_str = params.get('year', '')
    year = int(year_str) if year_str.isdigit() else None

    log(f'find: title="{title}", params="{params}"')

    settings = get_settings(params)
    db = get_database(params)

    if not db:
        log('Cannot search - database not configured', xbmc.LOGWARNING)
        xbmcplugin.endOfDirectory(handle)
        return

    try:
        # Try path-based matching first if we have a filename
        filename = extract_filename_from_params(params)
        if filename:
            movie = db.find_movie_by_path_suffix(filename)
            if movie:
                log(f'Found movie by path: {movie.name}')
                _add_movie_result(movie, settings, handle)
                return

        # Fall back to title search
        movies = db.search_movies_by_title(title, year=year, limit=10)
        log(f'Found {len(movies)} movies by title search')

        for movie in movies:
            _add_movie_result(movie, settings, handle)

    except Exception as e:
        log(f'Error searching movies: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def _add_movie_result(movie: MovieResult, settings: dict, handle: int):
    """Add a movie search result to the directory."""
    listitem = xbmcgui.ListItem(movie.name, offscreen=True)
    infotag = listitem.getVideoInfoTag()
    infotag.setTitle(movie.name)
    infotag.setYear(movie.year)

    # Set cover artwork
    cover_path = get_cover_path(movie.coverid, settings['covers_path'])
    set_artwork_on_listitem(listitem, cover_path)

    # URL passed to getdetails
    url = json.dumps({'id': movie.localid})

    xbmcplugin.addDirectoryItem(
        handle=handle,
        url=url,
        listitem=listitem,
        isFolder=True
    )


def handle_getdetails(params, handle):
    """
    Return full metadata for a selected movie.

    Called by Kodi after user selects a search result.
    """
    url = params.get('url', '{}')
    log(f'getdetails: url={url}')

    try:
        data = json.loads(url)
    except json.JSONDecodeError:
        log(f'Failed to parse URL: {url}', xbmc.LOGERROR)
        return

    movie_id = data.get('id')
    if not movie_id:
        log('No movie ID in URL', xbmc.LOGERROR)
        return

    settings = get_settings(params)
    db = get_database(params)

    if not db:
        return

    try:
        movie = db.get_movie_by_id(movie_id)
        if not movie:
            log(f'Movie not found: {movie_id}', xbmc.LOGWARNING)
            return

        listitem = xbmcgui.ListItem(offscreen=True)
        infotag = listitem.getVideoInfoTag()

        # Basic metadata
        infotag.setMediaType('movie')
        infotag.setTitle(movie.name)
        infotag.setYear(movie.year)
        infotag.setDuration(movie.length * 60)  # Convert minutes to seconds

        # Genres
        genres = decode_genres(movie.genre)
        if genres:
            infotag.setGenres(genres)

        # Rating (convert from num/denom to 0-10 scale)
        if movie.onlinescore_denom and movie.onlinescore_denom > 0:
            rating = (movie.onlinescore_num / movie.onlinescore_denom) * 10
            infotag.setRating(rating, votes=0, type='jclipcorn', isdefault=True)

        # Age rating
        infotag.setMpaa(fsk_to_mpaa(movie.fsk))

        # Collection/franchise
        if movie.zyklus:
            infotag.setSet(movie.zyklus)

        # Unique IDs
        infotag.setUniqueID(str(movie.localid), type='jclipcorn', isdefault=True)

        # Parse ONLINEREF for IMDB/TMDB IDs if present
        if movie.onlineref:
            _parse_online_refs(movie.onlineref, infotag)

        # Artwork
        cover_path = get_cover_path(movie.coverid, settings['covers_path'])
        set_artwork_on_listitem(listitem, cover_path)

        xbmcplugin.setResolvedUrl(handle, True, listitem)

    except Exception as e:
        log(f'Error getting movie details: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def _parse_online_refs(onlineref: str, infotag):
    """
    Parse ONLINEREF field for external IDs.

    The format may contain IMDB/TMDB references.
    """
    try:
        # ONLINEREF format varies - try to extract IDs
        if 'imdb.com' in onlineref.lower() or onlineref.startswith('tt'):
            # Extract IMDB ID
            import re
            match = re.search(r'(tt\d+)', onlineref)
            if match:
                infotag.setUniqueID(match.group(1), type='imdb')
        elif 'themoviedb.org' in onlineref.lower():
            import re
            match = re.search(r'/movie/(\d+)', onlineref)
            if match:
                infotag.setUniqueID(match.group(1), type='tmdb')
    except Exception:
        pass  # Ignore parsing errors


def handle_getartwork(params, handle):
    """
    Return available artwork for a movie.

    Called by Kodi to fetch poster/fanart images.
    """
    log(f'getartwork: params={params}')

    # Get movie ID from params
    movie_id = params.get('id')
    if not movie_id:
        # Try to get from URL
        url = params.get('url', '{}')
        try:
            data = json.loads(url)
            movie_id = data.get('id')
        except json.JSONDecodeError:
            pass

    if not movie_id:
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
        return

    settings = get_settings(params)
    db = get_database(params)

    if not db:
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
        return

    try:
        movie = db.get_movie_by_id(int(movie_id))
        if not movie:
            listitem = xbmcgui.ListItem(offscreen=True)
            xbmcplugin.setResolvedUrl(handle, True, listitem)
            return

        listitem = xbmcgui.ListItem(offscreen=True)
        infotag = listitem.getVideoInfoTag()

        cover_path = get_cover_path(movie.coverid, settings['covers_path'])
        if cover_path:
            add_available_artwork(infotag, cover_path)

        xbmcplugin.setResolvedUrl(handle, True, listitem)

    except Exception as e:
        log(f'Error getting artwork: {e}', xbmc.LOGERROR)
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
    finally:
        db.close()


def handle_nfourl(params, handle):
    """
    Parse NFO file for movie identification.

    Called by Kodi when an NFO file exists alongside the movie.
    """
    nfo = params.get('nfo', '')
    log(f'NfoUrl: nfo content length={len(nfo)}')

    # Look for jClipCorn ID or IMDB ID in NFO
    import re

    # Try to find jclipcorn ID
    match = re.search(r'<uniqueid[^>]*type=["\']jclipcorn["\'][^>]*>(\d+)</uniqueid>', nfo, re.I)
    if match:
        movie_id = match.group(1)
        listitem = xbmcgui.ListItem(offscreen=True)
        listitem.getVideoInfoTag().setUniqueID(movie_id, type='jclipcorn', isdefault=True)
        url = json.dumps({'id': int(movie_id)})
        xbmcplugin.addDirectoryItem(handle=handle, url=url, listitem=listitem, isFolder=True)
        return

    # Try to find IMDB ID
    match = re.search(r'(tt\d+)', nfo)
    if match:
        imdb_id = match.group(1)
        listitem = xbmcgui.ListItem(offscreen=True)
        listitem.getVideoInfoTag().setUniqueID(imdb_id, type='imdb')
        # We can't look up by IMDB ID directly, but Kodi might use it
        xbmcplugin.addDirectoryItem(handle=handle, url='{}', listitem=listitem, isFolder=True)


def run():
    """Main entry point - route to appropriate action handler."""
    handle = int(sys.argv[1])
    params = get_params()
    action = params.get('action', '')

    log(f'Movie scraper called: action={action}', xbmc.LOGINFO)
    log(f'Full params: {params}', xbmc.LOGINFO)

    if action == 'find':
        handle_find(params, handle)
    elif action == 'getdetails':
        handle_getdetails(params, handle)
    elif action == 'getartwork':
        handle_getartwork(params, handle)
    elif action == 'NfoUrl':
        handle_nfourl(params, handle)
    else:
        log(f'Unknown action: {action}', xbmc.LOGWARNING)

    xbmcplugin.endOfDirectory(handle)


if __name__ == '__main__':
    run()
