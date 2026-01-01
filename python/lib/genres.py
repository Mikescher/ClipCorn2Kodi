"""
Genre bitmask decoder for jClipCorn database.

jClipCorn stores genres as a bit-packed 64-bit integer where each
genre occupies 8 bits (allowing up to 8 genres per movie).
"""

from typing import List

# Genre mapping from jClipCorn hex IDs to English genre names
# Based on CCGenre.java from jClipCorn source
GENRE_MAP = {
    0x00: None,  # Empty/No genre
    0x01: 'Disaster',
    0x02: 'Road Movie',
    0x03: 'Western',
    0x04: 'Spaghetti Western',
    0x05: 'Heimatfilm',
    0x06: 'Thriller',
    0x07: 'Action Thriller',
    0x08: 'Psychological Thriller',
    0x09: 'Sci-Fi',
    0x0A: 'Comedy',
    0x0B: 'Slapstick',
    0x0C: 'Screwball Comedy',
    0x0D: 'Gangster',
    0x0E: 'Crime',
    0x0F: 'War',
    # 0x10-0x12: Adult content (skipped)
    0x13: 'Action',
    0x14: 'Trickfilm',
    0x15: 'Animation',
    0x16: 'Anime',
    0x17: 'Stop Motion',
    0x18: 'Puppet Animation',
    0x19: 'Claymation',
    0x1A: 'CGI',
    0x1B: 'Martial Arts',
    0x1C: 'Samurai',
    0x1D: 'Horror',
    0x1E: 'Slasher',
    0x1F: 'Teen Horror',
    0x20: 'Creature',
    0x21: 'Coming of Age',
    0x22: 'Documentary',
    0x23: 'Adventure',
    0x24: 'Romance',
    0x25: 'Mystery',
    0x26: 'Fantasy',
    0x27: 'Family',
    0x28: 'Drama',
    0x29: 'Anti-War',
    0x2A: 'Biography',
    0x2B: 'Sport',
    0x2C: 'Musical',
    0x2D: 'Music',
    0x2E: 'History',
    0x2F: 'Film Noir',
    0x30: 'Kids',
    0x31: 'Soap Opera',
    0x32: 'Superhero',
    0x33: 'Parody',
    0x34: 'Satire',
    0x35: 'Erotic',
    0x36: 'Splatter',
    0x37: 'Mockumentary',
    0x38: 'Survival',
    0x39: 'Nature',
}


def decode_genres(genre_value: int) -> List[str]:
    """
    Decode a jClipCorn genre value into a list of genre strings.

    The genre value is a 64-bit integer where each byte (8 bits)
    represents one genre ID. Up to 8 genres can be stored.
    A zero byte indicates end of genres.

    Args:
        genre_value: The raw GENRE value from the database

    Returns:
        List of genre name strings
    """
    if not genre_value:
        return []

    genres = []

    # Extract up to 8 genre bytes
    for i in range(8):
        genre_id = (genre_value >> (i * 8)) & 0xFF
        if genre_id == 0:
            break
        genre_name = GENRE_MAP.get(genre_id)
        if genre_name:
            genres.append(genre_name)

    return genres


def get_primary_genre(genre_value: int) -> str:
    """
    Get the first/primary genre from a genre value.

    Args:
        genre_value: The raw GENRE value from the database

    Returns:
        Primary genre name or empty string
    """
    genres = decode_genres(genre_value)
    return genres[0] if genres else ''


# FSK (German age rating) to MPAA equivalent mapping
FSK_TO_MPAA = {
    0: 'G',       # FSK 0 - All ages
    1: 'G',       # FSK 6 - 6 years and older
    2: 'PG-13',   # FSK 12 - 12 years and older
    3: 'R',       # FSK 16 - 16 years and older
    4: 'NC-17',   # FSK 18 - Adults only
}

FSK_TO_AGE = {
    0: 0,
    1: 6,
    2: 12,
    3: 16,
    4: 18,
}


def fsk_to_mpaa(fsk: int) -> str:
    """
    Convert German FSK rating to US MPAA equivalent.

    Args:
        fsk: FSK rating code (0-4)

    Returns:
        MPAA rating string
    """
    mpaa = FSK_TO_MPAA.get(fsk)
    if mpaa:
        return mpaa

    # If unknown, return FSK with age
    age = FSK_TO_AGE.get(fsk, fsk)
    return f'FSK {age}'


def fsk_to_age(fsk: int) -> int:
    """
    Convert FSK rating code to minimum age.

    Args:
        fsk: FSK rating code (0-4)

    Returns:
        Minimum age in years
    """
    return FSK_TO_AGE.get(fsk, 0)
