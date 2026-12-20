"""KP zodiac division: sign, star, sub, and sub-sub lords of a sidereal longitude.

Spans are exact. The longitude is held on an integer grid of 9 * 120**3 units per
degree, as KP-Qt does in kp::lordPath (src/livedata/kpconst.cpp), so boundaries
need no float tolerance. A star is 120**4 units, a sub is 120**3 * years units,
and a sub-sub is 120**2 * years * years' units.
"""

from fractions import Fraction
import math


SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
SIGN_LORDS = (
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
)
STAR_NAMES = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni",
    "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha",
    "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha",
    "Purva Bhadrapada", "Uttara Bhadrapada", "Revati",
)
VIMSHOTTARI_ORDER = ("Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury")
VIMSHOTTARI_YEARS = {
    "Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7,
    "Rahu": 18, "Jupiter": 16, "Saturn": 19, "Mercury": 17,
}

UNITS_PER_DEGREE = 9 * 120**3
STAR_UNITS = 120**4
SIGN_UNITS = 30 * UNITS_PER_DEGREE
CIRCLE_UNITS = 27 * STAR_UNITS


def _subdivide(remainder: int, start: str, span: int) -> tuple[str, int, int]:
    """Split a span into lords in proportion to years, beginning with start.

    Returns the lord whose part holds remainder, the offset into that part, and
    that part's width in units.
    """
    unit = span // 120
    first = VIMSHOTTARI_ORDER.index(start)
    cumulative = 0
    for offset in range(9):
        lord = VIMSHOTTARI_ORDER[(first + offset) % 9]
        width = VIMSHOTTARI_YEARS[lord] * unit
        if remainder < cumulative + width or offset == 8:
            return lord, remainder - cumulative, width
        cumulative += width
    raise AssertionError("unreachable")


def star_fraction(sidereal_longitude: float) -> Fraction:
    """Return how far through its star (0 up to 1) a sidereal longitude lies."""
    units = math.floor(Fraction(sidereal_longitude) % 360 * UNITS_PER_DEGREE)
    return Fraction(units % STAR_UNITS, STAR_UNITS)


def lords_at(sidereal_longitude: float) -> dict:
    """Return the sign, star, sub, and sub-sub lords of a sidereal longitude."""
    units = math.floor(Fraction(sidereal_longitude) % 360 * UNITS_PER_DEGREE)
    sign = units // SIGN_UNITS
    star = units // STAR_UNITS
    star_lord = VIMSHOTTARI_ORDER[star % 9]
    sub_lord, within_sub, sub_width = _subdivide(units % STAR_UNITS, star_lord, STAR_UNITS)
    sub_sub_lord, _, _ = _subdivide(within_sub, sub_lord, sub_width)
    return {
        "sign": SIGNS[sign],
        "sign_lord": SIGN_LORDS[sign],
        "star": STAR_NAMES[star],
        "star_lord": star_lord,
        "sub_lord": sub_lord,
        "sub_sub_lord": sub_sub_lord,
    }


def _table_rows() -> list[dict]:
    """Return the 249 sub rows with exact unit positions."""
    rows = []
    for star in range(27):
        star_lord = VIMSHOTTARI_ORDER[star % 9]
        first = VIMSHOTTARI_ORDER.index(star_lord)
        position = star * STAR_UNITS
        for offset in range(9):
            sub_lord = VIMSHOTTARI_ORDER[(first + offset) % 9]
            end = position + VIMSHOTTARI_YEARS[sub_lord] * (STAR_UNITS // 120)
            while position < end:
                sign_end = (position // SIGN_UNITS + 1) * SIGN_UNITS
                piece_end = min(end, sign_end)
                rows.append({
                    "no": len(rows) + 1,
                    "from_units": position,
                    "to_units": piece_end,
                    "sign": SIGNS[position // SIGN_UNITS],
                    "star": STAR_NAMES[star],
                    "star_lord": star_lord,
                    "sub_lord": sub_lord,
                })
                position = piece_end
    return rows


def kp_table() -> list[dict]:
    """Return the 249 sub rows: 243 subs, with the 6 that cross a sign split in two."""
    return [
        {
            "no": row["no"],
            "from": row["from_units"] / UNITS_PER_DEGREE,
            "to": row["to_units"] / UNITS_PER_DEGREE,
            **{key: row[key] for key in ("sign", "star", "star_lord", "sub_lord")},
        }
        for row in _table_rows()
    ]


def sub_start(number: int) -> Fraction:
    """Return the exact starting sidereal longitude of row number (1 to 249) of the sub table."""
    if not 1 <= number <= 249:
        raise ValueError("number must be between 1 and 249")
    return Fraction(_table_rows()[number - 1]["from_units"], UNITS_PER_DEGREE)
