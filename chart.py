"""KP chart values: ascendant, MC, Placidus house cusps, and house placement.

Cusps come from the Swiss Ephemeris in the tropical frame. They are converted
to sidereal with the same ayanamsa that planets.py uses.
"""

import math
import swisseph as swe
from datetime import datetime
from fractions import Fraction

from ayanamsa import DEFAULT_AYANAMSA
from planets import ayanamsa_degrees
from zodiac import lords_at, sub_start


MAX_PLACIDUS_LATITUDE = 66.5


def _point(tropical_longitude: float, offset: float, sidereal: Fraction | None = None) -> dict:
    """Describe a point. A given exact sidereal longitude is used as is for the lords."""
    if sidereal is None:
        sidereal = (tropical_longitude - offset) % 360
    return {
        "tropical_longitude": tropical_longitude,
        "sidereal_longitude": float(sidereal),
        **lords_at(sidereal),
    }


def _check_latitude(latitude: float) -> None:
    if not -MAX_PLACIDUS_LATITUDE <= latitude <= MAX_PLACIDUS_LATITUDE:
        raise ValueError("latitude must be between -66.5 and 66.5 for Placidus houses")


def _chart(cusps: tuple, ascmc: tuple, offset: float, ascendant: Fraction | None = None) -> dict:
    points = [_point(cusp, offset) for cusp in cusps]
    asc = _point(ascmc[0], offset, ascendant)
    points[0] = asc
    return {
        "ascendant": asc,
        "mc": _point(ascmc[1], offset),
        "house_cusps": [{"house": house, **point} for house, point in enumerate(points, start=1)],
    }


def chart_values(
    jd_ut: float,
    latitude: float,
    longitude: float,
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return the ascendant, MC, and 12 Placidus house cusps for a UT Julian day."""
    _check_latitude(latitude)
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180")
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    cusps, ascmc = swe.houses(jd_ut, latitude, longitude, b"P")
    return _chart(cusps, ascmc, offset)


def _armc_for_ascendant(ascendant: float, latitude: float, obliquity: float) -> float:
    """Return the sidereal time (ARMC, degrees) at which a tropical longitude is rising."""
    lam, eps, phi = map(math.radians, (ascendant, obliquity, latitude))
    right_ascension = math.atan2(math.sin(lam) * math.cos(eps), math.cos(lam))
    declination = math.asin(math.sin(eps) * math.sin(lam))
    hour_angle = math.acos(-math.tan(phi) * math.tan(declination))
    return math.degrees(right_ascension - hour_angle) % 360


def horary_chart_values(
    number: int,
    jd_ut: float,
    latitude: float,
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return the ascendant, MC, and 12 Placidus cusps of a KP horary number (1 to 249).

    The ascendant is the starting longitude of that row of the sub table. The other
    cusps are Placidus for the astrologer's latitude with that ascendant rising. The
    judgement moment gives the ayanamsa and the obliquity.
    """
    _check_latitude(latitude)
    start = sub_start(number)
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    tropical = (float(start) + offset) % 360
    obliquity = swe.calc_ut(jd_ut, swe.ECL_NUT, swe.FLG_MOSEPH)[0][0]
    armc = _armc_for_ascendant(tropical, latitude, obliquity)
    cusps, ascmc = swe.houses_armc(armc, latitude, obliquity, b"P")
    return _chart(cusps, ascmc, offset, ascendant=start)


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
