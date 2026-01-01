"""
jClipCorn TV Show Metadata Scraper for Kodi

This scraper reads TV show metadata from a jClipCorn SQLite database.
Matches series/episodes by path suffix or title search.
"""

import sys
import os
import json
import re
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

from database import JCCDatabase, SeriesResult, SeasonResult, EpisodeResult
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


def get_settings():
    """Get addon settings."""
    database_path = ADDON.getSettingString('database_path')
    covers_path = Path(database_path).parent.parent / 'cover' if database_path else ''
    
    return {
        'database_path': database_path,
        'covers_path': str(covers_path),
    }


def get_database():
    """Create database connection from settings."""
    settings = get_settings()
    db_path = settings['database_path']
    if not db_path:
        log('Database path not configured!', xbmc.LOGWARNING)
        return None
    return JCCDatabase(db_path)


def extract_season_number(season_name: str) -> int:
    """
    Extract season number from season name.

    Examples:
        "Staffel 01" -> 1
        "Season 2" -> 2
        "01 - Adventures" -> 1
        "S03" -> 3
    """
    if not season_name:
        return 1

    # Try to find a number at the start or after common prefixes
    patterns = [
        r'^Staffel\s*(\d+)',  # German: "Staffel 01"
        r'^Season\s*(\d+)',   # English: "Season 2"
        r'^S(\d+)',           # Short: "S03"
        r'^(\d+)\s*[-:]',     # Number prefix: "01 - Adventures"
        r'^(\d+)$',           # Just a number
        r'(\d+)',             # Any number (fallback)
    ]

    for pattern in patterns:
        match = re.search(pattern, season_name, re.IGNORECASE)
        if match:
            return int(match.group(1))

    return 1  # Default to season 1


def handle_find(params, handle):
    """
    Search for TV series by title.

    Called by Kodi when scanning library or manual search.
    """
    title = params.get('title', '')
    year = params.get('year', '')

    log(f'find: title="{title}", year="{year}"')

    settings = get_settings()
    db = get_database()

    if not db:
        log('Cannot search - database not configured', xbmc.LOGWARNING)
        return

    try:
        # Search for series by title
        series_list = db.search_series_by_title(title, limit=10)
        log(f'Found {len(series_list)} series by title search')

        for series in series_list:
            _add_series_result(series, settings, handle)

    except Exception as e:
        log(f'Error searching series: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def _add_series_result(series: SeriesResult, settings: dict, handle: int):
    """Add a series search result to the directory."""
    listitem = xbmcgui.ListItem(series.name, offscreen=True)
    infotag = listitem.getVideoInfoTag()
    infotag.setTitle(series.name)
    infotag.setMediaType('tvshow')

    # Set cover artwork
    cover_path = get_cover_path(series.coverid, settings['covers_path'])
    set_artwork_on_listitem(listitem, cover_path)

    # URL passed to getdetails
    url = json.dumps({'id': series.localid})

    xbmcplugin.addDirectoryItem(
        handle=handle,
        url=url,
        listitem=listitem,
        isFolder=True
    )


def handle_getdetails(params, handle):
    """
    Return full metadata for a selected TV series.

    Sets episodeguide for Kodi to fetch episodes.
    """
    url = params.get('url', '{}')
    log(f'getdetails: url={url}')

    try:
        data = json.loads(url)
    except json.JSONDecodeError:
        log(f'Failed to parse URL: {url}', xbmc.LOGERROR)
        return

    series_id = data.get('id')
    if not series_id:
        log('No series ID in URL', xbmc.LOGERROR)
        return

    settings = get_settings()
    db = get_database()

    if not db:
        return

    try:
        series = db.get_series_by_id(series_id)
        if not series:
            log(f'Series not found: {series_id}', xbmc.LOGWARNING)
            return

        listitem = xbmcgui.ListItem(offscreen=True)
        infotag = listitem.getVideoInfoTag()

        # Basic metadata
        infotag.setMediaType('tvshow')
        infotag.setTitle(series.name)

        # Genres
        genres = decode_genres(series.genre)
        if genres:
            infotag.setGenres(genres)

        # Rating
        if series.onlinescore_denom and series.onlinescore_denom > 0:
            rating = (series.onlinescore_num / series.onlinescore_denom) * 10
            infotag.setRating(rating, votes=0, type='jclipcorn', isdefault=True)

        # Age rating
        infotag.setMpaa(fsk_to_mpaa(series.fsk))

        # Unique IDs
        infotag.setUniqueID(str(series.localid), type='jclipcorn', isdefault=True)

        # Set episodeguide - this JSON is passed to getepisodelist
        episodeguide = json.dumps({'series_id': series.localid})
        infotag.setEpisodeGuide(episodeguide)

        # Artwork
        cover_path = get_cover_path(series.coverid, settings['covers_path'])
        set_artwork_on_listitem(listitem, cover_path)

        xbmcplugin.setResolvedUrl(handle, True, listitem)

    except Exception as e:
        log(f'Error getting series details: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def handle_getepisodelist(params, handle):
    """
    Return all episodes for a series.

    Called by Kodi after getting series details.
    """
    url = params.get('url', '{}')
    log(f'getepisodelist: url={url}')

    try:
        data = json.loads(url)
    except json.JSONDecodeError:
        log(f'Failed to parse episodeguide: {url}', xbmc.LOGERROR)
        return

    series_id = data.get('series_id')
    if not series_id:
        log('No series_id in episodeguide', xbmc.LOGERROR)
        return

    settings = get_settings()
    db = get_database()

    if not db:
        return

    try:
        episodes = db.get_all_episodes_for_series(series_id)
        log(f'Found {len(episodes)} episodes for series {series_id}')

        for ep in episodes:
            listitem = xbmcgui.ListItem(offscreen=True)
            infotag = listitem.getVideoInfoTag()

            infotag.setTitle(ep['name'])
            infotag.setMediaType('episode')

            # Extract season number from season name
            season_num = extract_season_number(ep['season_name'])
            infotag.setSeason(season_num)
            infotag.setEpisode(ep['episode'])

            # Set first aired date from season year if available
            if ep['season_year']:
                infotag.setFirstAired(f"{ep['season_year']}-01-01")

            # Duration
            if ep['length']:
                infotag.setDuration(ep['length'] * 60)

            # URL for getepisodedetails
            ep_url = json.dumps({
                'episode_id': ep['localid'],
                'season': season_num,
                'episode': ep['episode']
            })

            xbmcplugin.addDirectoryItem(
                handle=handle,
                url=ep_url,
                listitem=listitem,
                isFolder=False
            )

    except Exception as e:
        log(f'Error getting episode list: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def handle_getepisodedetails(params, handle):
    """
    Return full metadata for a specific episode.
    """
    url = params.get('url', '{}')
    log(f'getepisodedetails: url={url}')

    try:
        data = json.loads(url)
    except json.JSONDecodeError:
        log(f'Failed to parse episode URL: {url}', xbmc.LOGERROR)
        return

    episode_id = data.get('episode_id')
    if not episode_id:
        log('No episode_id in URL', xbmc.LOGERROR)
        return

    db = get_database()

    if not db:
        return

    try:
        episode = db.get_episode_by_id(episode_id)
        if not episode:
            log(f'Episode not found: {episode_id}', xbmc.LOGWARNING)
            return

        listitem = xbmcgui.ListItem(offscreen=True)
        infotag = listitem.getVideoInfoTag()

        infotag.setMediaType('episode')
        infotag.setTitle(episode.name)

        # Use season/episode from URL data (already extracted)
        infotag.setSeason(data.get('season', 1))
        infotag.setEpisode(data.get('episode', episode.episode))

        # Duration
        if episode.length:
            infotag.setDuration(episode.length * 60)

        # Unique ID
        infotag.setUniqueID(str(episode.localid), type='jclipcorn', isdefault=True)

        xbmcplugin.setResolvedUrl(handle, True, listitem)

    except Exception as e:
        log(f'Error getting episode details: {e}', xbmc.LOGERROR)
    finally:
        db.close()


def handle_getartwork(params, handle):
    """
    Return available artwork for a series.
    """
    log(f'getartwork: params={params}')

    # Get series ID from params
    series_id = params.get('id')
    if not series_id:
        url = params.get('url', '{}')
        try:
            data = json.loads(url)
            series_id = data.get('id') or data.get('series_id')
        except json.JSONDecodeError:
            pass

    if not series_id:
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
        return

    settings = get_settings()
    db = get_database()

    if not db:
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
        return

    try:
        series = db.get_series_by_id(int(series_id))
        if not series:
            listitem = xbmcgui.ListItem(offscreen=True)
            xbmcplugin.setResolvedUrl(handle, True, listitem)
            return

        listitem = xbmcgui.ListItem(offscreen=True)
        infotag = listitem.getVideoInfoTag()

        # Add series cover
        cover_path = get_cover_path(series.coverid, settings['covers_path'])
        if cover_path:
            add_available_artwork(infotag, cover_path)

        # Also add season covers
        seasons = db.get_seasons_for_series(int(series_id))
        for season in seasons:
            if season.coverid:
                season_cover = get_cover_path(season.coverid, settings['covers_path'])
                if season_cover:
                    season_num = extract_season_number(season.name)
                    infotag.addAvailableArtwork(season_cover, 'poster', season=season_num)

        xbmcplugin.setResolvedUrl(handle, True, listitem)

    except Exception as e:
        log(f'Error getting series artwork: {e}', xbmc.LOGERROR)
        listitem = xbmcgui.ListItem(offscreen=True)
        xbmcplugin.setResolvedUrl(handle, True, listitem)
    finally:
        db.close()


def handle_nfourl(params, handle):
    """
    Parse NFO file for series identification.
    """
    nfo = params.get('nfo', '')
    log(f'NfoUrl: nfo content length={len(nfo)}')

    # Try to find jclipcorn ID
    match = re.search(r'<uniqueid[^>]*type=["\']jclipcorn["\'][^>]*>(\d+)</uniqueid>', nfo, re.I)
    if match:
        series_id = match.group(1)
        listitem = xbmcgui.ListItem(offscreen=True)
        listitem.getVideoInfoTag().setUniqueID(series_id, type='jclipcorn', isdefault=True)
        url = json.dumps({'id': int(series_id)})
        xbmcplugin.addDirectoryItem(handle=handle, url=url, listitem=listitem, isFolder=True)
        return

    # Try to find TVDB ID
    match = re.search(r'<uniqueid[^>]*type=["\']tvdb["\'][^>]*>(\d+)</uniqueid>', nfo, re.I)
    if match:
        tvdb_id = match.group(1)
        listitem = xbmcgui.ListItem(offscreen=True)
        listitem.getVideoInfoTag().setUniqueID(tvdb_id, type='tvdb')
        xbmcplugin.addDirectoryItem(handle=handle, url='{}', listitem=listitem, isFolder=True)


def run():
    """Main entry point - route to appropriate action handler."""
    handle = int(sys.argv[1])
    params = get_params()
    action = params.get('action', '')

    log(f'TV scraper called: action={action}', xbmc.LOGDEBUG)
    log(f'Full params: {params}', xbmc.LOGDEBUG)

    if action == 'find':
        handle_find(params, handle)
    elif action == 'getdetails':
        handle_getdetails(params, handle)
    elif action == 'getepisodelist':
        handle_getepisodelist(params, handle)
    elif action == 'getepisodedetails':
        handle_getepisodedetails(params, handle)
    elif action == 'getartwork':
        handle_getartwork(params, handle)
    elif action == 'NfoUrl':
        handle_nfourl(params, handle)
    else:
        log(f'Unknown action: {action}', xbmc.LOGWARNING)

    xbmcplugin.endOfDirectory(handle)


if __name__ == '__main__':
    run()
