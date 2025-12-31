# metadata.jclipcorn

A Kodi metadata provider addon that reads movie and TV show metadata from an existing [jClipCorn](https://github.com/Mikescher/jClipCorn) SQLite database.

## Overview

This addon bridges jClipCorn (a Java-based media collection manager) with Kodi/LibreELEC. Instead of using online metadata scrapers like TMDB or TVDB, it reads metadata directly from your existing jClipCorn database, including:

- Movie/TV show titles and years
- Genres (decoded from jClipCorn's bitmask format)
- Ratings (converted from jClipCorn's numerator/denominator format)
- Age ratings (FSK to MPAA conversion)
- Cover artwork
- Collections/franchises
- Episode information with season/episode numbering

## Features

- **Dual scrapers**: Separate movie and TV show scrapers registered as Kodi extension points
- **Path suffix matching**: Matches media files to database entries by comparing file path suffixes, ignoring jClipCorn's `<?[xxx]>` placeholder prefixes
- **Title search fallback**: If path matching fails, falls back to fuzzy title search
- **NFO parsing**: Supports reading jClipCorn IDs from NFO files
- **Network path support**: Works with SMB (`smb://`) and NFS (`nfs://`) paths
- **Cover artwork**: Automatically resolves cover images from the jClipCorn covers directory

## Installation

### Method 1: Direct Copy

1. Copy the entire `metadata.jclipcorn` folder to your Kodi addons directory:
   ```bash
   # For LibreELEC via SSH:
   scp -r . root@libreelec:/storage/.kodi/addons/metadata.jclipcorn/

   # Or for a local Kodi installation:
   cp -r . ~/.kodi/addons/metadata.jclipcorn/
   ```

2. Restart Kodi or refresh the addon list

3. Enable the addon in Kodi:
   - Settings > Add-ons > My add-ons > Information providers
   - Enable "jClipCorn Database" for both Movies and TV Shows

### Method 2: ZIP Install

1. Create a ZIP file of the addon:
   ```bash
   zip -r metadata.jclipcorn.zip . -x ".git/*" -x "*.pyc" -x "__pycache__/*"
   ```

2. In Kodi: Settings > Add-ons > Install from zip file

## Configuration

After installation, configure the addon settings:

1. Go to: Settings > Add-ons > My add-ons > Information providers > Movies > jClipCorn Database > Configure
2. Set **Database File**: Full path to your `ClipCornDB.db` file
3. Set **Covers Directory**: Path to the `covers/` folder containing cover images

### Path Examples

| Location | Database Path | Covers Path |
|----------|---------------|-------------|
| SMB share | `smb://nas/media/ClipCornDB.db` | `smb://nas/media/covers/` |
| NFS mount | `nfs://nas/media/ClipCornDB.db` | `nfs://nas/media/covers/` |
| Local path | `/storage/media/ClipCornDB.db` | `/storage/media/covers/` |

## Usage

1. Add your media sources in Kodi if not already done
2. Set the content type for each source:
   - Navigate to the source > Set content
   - Choose "Movies" or "TV Shows"
   - Select "jClipCorn Database" as the information provider
3. Scan the library

The scraper will:
1. Try to match each file by its path suffix against database entries
2. Fall back to title search if path matching fails
3. Return metadata including artwork from your jClipCorn database

## Project Structure

```
metadata.jclipcorn/
├── addon.xml                 # Kodi addon manifest
├── LICENSE.txt               # GPL-2.0-or-later
├── python/
│   ├── scraper_movies.py     # Movie scraper entry point
│   ├── scraper_tvshows.py    # TV show scraper entry point
│   └── lib/
│       ├── __init__.py
│       ├── database.py       # SQLite access layer
│       ├── genres.py         # Genre bitmask decoder
│       └── artwork.py        # Cover path resolution
└── resources/
    ├── icon.png              # Addon icon (256x256)
    └── settings.xml          # Settings definition
```

## Technical Details

### Path Matching Strategy

jClipCorn stores file paths with placeholder prefixes like `<?[mov]>` for movies and `<?[ser]>` for series. These represent base path aliases. The addon:

1. Strips the `<?[xxx]>` prefix from database paths
2. Normalizes path separators (backslash to forward slash)
3. Compares path suffixes to find matches

Example:
- Database: `<?[mov]>Action/Die Hard (1988).mkv`
- Kodi sees: `/storage/movies/Action/Die Hard (1988).mkv`
- Match: suffixes align at `Action/Die Hard (1988).mkv`

### Genre Bitmask Decoding

jClipCorn stores genres as a 64-bit integer where each byte represents a genre ID. The addon extracts up to 8 genres and maps them to English names (Action, Comedy, Sci-Fi, etc.).

### Rating Conversion

- jClipCorn: `ONLINESCORE_NUM / ONLINESCORE_DENOM` (fractional)
- Kodi: 0-10 scale
- Conversion: `(num / denom) * 10`

### FSK to MPAA Mapping

| FSK | MPAA |
|-----|------|
| 0 | G |
| 6 | G |
| 12 | PG-13 |
| 16 | R |
| 18 | NC-17 |

### Season Number Extraction

Season names like "Staffel 01", "Season 2", or "S03" are parsed to extract the numeric season number using regex patterns.

## Database Schema Reference

The addon reads from these jClipCorn tables:

| Table | Key Columns |
|-------|-------------|
| MOVIES | LOCALID, NAME, MOVIEYEAR, LENGTH, GENRE, COVERID, PARTS (JSON), ONLINESCORE_*, FSK, ZYKLUS |
| SERIES | LOCALID, NAME, GENRE, COVERID, ONLINESCORE_*, FSK |
| SEASONS | LOCALID, SERIESID, NAME, SEASONYEAR, COVERID |
| EPISODES | LOCALID, SEASONID, EPISODE, NAME, LENGTH, PART1 |
| COVERS | ID, FILENAME |

## Troubleshooting

### Addon not finding movies/shows

1. Check Kodi log for `[metadata.jclipcorn]` messages
2. Verify database path is accessible from Kodi
3. Ensure file paths in database match your Kodi media paths (after stripping placeholders)

### Covers not showing

1. Verify covers directory path in settings
2. Check that cover files exist as `cover_XXXXX.png` (5-digit zero-padded ID)
3. For network paths, ensure Kodi can access the share

### Enable debug logging

In Kodi: Settings > System > Logging > Enable debug logging

Then check the Kodi log file for detailed scraper output.

## License

GPL-2.0-or-later

## Related Projects

- [jClipCorn](https://github.com/Mikescher/jClipCorn) - Java media collection manager
- [Kodi](https://kodi.tv/) - Media center software
- [LibreELEC](https://libreelec.tv/) - Lightweight OS for Kodi
