"""KP chart values: the ascendant, Placidus house cusps, and sub-lords.

Cusps come from the Swiss Ephemeris in the tropical frame. They are converted
to sidereal with the same ayanamsa that planets.py uses.
"""

import swisseph as swe
from datetime import datetime

from ayanamsa import DEFAULT_AYANAMSA
from planets import ayanamsa_degrees
from zodiac import lords_at


MAX_PLACIDUS_LATITUDE = 66.5


def _point(tropical_longitude: float, offset: float) -> dict:
    sidereal_longitude = (tropical_longitude - offset) % 360
    return {
        "tropical_longitude": tropical_longitude,
        "sidereal_longitude": sidereal_longitude,
        **lords_at(sidereal_longitude),
    }


def chart_values(
    jd_ut: float,
    latitude: float,
    longitude: float,
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return the ascendant and 12 Placidus house cusps for a UT Julian day."""
    if not -MAX_PLACIDUS_LATITUDE <= latitude <= MAX_PLACIDUS_LATITUDE:
        raise ValueError("latitude must be between -66.5 and 66.5 for Placidus houses")
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180")
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    cusps, ascmc = swe.houses(jd_ut, latitude, longitude, b"P")
    return {
        "ascendant": _point(ascmc[0], offset),
        "house_cusps": [
            {"house": house, **_point(cusp, offset)}
            for house, cusp in enumerate(cusps, start=1)
        ],
    }
