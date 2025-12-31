# CLAUDE.md - LLM Development Guide

This document provides context for LLMs (Claude, GPT, etc.) working on this codebase.

## Project Overview

This is a Kodi metadata provider addon (`metadata.jclipcorn`) that reads movie and TV show metadata from a jClipCorn SQLite database instead of online scrapers.

**Primary Use Case**: User has media files managed by jClipCorn (a Java application) and wants Kodi/LibreELEC to display the same metadata without re-scraping from online sources.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Kodi                                     │
│  ┌──────────────────┐    ┌──────────────────┐                   │
│  │ scraper_movies   │    │ scraper_tvshows  │                   │
│  │   (entry point)  │    │   (entry point)  │                   │
│  └────────┬─────────┘    └────────┬─────────┘                   │
│           │                       │                              │
│           └───────────┬───────────┘                              │
│                       ▼                                          │
│           ┌───────────────────────┐                              │
│           │   python/lib/         │                              │
│           │   ├── database.py     │◄───── SQLite queries         │
│           │   ├── genres.py       │◄───── Bitmask decoding       │
│           │   └── artwork.py      │◄───── Cover path gen         │
│           └───────────┬───────────┘                              │
└───────────────────────┼─────────────────────────────────────────┘
                        ▼
              ┌──────────────────┐
              │  ClipCornDB.db   │ (SQLite on NAS/local)
              │  covers/         │ (PNG files)
              └──────────────────┘
```

## Key Files and Their Purposes

### Entry Points (Called by Kodi)

- **`python/scraper_movies.py`**: Movie metadata scraper
  - Handles actions: `find`, `getdetails`, `getartwork`, `NfoUrl`
  - Entry function: `run()` routes to action handlers

- **`python/scraper_tvshows.py`**: TV show metadata scraper
  - Handles actions: `find`, `getdetails`, `getepisodelist`, `getepisodedetails`, `getartwork`, `NfoUrl`
  - Contains `extract_season_number()` for parsing season names

### Library Modules

- **`python/lib/database.py`**: SQLite access layer
  - `JCCDatabase` class with methods for each entity type
  - Dataclasses: `MovieResult`, `SeriesResult`, `SeasonResult`, `EpisodeResult`
  - Path matching via `find_movie_by_path_suffix()` and `find_episode_by_path_suffix()`
  - `strip_placeholder()` removes `<?[xxx]>` prefixes

- **`python/lib/genres.py`**: Genre handling
  - `GENRE_MAP`: hex ID to genre name mapping
  - `decode_genres()`: extracts up to 8 genres from 64-bit bitmask
  - `fsk_to_mpaa()`: German age rating to US MPAA conversion

- **`python/lib/artwork.py`**: Cover image handling
  - `get_cover_path()`: generates `cover_XXXXX.png` paths
  - `set_artwork_on_listitem()`: sets poster/thumb/icon on ListItem
  - Handles SMB/NFS network paths

### Configuration

- **`addon.xml`**: Kodi addon manifest with two extension points
- **`resources/settings.xml`**: Defines `database_path` and `covers_path` settings

## Kodi Scraper Protocol

Kodi calls scrapers via command-line with these patterns:

```
python scraper_movies.py <handle> ?action=find&title=<title>&year=<year>
python scraper_movies.py <handle> ?action=getdetails&url=<json>
python scraper_movies.py <handle> ?action=getartwork&id=<id>
python scraper_movies.py <handle> ?action=NfoUrl&nfo=<content>
```

**Response mechanism**: Scrapers use `xbmcplugin.addDirectoryItem()` for search results and `xbmcplugin.setResolvedUrl()` for final metadata.

### Action Flow (Movies)

1. `find`: Search by title/year → returns list of candidates
2. User selects one (or auto-select if single match)
3. `getdetails`: Return full metadata for selected ID
4. `getartwork`: Return available artwork URLs

### Action Flow (TV Shows)

1. `find`: Search series by title → returns candidates
2. `getdetails`: Return series metadata + episodeguide JSON
3. `getepisodelist`: Called with episodeguide → returns all episodes
4. `getepisodedetails`: Return individual episode metadata
5. `getartwork`: Return series/season artwork

## jClipCorn Database Schema

### MOVIES Table
```sql
LOCALID     INTEGER PRIMARY KEY
NAME        TEXT
MOVIEYEAR   INTEGER
LENGTH      INTEGER (minutes)
GENRE       INTEGER (bitmask, 8 bytes packed)
COVERID     INTEGER (FK to COVERS)
PARTS       TEXT (JSON array of file paths)
ONLINESCORE_NUM   INTEGER
ONLINESCORE_DENOM INTEGER
FSK         INTEGER (0-4)
ZYKLUS      TEXT (franchise name)
ZYKLUSNUMBER INTEGER
ONLINEREF   TEXT (may contain IMDB/TMDB URLs)
```

### SERIES / SEASONS / EPISODES
Similar structure - see `database.py` for exact columns.

### Path Format in Database

Paths use placeholder prefixes:
- `<?[mov]>Action/Movie.mkv` → movies
- `<?[ser]>Series/S01E01.avi` → series

The `strip_placeholder()` regex: `^<\?[^>]+\>`

## Common Modification Scenarios

### Adding a New Metadata Field

1. Add column to dataclass in `database.py`
2. Update SQL query to select it
3. Update `_row_to_*` method to populate it
4. Use it in scraper's `handle_getdetails()`
5. Call appropriate `infotag.set*()` method

### Supporting a New Path Format

Modify `JCCDatabase.strip_placeholder()` and path comparison logic in `find_*_by_path_suffix()` methods.

### Adding New Genre Mappings

Update `GENRE_MAP` in `genres.py`. Get hex IDs from jClipCorn's `CCGenre.java`.

### Debugging

1. Enable Kodi debug logging
2. Look for `[metadata.jclipcorn]` log lines
3. All scrapers use `log()` helper function
4. Test database queries directly:
   ```python
   python3 -c "
   from python.lib.database import JCCDatabase
   db = JCCDatabase('/path/to/ClipCornDB.db')
   print(db.search_movies_by_title('Matrix'))
   "
   ```

## Kodi API References

Key Kodi Python APIs used:

- `xbmcaddon.Addon()` - Access addon settings
- `xbmcgui.ListItem` - Create items for directory listings
- `xbmcplugin.addDirectoryItem()` - Add search result
- `xbmcplugin.setResolvedUrl()` - Return final metadata
- `xbmcplugin.endOfDirectory()` - Signal end of results
- `listitem.getVideoInfoTag()` - Access InfoTagVideo for metadata

### InfoTagVideo Methods Used

- `setTitle()`, `setYear()`, `setDuration()`
- `setGenres()`, `setRating()`, `setMpaa()`
- `setUniqueID()`, `setSet()` (for collections)
- `setMediaType()` - 'movie', 'tvshow', 'episode'
- `setSeason()`, `setEpisode()`, `setFirstAired()`
- `setEpisodeGuide()` - JSON string for episode fetching
- `addAvailableArtwork()` - For artwork action

## Testing Without Kodi

The library modules can be tested standalone:

```python
# Test database connection
from python.lib.database import JCCDatabase
db = JCCDatabase('/path/to/ClipCornDB.db')
movies = db.search_movies_by_title('Matrix')
print(movies)

# Test genre decoding
from python.lib.genres import decode_genres
print(decode_genres(0x130928))  # → ['Drama', 'Sci-Fi', 'Action']

# Syntax check all Python files
python3 -m py_compile python/**/*.py
```

## Known Limitations

1. **No write capability**: Read-only access to jClipCorn database
2. **No plot/description**: jClipCorn doesn't store plot summaries
3. **Single cover per item**: No fanart, only poster artwork
4. **No cast/crew**: jClipCorn doesn't track this metadata
5. **Rating is numeric only**: No individual review text

## Dependencies

- Python 3.x (Kodi's embedded interpreter)
- Standard library only: `sqlite3`, `json`, `re`, `os`, `sys`, `urllib.parse`, `dataclasses`, `typing`
- Kodi modules: `xbmc`, `xbmcgui`, `xbmcplugin`, `xbmcaddon`

## Code Style Notes

- Type hints used throughout
- Dataclasses for data transfer objects
- Consistent logging with addon prefix
- Try/except with `finally: db.close()` pattern
- Network paths (smb://, nfs://) handled explicitly
