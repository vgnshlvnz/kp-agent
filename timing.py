"""Vimshottari timing: balance at birth, dasha periods, and the periods running on a date.

A dasha year is 365.25 days. The dasha (mahadasha) is a star lord's full period. Each
level divides its parent in proportion to years / 120, starting from the parent's lord.
The levels are dasha, bhukti, antara, and sookshma. Times are Julian days (UT).
"""

from zodiac import VIMSHOTTARI_ORDER, VIMSHOTTARI_YEARS, lords_at, star_fraction


YEAR_DAYS = 365.25
LIFETIME_YEARS = 120
LEVELS = ("dasha", "bhukti", "antara", "sookshma")
_EPSILON_DAYS = 1e-6


def balance_at_birth(moon_sidereal: float) -> dict:
    """Return the Moon's star lord and the years elapsed and remaining in that star's dasha."""
    lord = lords_at(moon_sidereal)["star_lord"]
    years = VIMSHOTTARI_YEARS[lord]
    elapsed = star_fraction(moon_sidereal)
    return {
        "star_lord": lord,
        "elapsed_years": float(elapsed * years),
        "balance_years": float((1 - elapsed) * years),
        "balance_days": float((1 - elapsed) * years * YEAR_DAYS),
    }


def periods(
    birth_jd: float, moon_sidereal: float, depth: int, window_start: float, window_end: float
) -> list[dict]:
    """Return the periods down to `depth` levels that overlap [window_start, window_end)."""
    balance = balance_at_birth(moon_sidereal)
    lord_index = VIMSHOTTARI_ORDER.index(balance["star_lord"])
    start = birth_jd - balance["elapsed_years"] * YEAR_DAYS
    found: list[dict] = []
    while start < window_end:
        lord = VIMSHOTTARI_ORDER[lord_index % 9]
        width = VIMSHOTTARI_YEARS[lord] * YEAR_DAYS
        _collect(lord, start, start + width, 0, depth, window_start, window_end, found)
        start += width
        lord_index += 1
    return found


def _collect(
    lord: str, start: float, end: float, level: int, depth: int,
    window_start: float, window_end: float, found: list[dict],
) -> None:
    if end <= window_start or start >= window_end:
        return
    found.append({"level": LEVELS[level], "lord": lord, "start_jd": start, "end_jd": end})
    if level + 1 == depth:
        return
    first = VIMSHOTTARI_ORDER.index(lord)
    cursor = start
    for offset in range(9):
        child = VIMSHOTTARI_ORDER[(first + offset) % 9]
        width = (end - start) * VIMSHOTTARI_YEARS[child] / LIFETIME_YEARS
        _collect(child, cursor, cursor + width, level + 1, depth, window_start, window_end, found)
        cursor += width


def running(birth_jd: float, moon_sidereal: float, at_jd: float) -> list[dict]:
    """Return the period at each level that contains `at_jd`, from dasha down to sookshma."""
    chain = periods(birth_jd, moon_sidereal, len(LEVELS), at_jd, at_jd + _EPSILON_DAYS)
    return [
        next(
            period for period in chain
            if period["level"] == level and period["start_jd"] <= at_jd < period["end_jd"]
        )
        for level in LEVELS
    ]
