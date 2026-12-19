"""Civil time and mean astronomical quantities for a location.

See README.md for time-scale, calendar, and historical-data limitations.
"""

from datetime import datetime, timedelta, timezone
import math
from zoneinfo import ZoneInfo


_UTC = timezone.utc
_J2000 = 2451545.0
_J2000_UTC = datetime(2000, 1, 1, 12, tzinfo=_UTC)
_SECONDS_PER_DAY = 86400
_MIN_JD = 1721425.5
_MAX_JD_EXCLUSIVE = 5373484.5


class AmbiguousLocalTimeError(ValueError):
    """The local time occurs twice; the caller must select a fold."""


class NonexistentLocalTimeError(ValueError):
    """The local time was skipped by a clock transition."""


def _validate_julian_day(value: float, name: str) -> None:
    if not math.isfinite(value) or not _MIN_JD <= value < _MAX_JD_EXCLUSIVE:
        raise ValueError(f"{name} must be a finite Julian day in years 1-9999")


def local_to_utc(
    local_time: datetime, zone: str, *, fold: int | None = None
) -> datetime:
    """Resolve a naive local civil datetime in an IANA zone to UTC.

    For a repeated local time, fold=0 selects the earlier instant and
    fold=1 the later instant. Skipped local times are rejected.
    """
    if local_time.tzinfo is not None:
        raise ValueError("local_time must be a naive datetime")
    if fold is not None and (type(fold) is not int or fold not in (0, 1)):
        raise ValueError("fold must be 0, 1, or None")

    time_zone = ZoneInfo(zone)
    candidates = {}
    for candidate_fold in (0, 1):
        candidate = local_time.replace(tzinfo=time_zone, fold=candidate_fold)
        utc_time = candidate.astimezone(_UTC)
        round_trip = utc_time.astimezone(time_zone)
        if round_trip.replace(tzinfo=None) == local_time:
            candidates[candidate_fold] = utc_time

    if not candidates:
        raise NonexistentLocalTimeError(
            f"{local_time} does not exist in {zone}"
        )
    if len(set(candidates.values())) > 1 and fold is None:
        raise AmbiguousLocalTimeError(
            f"{local_time} is ambiguous in {zone}; specify fold=0 or fold=1"
        )
    return candidates[0 if fold is None else fold]


def utc_to_julian_day(utc_time: datetime) -> float:
    """Convert an aware zero-offset datetime to a UTC Julian day."""
    if utc_time.tzinfo is None or utc_time.utcoffset() != timedelta(0):
        raise ValueError("utc_time must be an aware zero-offset datetime")
    return _J2000 + (utc_time - _J2000_UTC).total_seconds() / _SECONDS_PER_DAY


def julian_day_to_utc(jd_utc: float) -> datetime:
    """Convert a UTC Julian day to an aware proleptic-Gregorian datetime."""
    _validate_julian_day(jd_utc, "jd_utc")
    try:
        return _J2000_UTC + timedelta(
            days=jd_utc - _J2000
        )
    except OverflowError as exc:
        raise ValueError("jd_utc is outside the datetime range") from exc


def local_mean_sidereal_time(
    jd_ut1: float, longitude_degrees: float, *, jd_tt: float | None = None
) -> float:
    """Return local mean sidereal time in hours [0, 24), east positive.

    Uses IAU 2006 GMST. If jd_tt is omitted, UT1 is used as an approximation
    for TT in the precession term.
    """
    _validate_julian_day(jd_ut1, "jd_ut1")
    if not math.isfinite(longitude_degrees) or not -180 <= longitude_degrees <= 180:
        raise ValueError("longitude_degrees must be between -180 and 180")
    if jd_tt is None:
        jd_tt = jd_ut1
    _validate_julian_day(jd_tt, "jd_tt")

    days = jd_ut1 - _J2000
    centuries = (jd_tt - _J2000) / 36525.0
    earth_rotation_turns = (0.7790572732640 + 1.00273781191135448 * days) % 1.0
    precession_arcseconds = (
        0.014506
        + centuries * (
            4612.156534
            + centuries * (
                1.3915817
                + centuries * (
                    -0.00000044
                    + centuries * (-0.000029956 - 0.0000000368 * centuries)
                )
            )
        )
    )
    return (
        earth_rotation_turns * 24
        + precession_arcseconds / 54000
        + longitude_degrees / 15
    ) % 24


def mean_obliquity(jd_tt: float) -> float:
    """Return IAU 2006 mean obliquity of date in degrees for a TT JD."""
    _validate_julian_day(jd_tt, "jd_tt")
    centuries = (jd_tt - _J2000) / 36525.0
    arcseconds = (
        84381.406
        + centuries * (
            -46.836769
            + centuries * (
                -0.0001831
                + centuries * (
                    0.00200340
                    + centuries * (-0.000000576 - 0.0000000434 * centuries)
                )
            )
        )
    )
    return arcseconds / 3600