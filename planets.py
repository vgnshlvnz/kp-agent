"""Tropical and sidereal positions of the grahas, Rahu, and Ketu.

Positions come from the Swiss Ephemeris through pyswisseph, using its built-in
Moshier model, so no ephemeris files are needed. Input is a UT Julian day.

See README.md for the time-scale and ayanamsa conventions.
"""

import swisseph as swe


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
AYANAMSAS = {"old-kp": swe.SIDM_KRISHNAMURTI, "kp-new": swe.SIDM_KRISHNAMURTI_VP291}


def _validate_moshier_julian_day(jd_ut: float) -> None:
    if not _MOSHIER_MIN_JD <= jd_ut <= _MOSHIER_MAX_JD:
        raise ValueError("jd_ut is outside the Moshier planet range (years -3000 to 3000)")


def ayanamsa_degrees(jd_ut: float, ayanamsa: str = "kp-new") -> float:
    """Return the KP ayanamsa in degrees for a UT Julian day.

    This sets the Swiss Ephemeris sidereal mode globally.
    """
    if ayanamsa not in AYANAMSAS:
        raise ValueError("ayanamsa must be 'old-kp' or 'kp-new'")
    _validate_moshier_julian_day(jd_ut)
    swe.set_sid_mode(AYANAMSAS[ayanamsa], 0, 0)
    _, value = swe.get_ayanamsa_ex_ut(jd_ut, swe.FLG_MOSEPH)
    return value


def _longitude_and_speed(jd_ut: float, body: int) -> tuple[float, float]:
    values, _ = swe.calc_ut(jd_ut, body, _FLAGS)
    return values[0] % 360, values[3]


def planetary_positions(
    jd_ut: float, *, node: str = "mean", ayanamsa: str = "kp-new"
) -> dict:
    """Return tropical and sidereal longitudes, speed, and retrograde flags.

    The planets dict holds the seven grahas Sun to Saturn, then Rahu and Ketu.
    Ketu is opposite Rahu. Sidereal longitude is tropical minus the ayanamsa.
    Retrograde means negative daily speed.
    """
    if node not in NODE_BODIES:
        raise ValueError("node must be 'mean' or 'true'")
    offset = ayanamsa_degrees(jd_ut, ayanamsa)

    raw = {name: _longitude_and_speed(jd_ut, body) for name, body in GRAHAS}
    rahu_longitude, rahu_speed = _longitude_and_speed(jd_ut, NODE_BODIES[node])
    raw["Rahu"] = (rahu_longitude, rahu_speed)
    raw["Ketu"] = ((rahu_longitude + 180) % 360, rahu_speed)

    return {
        "node": node,
        "ayanamsa": ayanamsa,
        "ayanamsa_degrees": offset,
        "planets": {
            name: {
                "tropical_longitude": longitude,
                "sidereal_longitude": (longitude - offset) % 360,
                "speed": speed,
                "retrograde": speed < 0,
            }
            for name, (longitude, speed) in raw.items()
        },
    }
