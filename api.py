"""Plain functions for agent tools, built on the calculation modules.

Each function takes a naive local ISO time, a place or coordinates and a zone, and
the node and ayanamsa settings, and returns a dict that json.dumps accepts. Bad
input raises ValueError with a message that says how to fix it. One fold applies
to every local time in a call. Local times fall in years 1 to 3000, latitudes
within 66.5 degrees of the equator, and longitudes within 180.
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
import functools
import re
from zoneinfo import ZoneInfo, available_timezones

import swisseph as swe

from ayanamsa import DEFAULT_AYANAMSA, SYSTEMS
from chart import MAX_PLACIDUS_LATITUDE, add_houses, chart_values
from datetimelocation import (
    AmbiguousLocalTimeError,
    NonexistentLocalTimeError,
    julian_day_to_utc,
    local_to_utc,
    utc_to_julian_day,
)
from places import find_place as lookup_place
from planets import NODE_BODIES, planetary_positions
from relations import summarize as relations_summary
from ruling import day_of, ruling_planets
from significators import summarize as significator_summary
from timing import LIFETIME_YEARS, YEAR_DAYS, balance_at_birth, periods, running


MAX_PLACE_LENGTH = 100
COUNTRY_LENGTH = 2
MAX_ZONE_LENGTH = 64
MAX_TIME_LENGTH = 32
MIN_YEAR = 1
MAX_YEAR = 3000
MAX_LONGITUDE = 180
MAX_DASHA_ROWS = 1000
DEPTHS = (1, 2, 3, 4)
NODES = tuple(NODE_BODIES)
AYANAMSAS = tuple(item.slug for item in SYSTEMS)
LIFETIME_DAYS = LIFETIME_YEARS * YEAR_DAYS
AYANAMSA_DECIMALS = 6

_ZONE_PATTERN = re.compile(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*")
_LORD_KEYS = ("sign_lord", "star", "star_lord", "sub_lord", "sub_sub_lord")
_PLANET_KEYS = ("house", "houses_owned", "retrograde")
_MAX_SIGN_SECONDS = 30 * 3600 - 1
_TIME_EXAMPLE = "'2000-01-01T12:00:00'"
_ZONE_EXAMPLE = "'Asia/Kuala_Lumpur'"
_LEAKS = (OverflowError, IndexError, StopIteration, AssertionError, swe.Error)


def _guarded(function: Callable[..., dict]) -> Callable[..., dict]:
    """Report errors that bad input can raise inside the modules as a plain ValueError."""
    @functools.wraps(function)
    def wrapper(*args, **kwargs) -> dict:
        try:
            return function(*args, **kwargs)
        except _LEAKS:
            raise ValueError(
                "these inputs cannot be calculated; check that each argument is within "
                "its documented range"
            ) from None
    return wrapper


def _text(value: object, name: str, limit: int) -> str:
    if not isinstance(value, str) or not 0 < len(value) <= limit:
        raise ValueError(f"{name} must be a string of 1 to {limit} characters")
    return value


def _country(value: object) -> str:
    letters = isinstance(value, str) and value.isascii() and value.isalpha()
    if not letters or len(value) != COUNTRY_LENGTH:
        raise ValueError("country must be a two-letter ISO code, such as 'MY'")
    return value


@functools.cache
def _zone_ids() -> frozenset[str]:
    """Return the installed IANA zone IDs, without localtime, which links to the host's zone."""
    return frozenset(available_timezones() - {"localtime"})


def _zone(value: object) -> str:
    """Check an IANA zone ID before ZoneInfo, which reads a file named by it."""
    text = _text(value, "zone", MAX_ZONE_LENGTH)
    if not _ZONE_PATTERN.fullmatch(text):
        raise ValueError(f"zone must be an IANA time-zone ID, such as {_ZONE_EXAMPLE}")
    if text not in _zone_ids():
        raise ValueError(
            f"unknown time zone {text!r}; pass an IANA time-zone ID, such as {_ZONE_EXAMPLE}"
        )
    return text


def _coordinate(value: object, name: str, limit: float) -> float:
    """Check a latitude or longitude. NaN and infinities fail the range check."""
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not number or not -limit <= value <= limit:
        raise ValueError(f"{name} must be a number from -{limit} to {limit}")
    return float(value)


def _choice(value: object, name: str, options: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"{name} must be one of: {', '.join(options)}")
    return value


def _settings(fold: object, node: object, ayanamsa: object) -> None:
    if fold is not None and (type(fold) is not int or fold not in (0, 1)):
        raise ValueError("fold must be 0 (the earlier time) or 1 (the later time), or left out")
    _choice(node, "node", NODES)
    _choice(ayanamsa, "ayanamsa", AYANAMSAS)


def _depth(value: object) -> int:
    if type(value) is not int or value not in DEPTHS:
        raise ValueError("depth must be 1 (dasha), 2 (bhukti), 3 (antara), or 4 (sookshma)")
    return value


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _local_time(value: object, name: str) -> datetime:
    """Parse a naive local ISO date and time."""
    text = _text(value, name, MAX_TIME_LENGTH)
    if _is_date(text):
        raise ValueError(f"{name} needs a time as well as a date, such as {_TIME_EXAMPLE}")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(
            f"{name} must be an ISO local date and time, such as {_TIME_EXAMPLE}"
        ) from None
    if moment.tzinfo is not None:
        raise ValueError(
            f"{name} must be local time with no UTC offset or Z; pass the zone separately"
        )
    if not MIN_YEAR <= moment.year <= MAX_YEAR:
        raise ValueError(f"{name} must fall in years {MIN_YEAR} to {MAX_YEAR}")
    return moment


def _moment(value: object, name: str, zone: str, fold: int | None) -> tuple[datetime, float]:
    """Parse a naive local time and return it with its UT Julian day."""
    moment = _local_time(value, name)
    shown = f"{name} {moment.isoformat()}"
    try:
        utc = local_to_utc(moment, zone, fold=fold)
    except NonexistentLocalTimeError:
        raise ValueError(
            f"{shown} does not exist in {zone}, where the clock skipped it; "
            "pass a time before or after the gap"
        ) from None
    except AmbiguousLocalTimeError:
        raise ValueError(
            f"{shown} is ambiguous in {zone}, where the clock repeated it; "
            "pass fold=0 or fold=1 to choose the earlier or the later time"
        ) from None
    except OverflowError:
        raise ValueError(f"{shown} falls before year {MIN_YEAR} in UTC; pass a later time") from None
    return moment, utc_to_julian_day(utc)


def _now(zone: str) -> tuple[datetime, float]:
    """Return the current local time in a zone, naive, with its UT Julian day."""
    utc = datetime.now(timezone.utc)
    return utc.astimezone(ZoneInfo(zone)).replace(tzinfo=None), utc_to_julian_day(utc)


def _iso(jd: float, zone: str) -> str:
    """Return a Julian day as ISO local time, rounded to the nearest second."""
    utc = julian_day_to_utc(jd) + timedelta(microseconds=500_000)
    return utc.replace(microsecond=0).astimezone(ZoneInfo(zone)).isoformat()


def _within_lifetime(name: str, jd: float, birth_jd: float) -> None:
    if not birth_jd <= jd <= birth_jd + LIFETIME_DAYS:
        raise ValueError(f"{name} must lie between birth and {LIFETIME_YEARS} years after birth")


def _degree(sidereal_longitude: float) -> str:
    """Return the degree within the sign as d°mm'ss", rounded, at most 29°59'59"."""
    total = min(round(sidereal_longitude % 30 * 3600), _MAX_SIGN_SECONDS)
    degrees, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{degrees}°{minutes:02d}'{seconds:02d}\""


def _point(values: dict) -> dict:
    """Return the compact view of a planet, cusp, or ascendant."""
    return {
        "sign": values["sign"],
        "degree": _degree(values["sidereal_longitude"]),
        **{key: values[key] for key in _LORD_KEYS},
    }


def _planet(values: dict) -> dict:
    return {**_point(values), **{key: values[key] for key in _PLANET_KEYS}}


def _transit(values: dict) -> dict:
    return {**_point(values), "retrograde": values["retrograde"]}


def _period_rows(rows: list[dict], zone: str) -> list[dict]:
    try:
        return [
            {
                "level": row["level"],
                "lord": row["lord"],
                "start": _iso(row["start_jd"], zone),
                "end": _iso(row["end_jd"], zone),
            }
            for row in rows
        ]
    except ValueError:
        raise ValueError(
            f"a dasha period starts before year {MIN_YEAR}; pass a later birth time"
        ) from None


def _where(
    latitude: float | None, longitude: float | None, zone: str,
    place: str | None = None, country: str | None = None,
) -> dict:
    return {
        "latitude": latitude, "longitude": longitude, "zone": zone, "place": place, "country": country,
    }


def _location(
    place: object, country: object, latitude: object, longitude: object, zone: object,
    zone_only: bool = False,
) -> dict:
    """Resolve a place, or coordinates and a zone, to the location echoed in results."""
    zone = None if zone is None else _zone(zone)
    if place is not None:
        if latitude is not None or longitude is not None:
            raise ValueError("give place, or latitude and longitude, not both")
        found = find_place(place, country)
        own_zone = zone if zone is not None else _zone(found["timezone"])
        return _where(
            found["latitude"], found["longitude"], own_zone, found["name"], found["country"]
        )
    if country is not None:
        raise ValueError("country needs place; pass place as well, or leave country out")
    if latitude is None and longitude is None:
        if zone is None:
            raise ValueError("give place, or latitude, longitude and zone")
        if not zone_only:
            raise ValueError(
                "houses need place, or latitude and longitude with zone; "
                "zone alone is enough only for kp_dasha and kp_running"
            )
        return _where(None, None, zone)
    if latitude is None or longitude is None:
        raise ValueError("give both latitude and longitude")
    if zone is None:
        raise ValueError(
            f"latitude and longitude need zone, an IANA time-zone ID such as {_ZONE_EXAMPLE}"
        )
    return _where(
        _coordinate(latitude, "latitude", MAX_PLACIDUS_LATITUDE),
        _coordinate(longitude, "longitude", MAX_LONGITUDE),
        zone,
    )


def _placed(jd: float, civil: datetime, where: dict, node: str, ayanamsa: str) -> tuple[dict, dict]:
    """Return planet positions with houses, and the chart values, at a Julian day."""
    positions = planetary_positions(jd, node=node, ayanamsa=ayanamsa, civil=civil)
    chart = chart_values(jd, where["latitude"], where["longitude"], ayanamsa, civil=civil)
    add_houses(positions["planets"], chart["house_cusps"])
    return positions, chart


def _header(positions: dict, where: dict) -> dict:
    return {
        "settings": {
            "node": positions["node"],
            "ayanamsa": positions["ayanamsa"],
            "ayanamsa_degrees": round(positions["ayanamsa_degrees"], AYANAMSA_DECIMALS),
        },
        "location": where,
    }


@_guarded
def find_place(name: str, country: str | None = None) -> dict:
    """Return the one city called name, optionally within an ISO country code."""
    _text(name, "place", MAX_PLACE_LENGTH)
    if country is not None:
        _country(country)
    try:
        return lookup_place(name, country)
    except ValueError as exc:
        message = str(exc).replace("add --country", "pass country= with an ISO code")
        if "ambiguous" not in message:
            message += "; check the spelling or the country code"
        raise ValueError(message) from None


@_guarded
def kp_chart(
    local: str,
    *,
    place: str | None = None,
    country: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    zone: str | None = None,
    fold: int | None = None,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
) -> dict:
    """Return planets, ascendant, 12 cusps, conjunctions, aspects, and node agents."""
    _settings(fold, node, ayanamsa)
    where = _location(place, country, latitude, longitude, zone)
    moment, jd = _moment(local, "local", where["zone"], fold)
    positions, chart = _placed(jd, moment, where, node, ayanamsa)
    relations = relations_summary(positions["planets"])
    return {
        **_header(positions, where),
        "local": _iso(jd, where["zone"]),
        "planets": {name: _planet(planet) for name, planet in positions["planets"].items()},
        "ascendant": _point(chart["ascendant"]),
        "cusps": [{"house": cusp["house"], **_point(cusp)} for cusp in chart["house_cusps"]],
        "conjunctions": relations["conjunctions"],
        "aspects": relations["aspects"],
        "node_agents": relations["nodes"],
    }


@_guarded
def kp_significators(
    local: str,
    *,
    place: str | None = None,
    country: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    zone: str | None = None,
    fold: int | None = None,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
) -> dict:
    """Return the planet view, house grades A-D, cuspal signification, and node agents."""
    _settings(fold, node, ayanamsa)
    where = _location(place, country, latitude, longitude, zone)
    moment, jd = _moment(local, "local", where["zone"], fold)
    positions, chart = _placed(jd, moment, where, node, ayanamsa)
    summary = significator_summary(positions["planets"], chart["house_cusps"])
    return {
        **_header(positions, where),
        "local": _iso(jd, where["zone"]),
        "planets": summary["planets"],
        "houses": summary["houses"],
        "cusps": summary["cusps"],
        "node_agents": relations_summary(positions["planets"])["nodes"],
    }


@_guarded
def kp_dasha(
    local: str,
    *,
    start: str | None = None,
    end: str | None = None,
    depth: int = 2,
    place: str | None = None,
    country: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    zone: str | None = None,
    fold: int | None = None,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
) -> dict:
    """Return the balance at birth and the periods in a window, from birth by default."""
    _settings(fold, node, ayanamsa)
    _depth(depth)
    where = _location(place, country, latitude, longitude, zone, zone_only=True)
    zone = where["zone"]
    birth, birth_jd = _moment(local, "local", zone, fold)
    positions = planetary_positions(birth_jd, node=node, ayanamsa=ayanamsa, civil=birth)
    start_jd = birth_jd if start is None else _moment(start, "start", zone, fold)[1]
    end_jd = birth_jd + LIFETIME_DAYS if end is None else _moment(end, "end", zone, fold)[1]
    _within_lifetime("start", start_jd, birth_jd)
    _within_lifetime("end", end_jd, birth_jd)
    if end_jd < start_jd:
        raise ValueError("end must not be before start")
    moon = positions["planets"]["Moon"]["sidereal_longitude"]
    rows = periods(birth_jd, moon, depth, start_jd, end_jd)
    if len(rows) > MAX_DASHA_ROWS:
        raise ValueError(
            f"the window holds {len(rows)} periods, over the limit of {MAX_DASHA_ROWS}; "
            "narrow start and end, or lower depth"
        )
    return {
        **_header(positions, where),
        "birth": _iso(birth_jd, zone),
        "balance": balance_at_birth(moon),
        "window": {"start": _iso(start_jd, zone), "end": _iso(end_jd, zone)},
        "depth": depth,
        "periods": _period_rows(rows, zone),
    }


@_guarded
def kp_running(
    local: str,
    *,
    at: str | None = None,
    place: str | None = None,
    country: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    zone: str | None = None,
    fold: int | None = None,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
) -> dict:
    """Return the periods running at a moment (default: now), and the transits then."""
    _settings(fold, node, ayanamsa)
    where = _location(place, country, latitude, longitude, zone, zone_only=True)
    zone = where["zone"]
    birth, birth_jd = _moment(local, "local", zone, fold)
    positions = planetary_positions(birth_jd, node=node, ayanamsa=ayanamsa, civil=birth)
    moment, at_jd = _now(zone) if at is None else _moment(at, "at", zone, fold)
    _within_lifetime("at", at_jd, birth_jd)
    chain = running(birth_jd, positions["planets"]["Moon"]["sidereal_longitude"], at_jd)
    transits = planetary_positions(at_jd, node=node, ayanamsa=ayanamsa, civil=moment)["planets"]
    names = dict.fromkeys(["Sun", "Moon", *(row["lord"] for row in chain)])
    return {
        **_header(positions, where),
        "birth": _iso(birth_jd, zone),
        "at": _iso(at_jd, zone),
        "running": _period_rows(chain, zone),
        "transits": {name: _transit(transits[name]) for name in names},
    }


@_guarded
def kp_ruling_planets(
    at: str | None = None,
    *,
    with_sub: bool = False,
    place: str | None = None,
    country: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    zone: str | None = None,
    fold: int | None = None,
    node: str = "mean",
    ayanamsa: str = DEFAULT_AYANAMSA,
) -> dict:
    """Return the ruling planets at a moment (default: now), with sub lords on request."""
    _settings(fold, node, ayanamsa)
    if not isinstance(with_sub, bool):
        raise ValueError("with_sub must be True or False")
    where = _location(place, country, latitude, longitude, zone)
    zone = where["zone"]
    moment, jd = _now(zone) if at is None else _moment(at, "at", zone, fold)
    positions, chart = _placed(jd, moment, where, node, ayanamsa)
    try:
        day_lord, day_start = day_of(moment, zone, where["latitude"], where["longitude"])
    except (AmbiguousLocalTimeError, NonexistentLocalTimeError):
        raise ValueError(
            f"the Vedic weekday cannot yet be found across this clock change in {zone}; "
            "choose a time outside a repeated hour, or another date"
        ) from None
    except (ValueError, OverflowError):
        raise ValueError(
            "sunrise could not be found for that date and place; "
            "try another date or a lower latitude"
        ) from None
    return {
        **_header(positions, where),
        "at": _iso(jd, zone),
        "day_lord": day_lord,
        "vedic_day_starts": _iso(day_start, zone),
        **ruling_planets(positions["planets"], chart["ascendant"], day_lord, with_sub),
    }
