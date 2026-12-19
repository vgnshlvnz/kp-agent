"""Tropical and sidereal positions of the grahas, Rahu, and Ketu.

Positions come from the Swiss Ephemeris through pyswisseph, using its built-in
Moshier model, so no ephemeris files are needed. Input is a UT Julian day.

See README.md for the time-scale and ayanamsa conventions.
"""

import swisseph as swe
from datetime import datetime

from ayanamsa import DEFAULT_AYANAMSA, kp_qt_values, system
from zodiac import lords_at


_MOSHIER_MIN_JD = 625000.5
_MOSHIER_MAX_JD = 2818000.5
_FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED

GRAHAS = (
    ("Sun", swe.SUN),
    ("Moon", swe.MOON),
    ("Mars", swe.MARS),
    ("Mercury", swe.MERCURY),
    ("Jupiter", swe.JUPITER),
    ("Venus", swe.VENUS),
    ("Saturn", swe.SATURN),
)
NODE_BODIES = {"mean": swe.MEAN_NODE, "true": swe.TRUE_NODE}
SWISS_SIDMODES = {"old-kp": swe.SIDM_KRISHNAMURTI, "kp-new": swe.SIDM_KRISHNAMURTI_VP291}


def _validate_moshier_julian_day(jd_ut: float) -> None:
    if not _MOSHIER_MIN_JD <= jd_ut <= _MOSHIER_MAX_JD:
        raise ValueError("jd_ut is outside the Moshier planet range (years -3000 to 3000)")


def _swiss_offset(jd_ut: float, ayanamsa: str) -> float:
    _validate_moshier_julian_day(jd_ut)
    swe.set_sid_mode(SWISS_SIDMODES[ayanamsa], 0, 0)
    _, value = swe.get_ayanamsa_ex_ut(jd_ut, swe.FLG_MOSEPH)
    return value


def ayanamsa_degrees(
    jd_ut: float, ayanamsa: str = DEFAULT_AYANAMSA, civil: datetime | None = None
) -> float:
    """Return the sidereal offset in degrees for a UT Julian day.

    old-kp and kp-new come from Swiss Ephemeris, which sets its sidereal mode
    globally. Every other system is a KP-Qt formula. Its offset is mean ayanamsa
    plus nutation. civil is the local date and time, required only by the KP
    closed forms.
    """
    item = system(ayanamsa)
    if item.source == "Swiss Ephemeris":
        return _swiss_offset(jd_ut, ayanamsa)
    _, offset = kp_qt_values(ayanamsa, jd_ut, civil)
    return offset


def _longitude_and_speed(jd_ut: float, body: int) -> tuple[float, float]:
    values, _ = swe.calc_ut(jd_ut, body, _FLAGS)
    return values[0] % 360, values[3]


def planetary_positions(
    jd_ut: float,
    *,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
    civil: datetime | None = None,
) -> dict:
    """Return tropical and sidereal longitudes, speed, and retrograde flags.

    The planets dict holds the seven grahas Sun to Saturn, then Rahu and Ketu.
    Ketu is opposite Rahu. Sidereal longitude is tropical minus the ayanamsa.
    Retrograde means negative daily speed. civil is the local date and time,
    needed for the KP closed-form ayanamsas.
    """
    if node not in NODE_BODIES:
        raise ValueError("node must be 'mean' or 'true'")
    _validate_moshier_julian_day(jd_ut)
    offset = ayanamsa_degrees(jd_ut, ayanamsa, civil)

    raw = {name: _longitude_and_speed(jd_ut, body) for name, body in GRAHAS}
    rahu_longitude, rahu_speed = _longitude_and_speed(jd_ut, NODE_BODIES[node])
    raw["Rahu"] = (rahu_longitude, rahu_speed)
    raw["Ketu"] = ((rahu_longitude + 180) % 360, rahu_speed)

    planets = {}
    for name, (longitude, speed) in raw.items():
        sidereal = (longitude - offset) % 360
        planets[name] = {
            "tropical_longitude": longitude,
            "sidereal_longitude": sidereal,
            "speed": speed,
            "retrograde": speed < 0,
            **lords_at(sidereal),
        }
    return {
        "node": node,
        "ayanamsa": ayanamsa,
        "ayanamsa_degrees": offset,
        "planets": planets,
    }
