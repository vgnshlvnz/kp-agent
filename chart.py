"""KP chart values: the ascendant, Placidus house cusps, and sub-lords.

Cusps come from the Swiss Ephemeris in the tropical frame. They are converted
to sidereal with the same ayanamsa that planets.py uses.
"""

import swisseph as swe
from datetime import datetime

from ayanamsa import DEFAULT_AYANAMSA
from planets import ayanamsa_degrees


MAX_PLACIDUS_LATITUDE = 66.5
NAKSHATRA_SPAN = 360 / 27
SUB_LORD_ORDER = ("Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury")
SUB_LORD_YEARS = {
    "Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7,
    "Rahu": 18, "Jupiter": 16, "Saturn": 19, "Mercury": 17,
}


def sub_lord(sidereal_longitude: float) -> str:
    """Return the KP sub-lord for a sidereal longitude in degrees."""
    longitude = sidereal_longitude % 360
    nakshatra = int(longitude // NAKSHATRA_SPAN)
    fraction = (longitude - nakshatra * NAKSHATRA_SPAN) / NAKSHATRA_SPAN * 120
    start = nakshatra % 9
    cumulative = 0
    for offset in range(9):
        lord = SUB_LORD_ORDER[(start + offset) % 9]
        cumulative += SUB_LORD_YEARS[lord]
        if fraction < cumulative:
            return lord
    return SUB_LORD_ORDER[(start + 8) % 9]


def _point(tropical_longitude: float, offset: float) -> dict:
    sidereal_longitude = (tropical_longitude - offset) % 360
    return {
        "tropical_longitude": tropical_longitude,
        "sidereal_longitude": sidereal_longitude,
        "sub_lord": sub_lord(sidereal_longitude),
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


def add_sub_lords(planets: dict) -> None:
    """Add a sub_lord key to each planet entry, in place."""
    for planet in planets.values():
        planet["sub_lord"] = sub_lord(planet["sidereal_longitude"])
