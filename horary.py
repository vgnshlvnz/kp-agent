"""KP horary (prashna) chart: house cusps from a number 1 to 249.

The number picks a row of the KP sub table, and the start of that sub is the
sidereal ascendant. Adding the ayanamsa of the moment gives the tropical
ascendant. The other Placidus cusps are those of the astrologer's latitude at the
ARMC where that degree rises, so the geographic longitude is not used. Planets
are taken for the moment of judgement, as in any other chart.
"""

import math
from datetime import datetime

import swisseph as swe

from ayanamsa import DEFAULT_AYANAMSA
from chart import MAX_PLACIDUS_LATITUDE, chart_points
from planets import ayanamsa_degrees
from zodiac import lords_at, sub_start


def armc_of_ascendant(tropical_ascendant: float, latitude: float, obliquity: float) -> float:
    """Return the ARMC in degrees at which a tropical degree rises at a latitude.

    The ARMC is the oblique ascension of the degree minus 90. A degree that never
    rises at the latitude raises ValueError.
    """
    longitude, phi, epsilon = (math.radians(v) for v in (tropical_ascendant, latitude, obliquity))
    right_ascension = math.atan2(math.sin(longitude) * math.cos(epsilon), math.cos(longitude))
    declination = math.asin(math.sin(epsilon) * math.sin(longitude))
    ascensional_difference = math.asin(math.tan(phi) * math.tan(declination))
    return (math.degrees(right_ascension - ascensional_difference) - 90) % 360


def horary_chart(
    number: int,
    jd_ut: float,
    latitude: float,
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return the ascendant, MC, and 12 Placidus cusps of a horary number at a moment.

    The result has the same shape as chart.chart_values. The ascendant and cusp 1
    are exactly the start of the numbered sub, so their lords are that row's.
    """
    if not -MAX_PLACIDUS_LATITUDE <= latitude <= MAX_PLACIDUS_LATITUDE:
        raise ValueError("latitude must be between -66.5 and 66.5 for Placidus houses")
    start = sub_start(number)
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)
    tropical = (float(start) + offset) % 360
    obliquity = swe.calc_ut(jd_ut, swe.ECL_NUT, swe.FLG_MOSEPH)[0][0]
    try:
        armc = armc_of_ascendant(tropical, latitude, obliquity)
        cusps, ascmc = swe.houses_armc(armc, latitude, obliquity, b"P")
    except (ValueError, swe.Error) as exc:
        raise ValueError(
            f"no Placidus cusps for horary number {number} at latitude {latitude} on this date"
        ) from exc
    chart = chart_points(cusps, ascmc, offset)
    ascendant = {
        "tropical_longitude": tropical,
        "sidereal_longitude": float(start),
        **lords_at(start),
    }
    chart["ascendant"] = ascendant
    chart["house_cusps"][0] = {"house": 1, **ascendant}
    return chart
