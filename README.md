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
local mean sidereal time in hours, mean obliquity in degrees, and the planet
positions described below:

```sh
python3 cli.py --local 1981-06-01T12:00:00 --zone Asia/Kuala_Lumpur --longitude 101.6869
```

The `time` subcommand is the default, so the form above still works. Use
`planets` to print only the UTC, Julian day, and planet positions (it needs no
`--longitude`):

```sh
python3 cli.py planets --local 1981-06-01T12:00:00 --zone Asia/Kuala_Lumpur
```

`--format json` (default), `text`, or `table` changes how the result prints.
`text` gives one line per body and `table` gives an aligned table:

```sh
python3 cli.py planets --local 1981-06-01T12:00:00 --zone Asia/Kuala_Lumpur --format table
```

The `range` subcommand samples planet positions across a UTC date range and
prints one JSON line per sample, plus one line per retrograde change:

```sh
python3 cli.py range --start 2006-01-01 --end 2006-12-31 --step-days 7
```

Each sample line has `utc` and `planets`. An event line has `event`
(`retrograde_start` or `retrograde_end`), `body`, and `between`, the two sample
times that bracket the change. Dates are read as UTC and must not include a time
Each sample line has `utc` and `planets`. An event line has `event`
(`retrograde_start` or `retrograde_end`), `body`, and `between`, the two sample
times that bracket the change. Dates are read as UTC and must not include a time
zone. A range may have at most 10000 samples. `--node` and `--ayanamsa` apply as
usual.

Add `--chart --latitude LAT --longitude LON` to `time` or `planets` to include
KP chart values. This adds `ascendant` and 12 `house_cusps` (Placidus, each with
tropical and sidereal longitude), and a `sub_lord` for the ascendant, each cusp,
and each planet. Latitude must be within ±66.5°, the Placidus limit, and north
positive. Sub-lords use the 27 nakshatras, each split into nine parts in
Vimshottari proportions (Ketu 7, Venus 20, Sun 6, Moon 10, Mars 7, Rahu 18,
Jupiter 16, Saturn 19, Mercury 17; 120 in total), starting from each nakshatra's
own lord. Cusps are sidereal with the selected ayanamsa.

`--local` must be a timezone-naive ISO date and time; `--zone` is an IANA zone
ID and longitude is east-positive. For repeated local times, add `--fold 0`
for the earlier occurrence or `--fold 1` for the later occurrence. Skipped
times are rejected. The CLI approximates both UT1 and TT with UTC; it does not
apply UT1 or ΔT corrections. Add `--node mean|true` (default `mean`) and
`--ayanamsa NAME` (default `kp-straight-line-adjusted`; `ayanamsas` lists the names) to choose the
settings below. See the conventions below.

## Ayanamsas

`python3 cli.py ayanamsas` lists every ayanamsa, with its slug, name, source,
and kind. `--format json` gives the same list as JSON. Two sources are used:

- `old-kp` and `kp-new` are Swiss Ephemeris sidereal modes.
- The other ten are ported from KP-Qt (`ayanamsa.py`), in pure Python. They are
  the KP closed forms (`kp-ayanamsa`, `kp-straight-line`,
  `kp-straight-line-adjusted`), the zero-point precession systems (`lahiri`,
  `bv-raman`, `fagan-bradley`, `yukteshwar`, `jn-bhasin`, `usha-shashi`), and
  `nil-sayana` (tropical). KP-Qt's "User Defined" is not ported, because KP-Qt
  has no implemented value for it.

For the KP-Qt systems, the sidereal offset is the mean ayanamsa plus IAU 1980
nutation in longitude. Nil Ayanamsa has offset 0. The KP closed forms use the
local civil date and clock, so the CLI passes `--local` through; `range` uses
each sample's UTC date.

## Zodiac division

`zodiac.py` gives the KP lookup for a sidereal longitude. The sign is 30° long,
and the star (nakshatra) is 13°20'. Stars follow the Vimshottari order from Ketu,
so star lord = `VIMSHOTTARI_ORDER[star % 9]`. Each star is divided into nine subs
in proportion to dasha years (sub span = 13°20' × years ÷ 120). Each sub is
divided the same way for sub-sub lords, starting from the sub lord.

```sh
python3 cli.py zodiac --longitude 307.63            # one lookup
python3 cli.py zodiac --table --format json         # the 249-row sub table
```

Sign lords: Aries Mars, Taurus Venus, Gemini Mercury, Cancer Moon, Leo Sun,
Virgo Mercury, Libra Venus, Scorpio Mars, Sagittarius Jupiter, Capricorn Saturn,
Aquarius Saturn, Pisces Jupiter.

- The 249 table is 243 subs plus 6 that cross a sign boundary and are split in two
  (Rahu three times, Moon three times). Both halves keep the same sub lord, so the
  split does not change any lookup.
- Boundaries are exact. Longitude is taken mod 360, and each span is half-open
  (start included, end excluded). The arithmetic uses KP-Qt's integer grid of
  9 × 120³ units per degree, so there is no float tolerance. 360.0 gives 0° Aries.
- `planets` output carries these lord fields for every planet. `--chart` also adds
  them to the ascendant and cusps. Names are English, and nakshatra names use the
  common spelling.

## Houses

With `--chart`, the output gives the ascendant and MC (tropical and sidereal, with
lords), 12 Placidus house cusps (sidereal, with lords), and for each planet its
`house` and `houses_owned`.

```sh
python3 cli.py time --local 1992-03-11T06:14:00 --zone Asia/Kuala_Lumpur \
  --longitude 101.6869 --latitude 3.139 --chart --ayanamsa lahiri
```

- Cusps are Placidus, from the tropical `swe.houses`, minus the selected ayanamsa.
- House n runs from its cusp to the next cusp, half-open, wrapping from house 12 to
  house 1. A planet occupies the house that holds its sidereal longitude.
- A planet owns each house whose cusp sign lord is that planet. Intercepted signs
  add no ownership. KP-Qt has not decided this yet, so it is a deliberate choice here.

## Relationships

`relations.py` gives the relations between grahas. It needs the same date, zone,
and ayanamsa inputs as `planets`, plus `--latitude` and `--longitude`, because
house-based aspects need the house cusps.

```sh
python3 cli.py relations --local 1992-03-11T06:14:00 --zone Asia/Kuala_Lumpur \
  --latitude 3.139 --longitude 101.6869 --ayanamsa lahiri
```

- **Conjunction**: two grahas in the same sign.
- **Aspect**: Vedic drishti counted by house, as in KP-Qt's VPA table. Each graha
  aspects the house 7th from it. Mars also aspects the 4th and 8th houses, Jupiter
  the 5th and 9th, and Saturn the 3rd and 10th. Rahu and Ketu aspect the 7th only.
- **Rahu and Ketu as agents**: the grahas each node conjoins, the grahas that aspect
  it, and its sign lord and star lord.

The output is one JSON object with `conjunctions`, `aspects` (each with
`house_distance`), and `nodes`. Output is JSON only.

## Significators

`significators.py` gives the signification layer. It takes the same inputs as
`relations`: date, zone, latitude, and longitude.

```sh
python3 cli.py significators --local 1992-03-11T06:13:30 --zone Asia/Kuala_Lumpur \
  --latitude 3.19 --longitude 101.72            # text (default)
python3 cli.py significators ... --format json  # structured output
```

- **Planet view**, strongest first: houses occupied by the planet's star lord; the
  house the planet occupies; houses owned by the star lord; houses the planet owns.
- **House grades**, for a house with occupants O and owner = sign lord of its cusp:
  - **A**: planets in the star of an occupant, meaning planets whose star lord is in O
  - **B**: the occupants O
  - **C**: planets in the star of the owner, meaning planets whose star lord is the owner
  - **D**: the owner
- **Cuspal sub lord**: the planet view of the sub lord of each cusp, giving the houses
  it signifies, with the reason for each. Whether an event is promised is a judgement
  for the reader.

Ownership uses cusp sign lords only. Intercepted signs add no ownership. Rahu and Ketu
are not added as agents in the grades. Their relations are reported by `relations`.

## Places

`places.py` looks up a city in the GeoNames data bundled with
[geonamescache](https://pypi.org/project/geonamescache/), which is installed with
`pip install -r requirements.txt`. It gives the latitude, longitude, country, and IANA
time zone.

```sh
python3 cli.py place Setapak                 # {"latitude": 3.207, "longitude": 101.727, ...}
python3 cli.py place Paris --country FR
```

`relations` and `significators` accept `--place NAME` in place of `--latitude` and
`--longitude`. The time zone defaults to the place's zone, and `--zone` overrides it.
`--country` chooses between places that share a name. A name that matches more than
one place is rejected, with the candidates listed. The data includes cities with at
least 15,000 people, so smaller places need their coordinates typed in.

## Timing

`timing.py` gives the Vimshottari timing. Dasha years are 365.25 days. The levels are
**dasha** (mahadasha), **bhukti** (antardasha), **antara** (pratyantardasha), and
**sookshma**. Each level divides its parent in proportion to years / 120, starting from the
parent's lord. The first dasha starts at birth minus the time already elapsed in the Moon's
star.

```sh
python3 cli.py dasha --local 1987-10-03T22:28:00 --zone Asia/Kolkata --depth 2
python3 cli.py dasha --local 1987-10-03T22:28:00 --zone Asia/Kolkata --from 1990-01-01 --to 1995-01-01 --depth 4
python3 cli.py running --local 1987-10-03T22:28:00 --zone Asia/Kolkata --at 1990-06-01T12:00:00
```

- `dasha` gives the balance at birth and the periods in the window. The default window is
  birth to 120 years later. `--depth` sets the deepest level listed.
- `running` gives the chain of periods containing `--at`, and the transits at that time. The
  Sun, the Moon, and the lords of the four running levels each get their sidereal
  longitude, sign, star, and sub lord.
- Dates are shown in the birth time zone, with its UTC offset.

## Ruling planets

`ruling.py` gives the sunrise and the ruling planets at a moment of judgement. Both take a
place (`--place NAME`, or `--latitude` and `--longitude` with `--zone`).

```sh
python3 cli.py sunrise --local 1992-03-11 --zone Asia/Kuala_Lumpur --place Setapak
python3 cli.py ruling --local 1992-03-11T06:13:30 --zone Asia/Kuala_Lumpur --place Setapak
python3 cli.py ruling ... --sub        # also the sub lords of the Lagna and the Moon
```

- **Sunrise** is the disc centre on the horizon, with no refraction. `sunrise` gives the
  sunrise of the date and the next sunrise.
- **Vedic day** runs from sunrise to the next sunrise. A moment before the sunrise of its
  date takes the previous date's weekday. `ruling` reports the day lord and the sunrise that
  starts its day.
- **Day lord**: Monday Moon, Tuesday Mars, Wednesday Mercury, Thursday Jupiter, Friday Venus,
  Saturday Saturn, Sunday Sun.
- **Ruling planets**, in order: Lagna star lord, Lagna sign lord, Moon star lord, Moon sign
  lord, day lord. `--sub` adds the Lagna and Moon sub lords.
- **Node agents**: Rahu or Ketu is an agent when it shares a sign with a ruling planet. A node
  that is already a ruling planet is not listed twice.

## Horary

`horary.py` gives the horary (prashna) chart for a number from 1 to 249. It takes the
moment of judgement and the astrologer's latitude (`--place NAME`, or `--latitude` with
`--zone`).

```sh
python3 cli.py horary 147 --local 2026-12-20T10:11:00 --zone Asia/Kuala_Lumpur --latitude 3.139
python3 cli.py significators --horary 147 --local 2026-12-20T10:11:00 --place Setapak
python3 cli.py relations --horary 147 --local 2026-12-20T10:11:00 --place Setapak
```

- **Ascendant**: the number is a row of the 249 sub table (`zodiac --table`), and the start
  of that row is the sidereal ascendant. It is exact, so the ascendant's sign, star, and
  sub lords are that row's. The sub-sub lord is the sub lord, because the point is where
  the sub begins. The six rows that begin at a sign boundary (23, 63, 106, 146, 189, 229)
  are the second halves of split subs, so they start partway through a sub and their
  sub-sub lord differs.
- **Other cusps**: the ascendant plus the ayanamsa of the moment is the tropical ascendant.
  The cusps are the Placidus cusps at the latitude when that degree is rising, with the
  true obliquity of the moment. The geographic longitude is not used, so `--longitude` is
  optional and does not change the result.
- **Planets** are those of the moment of judgement. `horary` gives the number, the moment,
  the ascendant, MC, and cusps, and each planet with its `house` and `houses_owned` on
  the horary cusps.
- **Levels 5 and 6**: `--horary N` on `relations` and `significators` uses the horary
  cusps in place of the cusps of the moment.
- **Levels 7 and 8**: `dasha`, `running`, and `ruling` need only the moment, so they are
  run as usual. The ruling planets use the Lagna that is rising at the moment and place,
  not the horary ascendant.
- The latitude must be within ±66.5°, as for any Placidus chart.

## Planetary positions

`planets.py` returns tropical and KP sidereal longitudes, daily speed, and a
retrograde flag for the Sun, Moon, Mars, Mercury, Jupiter, Venus, and Saturn,
plus Rahu and Ketu. It needs [pyswisseph](https://pypi.org/project/pyswisseph/),
installed with `pip install -r requirements.txt`. `planets.py` is the only
module that depends on it.

```python
from planets import planetary_positions

positions = planetary_positions(jd_utc, node="mean", ayanamsa="kp-new")
moon_sidereal = positions["planets"]["Moon"]["sidereal_longitude"]
```

- `node` is `"mean"` (default) or `"true"`. Ketu is always opposite Rahu.
- `ayanamsa` is any name from the `ayanamsas` list (see below). The default,
  `"kp-straight-line-adjusted"`, is KP-Qt's recorded decision. `"kp-new"` uses
  Swiss Ephemeris `SIDM_KRISHNAMURTI_VP291`. `"old-kp"` uses
  `SIDM_KRISHNAMURTI`, the table value. `planetary_positions` also takes
  `civil`, the local date and time, which the KP closed-form ayanamsas use.
  Without `civil` they use the UT calendar date and time of `jd_ut`.
- Sidereal longitude is tropical longitude minus the ayanamsa, in [0, 360).
- `retrograde` is true when the daily speed is negative. The mean node is
  always retrograde. The true node oscillates around the mean and is direct on
  roughly a quarter of days in 2000–2030, so its flag changes with the date.
- Positions use the built-in Moshier model, so no ephemeris files are needed.
  The model covers years −3000 to 3000. Input is a UTC Julian day used as UT;
  the UT1−UTC difference (under one second) moves the Moon by under one
  arcsecond. Swiss applies ΔT internally.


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
installed, and pyswisseph must be installed for the planet tests. Reference vectors for IAU 2006 GMST and obliquity are taken from the
[ERFA validation suite](https://github.com/liberfa/erfa/blob/master/src/t_erfa_c.c).
Further references: [IANA time-zone theory](https://data.iana.org/time-zones/tzdb/theory.html),
[USNO Julian dates](https://aa.usno.navy.mil/data/JulianDate), and
[USNO sidereal time](https://aa.usno.navy.mil/faq/GAST).
