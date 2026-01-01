"""
SQLite database access layer for jClipCorn database.

Provides methods to query movies, series, seasons, episodes, and covers
from a ClipCornDB.db database file.
"""

import sqlite3
import json
import re
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass, field


@dataclass
class MovieResult:
    """Movie data from the MOVIES table."""
    localid: int
    name: str
    year: int
    length: int  # in minutes
    genre: int  # bitmask
    coverid: int
    parts: List[str] = field(default_factory=list)
    onlinescore_num: int = 0
    onlinescore_denom: int = 0
    fsk: int = 0
    zyklus: str = ''  # franchise/collection name
    zyklusnumber: int = -1
    onlineref: str = ''


@dataclass
class SeriesResult:
    """Series data from the SERIES table."""
    localid: int
    name: str
    genre: int
    coverid: int
    onlinescore_num: int = 0
    onlinescore_denom: int = 0
    fsk: int = 0


@dataclass
class SeasonResult:
    """Season data from the SEASONS table."""
    localid: int
    seriesid: int
    name: str
    year: int
    coverid: int


@dataclass
class EpisodeResult:
    """Episode data from the EPISODES table."""
    localid: int
    seasonid: int
    episode: int  # episode number within season
    name: str
    length: int  # in minutes
    part1: str  # file path


# Regex to strip placeholder prefix like <?[mov]> or <?[ser]>
PLACEHOLDER_PATTERN = re.compile(r'^<\?[^>]+\>')


class JCCDatabase:
    """Interface to the jClipCorn SQLite database."""

    def __init__(self, db_path: str):
        """
        Initialize database connection.

        Args:
            db_path: Path to ClipCornDB.db file (local or network path)
        """
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def _get_connection(self) -> sqlite3.Connection:
        """Get or create database connection."""
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self):
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    @staticmethod
    def strip_placeholder(path: str) -> str:
        """
        Remove placeholder prefix from a path.

        Examples:
            '<?[mov]>Action/Movie.mkv' -> 'Action/Movie.mkv'
            '<?[ser]>Series/S01E01.avi' -> 'Series/S01E01.avi'
        """
        if not path:
            return ''
        return PLACEHOLDER_PATTERN.sub('', path)

    # ========== MOVIE QUERIES ==========

    def search_movies_by_title(self, title: str, year: Optional[int] = None,
                               limit: int = 20) -> List[MovieResult]:
        """
        Search movies by title using fuzzy matching.

        Args:
            title: Title to search for (partial match)
            year: Optional year filter
            limit: Maximum results to return

        Returns:
            List of matching MovieResult objects
        """
        conn = self._get_connection()

        query = """
            SELECT LOCALID, NAME, MOVIEYEAR, LENGTH, GENRE, COVERID, PARTS,
                   ONLINESCORE_NUM, ONLINESCORE_DENOM, FSK, ZYKLUS, ZYKLUSNUMBER, ONLINEREF
            FROM MOVIES
            WHERE NAME LIKE ?
        """
        params: List[Any] = [f'%{title}%']

        if year:
            query += " AND MOVIEYEAR = ?"
            params.append(year)

        query += " ORDER BY NAME LIMIT ?"
        params.append(limit)

        cursor = conn.execute(query, params)
        return [self._row_to_movie(row) for row in cursor.fetchall()]

    def get_movie_by_id(self, localid: int) -> Optional[MovieResult]:
        """Get a specific movie by its LOCALID."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, NAME, MOVIEYEAR, LENGTH, GENRE, COVERID, PARTS,
                   ONLINESCORE_NUM, ONLINESCORE_DENOM, FSK, ZYKLUS, ZYKLUSNUMBER, ONLINEREF
            FROM MOVIES WHERE LOCALID = ?
        """, [localid])
        row = cursor.fetchone()
        return self._row_to_movie(row) if row else None

    def find_movie_by_path_suffix(self, path_suffix: str) -> Optional[MovieResult]:
        """
        Find a movie where any PARTS entry ends with the given path suffix.

        This is the primary matching strategy - it ignores placeholder prefixes
        and matches by comparing the end of the path.

        Args:
            path_suffix: The file path to match against (e.g., 'Action/Movie.mkv')

        Returns:
            Matching MovieResult or None
        """
        conn = self._get_connection()

        # Normalize the search path
        search_path = path_suffix.replace('\\', '/').strip('/')

        cursor = conn.execute("""
            SELECT LOCALID, NAME, MOVIEYEAR, LENGTH, GENRE, COVERID, PARTS,
                   ONLINESCORE_NUM, ONLINESCORE_DENOM, FSK, ZYKLUS, ZYKLUSNUMBER, ONLINEREF
            FROM MOVIES
        """)

        for row in cursor:
            movie = self._row_to_movie(row)
            for part in movie.parts:
                # Strip placeholder and normalize
                clean_path = self.strip_placeholder(part).replace('\\', '/').strip('/')

                # Check if paths match as suffix
                if (search_path.endswith(clean_path) or
                    clean_path.endswith(search_path) or
                    search_path == clean_path):
                    return movie

        return None

    def _row_to_movie(self, row: sqlite3.Row) -> MovieResult:
        """Convert a database row to a MovieResult."""
        parts = []
        if row['PARTS']:
            try:
                parts = json.loads(row['PARTS'])
                if not isinstance(parts, list):
                    parts = []
            except json.JSONDecodeError:
                parts = []

        return MovieResult(
            localid=row['LOCALID'],
            name=row['NAME'] or '',
            year=row['MOVIEYEAR'] or 0,
            length=row['LENGTH'] or 0,
            genre=row['GENRE'] or 0,
            coverid=row['COVERID'] or 0,
            parts=parts,
            onlinescore_num=row['ONLINESCORE_NUM'] or 0,
            onlinescore_denom=row['ONLINESCORE_DENOM'] or 0,
            fsk=row['FSK'] or 0,
            zyklus=row['ZYKLUS'] or '',
            zyklusnumber=row['ZYKLUSNUMBER'] if row['ZYKLUSNUMBER'] is not None else -1,
            onlineref=row['ONLINEREF'] or ''
        )

    # ========== SERIES QUERIES ==========

    def search_series_by_title(self, title: str, limit: int = 20) -> List[SeriesResult]:
        """Search TV series by title."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, NAME, GENRE, COVERID, ONLINESCORE_NUM, ONLINESCORE_DENOM, FSK
            FROM SERIES
            WHERE NAME LIKE ?
            ORDER BY NAME LIMIT ?
        """, [f'%{title}%', limit])
        return [self._row_to_series(row) for row in cursor.fetchall()]

    def get_series_by_id(self, localid: int) -> Optional[SeriesResult]:
        """Get series by LOCALID."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, NAME, GENRE, COVERID, ONLINESCORE_NUM, ONLINESCORE_DENOM, FSK
            FROM SERIES WHERE LOCALID = ?
        """, [localid])
        row = cursor.fetchone()
        return self._row_to_series(row) if row else None

    def _row_to_series(self, row: sqlite3.Row) -> SeriesResult:
        """Convert a database row to a SeriesResult."""
        return SeriesResult(
            localid=row['LOCALID'],
            name=row['NAME'] or '',
            genre=row['GENRE'] or 0,
            coverid=row['COVERID'] or 0,
            onlinescore_num=row['ONLINESCORE_NUM'] or 0,
            onlinescore_denom=row['ONLINESCORE_DENOM'] or 0,
            fsk=row['FSK'] or 0
        )

    # ========== SEASON QUERIES ==========

    def get_seasons_for_series(self, series_id: int) -> List[SeasonResult]:
        """Get all seasons for a series, ordered by name."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, SERIESID, NAME, SEASONYEAR, COVERID
            FROM SEASONS
            WHERE SERIESID = ?
            ORDER BY NAME
        """, [series_id])
        return [self._row_to_season(row) for row in cursor.fetchall()]

    def _row_to_season(self, row: sqlite3.Row) -> SeasonResult:
        """Convert a database row to a SeasonResult."""
        return SeasonResult(
            localid=row['LOCALID'],
            seriesid=row['SERIESID'],
            name=row['NAME'] or '',
            year=row['SEASONYEAR'] or 0,
            coverid=row['COVERID'] or 0
        )

    # ========== EPISODE QUERIES ==========

    def get_episodes_for_season(self, season_id: int) -> List[EpisodeResult]:
        """Get all episodes for a season, ordered by episode number."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, SEASONID, EPISODE, NAME, LENGTH, PART1
            FROM EPISODES
            WHERE SEASONID = ?
            ORDER BY EPISODE
        """, [season_id])
        return [self._row_to_episode(row) for row in cursor.fetchall()]

    def get_all_episodes_for_series(self, series_id: int) -> List[Dict[str, Any]]:
        """
        Get all episodes across all seasons for a series.

        Returns episode data with season information included.
        """
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT e.LOCALID, e.SEASONID, e.EPISODE, e.NAME, e.LENGTH, e.PART1,
                   s.NAME as SEASON_NAME, s.SEASONYEAR, s.LOCALID as SEASON_LOCALID
            FROM EPISODES e
            JOIN SEASONS s ON e.SEASONID = s.LOCALID
            WHERE s.SERIESID = ?
            ORDER BY s.NAME, e.EPISODE
        """, [series_id])

        results = []
        for row in cursor.fetchall():
            results.append({
                'localid': row['LOCALID'],
                'seasonid': row['SEASONID'],
                'episode': row['EPISODE'],
                'name': row['NAME'] or '',
                'length': row['LENGTH'] or 0,
                'part1': row['PART1'] or '',
                'season_name': row['SEASON_NAME'] or '',
                'season_year': row['SEASONYEAR'] or 0,
                'season_localid': row['SEASON_LOCALID']
            })
        return results

    def get_episode_by_id(self, localid: int) -> Optional[EpisodeResult]:
        """Get a specific episode by LOCALID."""
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT LOCALID, SEASONID, EPISODE, NAME, LENGTH, PART1
            FROM EPISODES WHERE LOCALID = ?
        """, [localid])
        row = cursor.fetchone()
        return self._row_to_episode(row) if row else None

    def find_episode_by_path_suffix(self, path_suffix: str) -> Optional[Tuple[SeriesResult, SeasonResult, EpisodeResult]]:
        """
        Find series, season, and episode by matching an episode file path.

        Args:
            path_suffix: The file path to match against

        Returns:
            Tuple of (series, season, episode) or None
        """
        conn = self._get_connection()

        search_path = path_suffix.replace('\\', '/').strip('/')

        cursor = conn.execute("""
            SELECT e.LOCALID, e.SEASONID, e.EPISODE, e.NAME, e.LENGTH, e.PART1,
                   s.LOCALID as S_LOCALID, s.SERIESID, s.NAME as S_NAME, s.SEASONYEAR, s.COVERID as S_COVERID,
                   ser.LOCALID as SER_LOCALID, ser.NAME as SER_NAME, ser.GENRE, ser.COVERID as SER_COVERID,
                   ser.ONLINESCORE_NUM, ser.ONLINESCORE_DENOM, ser.FSK
            FROM EPISODES e
            JOIN SEASONS s ON e.SEASONID = s.LOCALID
            JOIN SERIES ser ON s.SERIESID = ser.LOCALID
        """)

        for row in cursor:
            episode_path = row['PART1'] or ''
            clean_path = self.strip_placeholder(episode_path).replace('\\', '/').strip('/')

            if (search_path.endswith(clean_path) or
                clean_path.endswith(search_path) or
                search_path == clean_path):

                series = SeriesResult(
                    localid=row['SER_LOCALID'],
                    name=row['SER_NAME'] or '',
                    genre=row['GENRE'] or 0,
                    coverid=row['SER_COVERID'] or 0,
                    onlinescore_num=row['ONLINESCORE_NUM'] or 0,
                    onlinescore_denom=row['ONLINESCORE_DENOM'] or 0,
                    fsk=row['FSK'] or 0
                )

                season = SeasonResult(
                    localid=row['S_LOCALID'],
                    seriesid=row['SERIESID'],
                    name=row['S_NAME'] or '',
                    year=row['SEASONYEAR'] or 0,
                    coverid=row['S_COVERID'] or 0
                )

                episode = EpisodeResult(
                    localid=row['LOCALID'],
                    seasonid=row['SEASONID'],
                    episode=row['EPISODE'],
                    name=row['NAME'] or '',
                    length=row['LENGTH'] or 0,
                    part1=row['PART1'] or ''
                )

                return (series, season, episode)

        return None

    def _row_to_episode(self, row: sqlite3.Row) -> EpisodeResult:
        """Convert a database row to an EpisodeResult."""
        return EpisodeResult(
            localid=row['LOCALID'],
            seasonid=row['SEASONID'],
            episode=row['EPISODE'] or 0,
            name=row['NAME'] or '',
            length=row['LENGTH'] or 0,
            part1=row['PART1'] or ''
        )

    # ========== COVER QUERIES ==========

    def get_cover_filename(self, cover_id: int) -> Optional[str]:
        """
        Get the cover filename from COVERS table.

        Args:
            cover_id: The COVERID value

        Returns:
            Filename like 'cover_00123.png' or None if not found
        """
        if not cover_id and cover_id != 0:
            return None

        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT FILENAME FROM COVERS WHERE ID = ?",
            [cover_id]
        )
        row = cursor.fetchone()
        return row['FILENAME'] if row else None
