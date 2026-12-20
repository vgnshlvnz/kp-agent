"""KP chart values: ascendant, MC, Placidus house cusps, and house placement.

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
    """Return the ascendant, MC, and 12 Placidus house cusps for a UT Julian day."""
    if not -MAX_PLACIDUS_LATITUDE <= latitude <= MAX_PLACIDUS_LATITUDE:
        raise ValueError("latitude must be between -66.5 and 66.5 for Placidus houses")
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180")
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    cusps, ascmc = swe.houses(jd_ut, latitude, longitude, b"P")
    return {
        "ascendant": _point(ascmc[0], offset),
        "mc": _point(ascmc[1], offset),
        "house_cusps": [
            {"house": house, **_point(cusp, offset)}
            for house, cusp in enumerate(cusps, start=1)
        ],
    }


def _armc_for_ascendant(ascendant: float, latitude: float, obliquity: float) -> float:
    """Return the ARMC whose Placidus ascendant is the given tropical longitude.

    The ascendant rises with the ARMC, so bisection over one turn finds the root.
    """
    def asc_at(armc: float) -> float:
        return swe.houses_armc(armc, latitude, obliquity, b"P")[1][0]

    low, high = 0.0, 360.0
    for _ in range(200):
        mid = (low + high) / 2
        error = (asc_at(mid) - ascendant + 180) % 360 - 180
        if error > 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2


def horary_chart_values(
    sidereal_ascendant: float,
    latitude: float,
    jd_ut: float,
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return the ascendant and Placidus cusps for a horary ascendant given as a sidereal longitude.

    The ascendant is fixed by the sidereal longitude. The cusps are derived from it
    at the given latitude, with the obliquity of the moment of judgement.
    """
    if not -MAX_PLACIDUS_LATITUDE <= latitude <= MAX_PLACIDUS_LATITUDE:
        raise ValueError("latitude must be between -66.5 and 66.5 for Placidus houses")
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    tropical_ascendant = (sidereal_ascendant + offset) % 360
    obliquity = swe.calc_ut(jd_ut, swe.ECL_NUT)[0][0]
    armc = _armc_for_ascendant(tropical_ascendant, latitude, obliquity)
    cusps, ascmc = swe.houses_armc(armc, latitude, obliquity, b"P")
    cusps = (tropical_ascendant, *cusps[1:])
    return {
        "ascendant": _point(tropical_ascendant, offset),
        "mc": _point(ascmc[1], offset),
        "house_cusps": [
            {"house": house, **_point(cusp, offset)}
            for house, cusp in enumerate(cusps, start=1)
        ],
    }


def house_of(sidereal_longitude: float, house_cusps: list[dict]) -> int:
    """Return the house (1-12) that holds a sidereal longitude.

    A house runs from its cusp up to the next cusp, half-open, and wraps past 360.
    """
    longitude = sidereal_longitude % 360
    for cusp in house_cusps:
        start = cusp["sidereal_longitude"]
        end = house_cusps[cusp["house"] % 12]["sidereal_longitude"]
        if start <= end:
            inside = start <= longitude < end
        else:
            inside = longitude >= start or longitude < end
        if inside:
            return cusp["house"]
    raise AssertionError("house cusps do not cover the circle")


def add_houses(planets: dict, house_cusps: list[dict]) -> None:
    """Add house and houses_owned to each planet entry, in place.

    A planet owns each house whose cusp sign lord is that planet. Intercepted signs
    add no ownership.
    """
    for name, planet in planets.items():
        planet["house"] = house_of(planet["sidereal_longitude"], house_cusps)
        planet["houses_owned"] = [
            cusp["house"] for cusp in house_cusps if cusp["sign_lord"] == name
        ]
