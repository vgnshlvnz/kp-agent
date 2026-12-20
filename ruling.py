"""Ruling planets at the moment of judgement, and the sunrise that starts the weekday.

The Vedic day runs from sunrise to the next sunrise, so a moment before sunrise
belongs to the previous date's weekday. Sunrise is the disc centre on the horizon,
with no refraction. Rahu and Ketu are agents when they share a sign with a ruling
planet.
"""

from datetime import date, datetime, timedelta

import swisseph as swe

from datetimelocation import local_to_utc, utc_to_julian_day


DAY_LORDS = ("Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun")  # Monday first
NODES = ("Rahu", "Ketu")
_RISE_FLAGS = swe.CALC_RISE | swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION


def sunrise_jd(day: date, zone: str, latitude: float, longitude: float) -> float:
    """Return the Julian day (UT) of the first sunrise after local midnight of `day`."""
    midnight = datetime(day.year, day.month, day.day)
    start = utc_to_julian_day(local_to_utc(midnight, zone))
    try:
        result, times = swe.rise_trans(
            start, swe.SUN, _RISE_FLAGS, [longitude, latitude, 0.0], 0.0, 0.0, swe.FLG_MOSEPH
        )
    except swe.Error as exc:
        raise ValueError(str(exc)) from exc
    if result != 0:
        raise ValueError(f"no sunrise on {day.isoformat()} at latitude {latitude}")
    return times[0]


def day_of(moment: datetime, zone: str, latitude: float, longitude: float) -> tuple[str, float]:
    """Return the day lord for a local moment, and the sunrise (JD UT) that starts its Vedic day."""
    day = moment.date()
    rise = sunrise_jd(day, zone, latitude, longitude)
    if utc_to_julian_day(local_to_utc(moment, zone)) < rise:
        day -= timedelta(days=1)
        rise = sunrise_jd(day, zone, latitude, longitude)
    return DAY_LORDS[day.weekday()], rise


def ruling_planets(planets: dict, ascendant: dict, day_lord: str, with_sub: bool = False) -> dict:
    """Return the ruling factors, the planets they name, and the node agents among them."""
    moon = planets["Moon"]
    factors = {
        "lagna_star_lord": ascendant["star_lord"],
        "lagna_sign_lord": ascendant["sign_lord"],
        "moon_star_lord": moon["star_lord"],
        "moon_sign_lord": moon["sign_lord"],
        "day_lord": day_lord,
    }
    if with_sub:
        factors["lagna_sub_lord"] = ascendant["sub_lord"]
        factors["moon_sub_lord"] = moon["sub_lord"]
    names = list(dict.fromkeys(factors.values()))
    agents = []
    for node in NODES:
        if node in names:
            continue
        sharing = [name for name in names if planets[name]["sign"] == planets[node]["sign"]]
        if sharing:
            agents.append({"node": node, "shares_sign_with": sharing})
    return {
        "factors": factors,
        "ruling_planets": names + [agent["node"] for agent in agents],
        "node_agents": agents,
    }
