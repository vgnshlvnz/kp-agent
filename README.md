# Time and place calculations

`datetimelocation.py` provides civil-time conversion and **mean** astronomical
quantities using only the Python standard library (Python 3.10 or later).

```python
from datetime import datetime
from datetimelocation import (
    local_to_utc, utc_to_julian_day, julian_day_to_utc,
    local_mean_sidereal_time, mean_obliquity,
)

utc = local_to_utc(datetime(1981, 6, 1, 12), "Asia/Kuala_Lumpur")
jd_utc = utc_to_julian_day(utc)
utc_again = julian_day_to_utc(jd_utc)

# Approximate UT1 and TT with UTC when corrections are unavailable.
lst_hours = local_mean_sidereal_time(jd_utc, 101.6869)
obliquity_degrees = mean_obliquity(jd_utc)
```

## Command line

Run a single command to print one JSON line containing UTC, UTC Julian day,
local mean sidereal time in hours, and mean obliquity in degrees:

```sh
python3 cli.py --local 1981-06-01T12:00:00 --zone Asia/Kuala_Lumpur --longitude 101.6869
```

`--local` must be a timezone-naive ISO date and time; `--zone` is an IANA zone
ID and longitude is east-positive. For repeated local times, add `--fold 0`
for the earlier occurrence or `--fold 1` for the later occurrence. Skipped
times are rejected. The CLI approximates both UT1 and TT with UTC; it does not
apply UT1 or ΔT corrections. See the conventions below.

## Conventions and limits

- Time zones use the host's IANA data, or Python's `tzdata` package if
  installed; zone IDs must be supplied by the caller. A country or today's
  offset alone is insufficient. IANA explicitly cautions that pre-1970 history
  is incomplete and may not reflect every location; a zone's historic local
  mean time can be for its reference city, not the exact birthplace. Verify
  historical records independently when accuracy matters.
- A skipped local time raises `NonexistentLocalTimeError`. A repeated time
  raises `AmbiguousLocalTimeError` unless `fold=0` (earlier) or `fold=1`
  (later) is passed. The returned UTC datetime preserves second-level offsets.
- Datetimes use the **proleptic Gregorian** calendar and Python's years
  1–9999, not historical local calendar reforms. Leap-second input is not
  supported. A single floating-point JD has approximately tens of
  microseconds of precision near modern dates. UTC Julian days here use
  uniform 86400-second days and do not model leap-second instants. JD inputs
  are restricted to the same calendar year range.
- Sidereal time is IAU 2006 **mean**, in hours, with longitude in degrees east
  in the range -180 to +180. Pass JD UT1 and optionally JD TT. Omitting JD TT
  approximates TT by UT1 for the precession term. For precise Earth rotation,
  convert UTC to UT1 using observed UT1−UTC; this module does not supply that
  correction. Before modern UTC, UTC-labelled values are a civil-time
  approximation, not a reconstruction of historical UT1.
- Obliquity is IAU 2006 **mean** obliquity of date in degrees and takes JD TT.
  Supply a TT JD computed using an appropriate ΔT model when accuracy requires
  it. These functions do not compute apparent sidereal time or true obliquity.
  The model is intended for dates near the modern era; no accuracy guarantee
  is made for distant historical or future dates.

## Tests

Run `python3 -m unittest discover -s tests`. IANA time-zone data must be
installed. Reference vectors for IAU 2006 GMST and obliquity are taken from the
[ERFA validation suite](https://github.com/liberfa/erfa/blob/master/src/t_erfa_c.c).
Further references: [IANA time-zone theory](https://data.iana.org/time-zones/tzdb/theory.html),
[USNO Julian dates](https://aa.usno.navy.mil/data/JulianDate), and
[USNO sidereal time](https://aa.usno.navy.mil/faq/GAST).
