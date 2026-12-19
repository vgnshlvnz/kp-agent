"""Ayanamsa systems ported from KP-Qt.

Source files in KP-Qt:
  src/ephemeris/astro.cpp            deltaT, jdTt, meanObliquity, nutation, precess, ayanamsa
  src/livedata/kpAyanamsa.cpp        the three KP closed forms
  src/livedata/kpconst.cpp           product names and sidereal modes
  src/ephemeris/EphemerisEngine.cpp  siderealOffset = ayanamsa + nutation (Nil: 0)

The nutation rows and zero-point rows were generated from astro.cpp. The golden
values are tests/fixtures/ayanamsa_reference.json, which KP-Qt's
tools/ayanamsa-ref writes for every system at nine epochs.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
import math


J2000 = 2451545.0
J1900 = 2415020.0
B1950 = 2433282.42345905
DEG = 0.0174532925199433  # degrees to radians
RAD = 57.2957795130823  # radians to degrees

KP_RATE = 50.2388475  # arcseconds per year
KP_EPOCH = 291.0
KP_BASE_YEAR = 1900.0
KP_OFFSET_ARCSEC = 1350.0
KP_CONST_DEG = 22.0
KP_QUAD_ARCSEC = 0.000111

# (t0, ayan_t0) for the zero-point systems, from astro.cpp kAya[], keyed by the
# Swiss sidereal-mode index that KP-Qt uses.
ZERO_POINTS = {
    "fagan-bradley": (2433282.5, 24.042044444),  # index 0
    "lahiri": (J1900, 360.0 - 337.53953),  # index 1
    "bv-raman": (J1900, 360.0 - 338.98556),  # index 3
    "usha-shashi": (J1900, 360.0 - 341.33904),  # index 4
    "yukteshwar": (J1900, 360.0 - 338.917778),  # index 7
    "jn-bhasin": (J1900, 360.0 - 338.634444),  # index 8
}

# IAU 1980 nutation series from astro.cpp kNt[]: (MM, MS, FF, DD, OM, LS, LS2, OC, OC2).
NUTATION_TERMS = (
    (0, 0, 0, 0, 2, 2062, 2, -895, 5),
    (-2, 0, 2, 0, 1, 46, 0, -24, 0),
    (2, 0, -2, 0, 0, 11, 0, 0, 0),
    (-2, 0, 2, 0, 2, -3, 0, 1, 0),
    (1, -1, 0, -1, 0, -3, 0, 0, 0),
    (0, -2, 2, -2, 1, -2, 0, 1, 0),
    (2, 0, -2, 0, 1, 1, 0, 0, 0),
    (0, 0, 2, -2, 2, -13187, -16, 5736, -31),
    (0, 1, 0, 0, 0, 1426, -34, 54, -1),
    (0, 1, 2, -2, 2, -517, 12, 224, -6),
    (0, -1, 2, -2, 2, 217, -5, -95, 3),
    (0, 0, 2, -2, 1, 129, 1, -70, 0),
    (2, 0, 0, -2, 0, 48, 0, 1, 0),
    (0, 0, 2, -2, 0, -22, 0, 0, 0),
    (0, 2, 0, 0, 0, 17, -1, 0, 0),
    (0, 1, 0, 0, 1, -15, 0, 9, 0),
    (0, 2, 2, -2, 2, -16, 1, 7, 0),
    (0, -1, 0, 0, 1, -12, 0, 6, 0),
    (-2, 0, 0, 2, 1, -6, 0, 3, 0),
    (0, -1, 2, -2, 1, -5, 0, 3, 0),
    (2, 0, 0, -2, 1, 4, 0, -2, 0),
    (0, 1, 2, -2, 1, 4, 0, -2, 0),
    (1, 0, 0, -1, 0, -4, 0, 0, 0),
    (2, 1, 0, -2, 0, 1, 0, 0, 0),
    (0, 0, -2, 2, 1, 1, 0, 0, 0),
    (0, 1, -2, 2, 0, -1, 0, 0, 0),
    (0, 1, 0, 0, 2, 1, 0, 0, 0),
    (-1, 0, 0, 1, 1, 1, 0, 0, 0),
    (0, 1, 2, -2, 0, -1, 0, 0, 0),
    (0, 0, 2, 0, 2, -2274, -2, 977, -5),
    (1, 0, 0, 0, 0, 712, 1, -7, 0),
    (0, 0, 2, 0, 1, -386, -4, 200, 0),
    (1, 0, 2, 0, 2, -301, 0, 129, -1),
    (1, 0, 0, -2, 0, -158, 0, -1, 0),
    (-1, 0, 2, 0, 2, 123, 0, -53, 0),
    (0, 0, 0, 2, 0, 63, 0, -2, 0),
    (1, 0, 0, 0, 1, 63, 1, -33, 0),
    (-1, 0, 0, 0, 1, -58, -1, 32, 0),
    (-1, 0, 2, 2, 2, -59, 0, 26, 0),
    (1, 0, 2, 0, 1, -51, 0, 27, 0),
    (0, 0, 2, 2, 2, -38, 0, 16, 0),
    (2, 0, 0, 0, 0, 29, 0, -1, 0),
    (1, 0, 2, -2, 2, 29, 0, -12, 0),
    (2, 0, 2, 0, 2, -31, 0, 13, 0),
    (0, 0, 2, 0, 0, 26, 0, -1, 0),
    (-1, 0, 2, 0, 1, 21, 0, -10, 0),
    (-1, 0, 0, 2, 1, 16, 0, -8, 0),
    (1, 0, 0, -2, 1, -13, 0, 7, 0),
    (-1, 0, 2, 2, 1, -10, 0, 5, 0),
    (1, 1, 0, -2, 0, -7, 0, 0, 0),
    (0, 1, 2, 0, 2, 7, 0, -3, 0),
    (0, -1, 2, 0, 2, -7, 0, 3, 0),
    (1, 0, 2, 2, 2, -8, 0, 3, 0),
    (1, 0, 0, 2, 0, 6, 0, 0, 0),
    (2, 0, 2, -2, 2, 6, 0, -3, 0),
    (0, 0, 0, 2, 1, -6, 0, 3, 0),
    (0, 0, 2, 2, 1, -7, 0, 3, 0),
    (1, 0, 2, -2, 1, 6, 0, -3, 0),
    (0, 0, 0, -2, 1, -5, 0, 3, 0),
    (1, -1, 0, 0, 0, 5, 0, 0, 0),
    (2, 0, 2, 0, 1, -5, 0, 3, 0),
    (0, 1, 0, -2, 0, -4, 0, 0, 0),
    (1, 0, -2, 0, 0, 4, 0, 0, 0),
    (0, 0, 0, 1, 0, -4, 0, 0, 0),
    (1, 1, 0, 0, 0, -3, 0, 0, 0),
    (1, 0, 2, 0, 0, 3, 0, 0, 0),
    (1, -1, 2, 0, 2, -3, 0, 1, 0),
    (-1, -1, 2, 2, 2, -3, 0, 1, 0),
    (-2, 0, 0, 0, 1, -2, 0, 1, 0),
    (3, 0, 2, 0, 2, -3, 0, 1, 0),
    (0, -1, 2, 2, 2, -3, 0, 1, 0),
    (1, 1, 2, 0, 2, 2, 0, -1, 0),
    (-1, 0, 2, -2, 1, -2, 0, 1, 0),
    (2, 0, 0, 0, 1, 2, 0, -1, 0),
    (1, 0, 0, 0, 2, -2, 0, 1, 0),
    (3, 0, 0, 0, 0, 2, 0, 0, 0),
    (0, 0, 2, 1, 2, 2, 0, -1, 0),
    (-1, 0, 0, 0, 2, 1, 0, -1, 0),
    (1, 0, 0, -4, 0, -1, 0, 0, 0),
    (-2, 0, 2, 2, 2, 1, 0, -1, 0),
    (-1, 0, 2, 4, 2, -2, 0, 1, 0),
    (2, 0, 0, -4, 0, -1, 0, 0, 0),
    (1, 1, 2, -2, 2, 1, 0, -1, 0),
    (1, 0, 2, 2, 1, -1, 0, 1, 0),
    (-2, 0, 2, 4, 2, -1, 0, 1, 0),
    (-1, 0, 4, 0, 2, 1, 0, 0, 0),
    (1, -1, 0, -2, 0, 1, 0, 0, 0),
    (2, 0, 2, -2, 1, 1, 0, -1, 0),
    (2, 0, 2, 2, 2, -1, 0, 0, 0),
    (1, 0, 0, 2, 1, -1, 0, 0, 0),
    (0, 0, 4, -2, 2, 1, 0, 0, 0),
    (3, 0, 2, -2, 2, 1, 0, 0, 0),
    (1, 0, 2, -2, 0, -1, 0, 0, 0),
    (0, 1, 2, 0, 1, 1, 0, 0, 0),
    (-1, -1, 0, 2, 1, 1, 0, 0, 0),
    (0, 0, -2, 0, 1, -1, 0, 0, 0),
    (0, 0, 2, -1, 2, -1, 0, 0, 0),
    (0, 1, 0, 2, 0, -1, 0, 0, 0),
    (1, 0, -2, -2, 0, -1, 0, 0, 0),
    (0, -1, 2, 0, 1, -1, 0, 0, 0),
    (1, 1, 0, -2, 1, -1, 0, 0, 0),
    (1, 0, -2, 2, 0, -1, 0, 0, 0),
    (2, 0, 0, 2, 0, 1, 0, 0, 0),
    (0, 0, 2, 4, 2, -1, 0, 0, 0),
    (0, 1, 0, 1, 0, 1, 0, 0, 0),
)


@dataclass(frozen=True)
class System:
    slug: str
    name: str
    kind: str
    source: str


SYSTEMS = (
    System("old-kp", "Old KP (Krishnamurti)", "swiss-sidereal", "Swiss Ephemeris"),
    System("kp-new", "KP New (VP291)", "swiss-sidereal", "Swiss Ephemeris"),
    System("nil-sayana", "Nil Ayanamsa (Sayana)", "tropical", "KP-Qt"),
    System("kp-ayanamsa", "KP Ayanamsa", "kp-closed-form", "KP-Qt"),
    System("kp-straight-line", "KP Straight Line", "kp-closed-form", "KP-Qt"),
    System("kp-straight-line-adjusted", "KP Straight Line (Adjusted)", "kp-closed-form", "KP-Qt"),
    System("lahiri", "Lahiri", "zero-point", "KP-Qt"),
    System("bv-raman", "B.V.Raman", "zero-point", "KP-Qt"),
    System("fagan-bradley", "Fagan Bradley", "zero-point", "KP-Qt"),
    System("yukteshwar", "Yukteshwar", "zero-point", "KP-Qt"),
    System("jn-bhasin", "J.N.Bhasin", "zero-point", "KP-Qt"),
    System("usha-shashi", "Usha Shashi", "zero-point", "KP-Qt"),
)

# KP-Qt's recorded human decision (CLAUDE.md "Variant decisions", 2026-11-17).
DEFAULT_AYANAMSA = "kp-straight-line-adjusted"


def system(slug: str) -> System:
    for candidate in SYSTEMS:
        if candidate.slug == slug:
            return candidate
    raise ValueError(f"unknown ayanamsa: {slug}")


def _norm360(value: float) -> float:
    value = math.fmod(value, 360.0)
    return value + 360.0 if value < 0 else value


def _is_leap(year: int) -> bool:
    if year < 1582:
        return year % 4 == 0
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _days_in_year(year: int) -> int:
    return 366 if _is_leap(year) else 365


def _days_from_anchor(civil: datetime) -> float:
    """Days from April 15 00:00 of the civil year to civil (negative before)."""
    month_lengths = (31, 29 if _is_leap(civil.year) else 28, 31, 30, 31, 30,
                     31, 31, 30, 31, 30, 31)
    day_of_year = civil.day + sum(month_lengths[: civil.month - 1])
    anchor = 31 + month_lengths[1] + 31 + 15
    fraction = (civil.hour + civil.minute / 60.0 + civil.second / 3600.0) / 24.0
    return float(day_of_year - anchor) + fraction


def _kp_frac_year(civil: datetime) -> float:
    delta = _days_from_anchor(civil)
    if delta >= 0.0:
        return float(civil.year) + delta / _days_in_year(civil.year)
    return float(civil.year) - (-delta) / _days_in_year(civil.year - 1)


def _kp_closed_form(slug: str, civil: datetime) -> float:
    if slug == "kp-straight-line":
        return (float(civil.year) - KP_EPOCH) * KP_RATE / 3600.0
    frac = _kp_frac_year(civil)
    if slug == "kp-straight-line-adjusted":
        return (frac - KP_EPOCH) * KP_RATE / 3600.0
    t = frac - KP_BASE_YEAR
    return ((t * KP_RATE + KP_OFFSET_ARCSEC) / 3600.0 + KP_CONST_DEG
            + t * t * KP_QUAD_ARCSEC / 3600.0)


def _delta_t(jd_ut: float) -> float:
    """NASA/Espenak-Meeus polynomial, as in astro::deltaT. Returns days."""
    year = 2000.0 + (jd_ut - J2000) / 365.25
    if year < 500.0:
        u = year / 100.0
        dt = (10583.6 - 1014.41 * u + 33.78311 * u * u - 5.952053 * u * u * u
              - 0.1798452 * u ** 4 + 0.022174192 * u ** 5 + 0.0090316521 * u ** 6)
    elif year < 1600.0:
        u = (year - 1000.0) / 100.0
        dt = (1574.2 - 556.01 * u + 71.23472 * u * u + 0.319781 * u * u * u
              - 0.8503463 * u ** 4 - 0.005050998 * u ** 5 + 0.0083572073 * u ** 6)
    elif year < 1700.0:
        t = year - 1600.0
        dt = 120.0 - 0.9808 * t - 0.01532 * t * t + t * t * t / 7129.0
    elif year < 1800.0:
        t = year - 1700.0
        dt = (8.83 + 0.1603 * t - 0.0059285 * t * t + 0.00013336 * t * t * t
              - t * t * t * t / 1174000.0)
    elif year < 1860.0:
        t = year - 1800.0
        dt = (13.72 - 0.332447 * t + 0.0068612 * t * t + 0.0041116 * t * t * t
              - 0.00037436 * t ** 4 + 0.0000121272 * t ** 5
              - 0.0000001699 * t ** 6 + 0.000000000875 * t ** 7)
    elif year < 1900.0:
        t = year - 1860.0
        dt = (7.62 + 0.5737 * t - 0.251754 * t * t + 0.01680668 * t * t * t
              - 0.0004473624 * t ** 4 + t ** 5 / 233174.0)
    elif year < 1920.0:
        t = year - 1900.0
        dt = (-2.79 + 1.494119 * t - 0.0598939 * t * t + 0.0061966 * t * t * t
              - 0.000197 * t ** 4)
    elif year < 1941.0:
        t = year - 1920.0
        dt = 21.20 + 0.84493 * t - 0.076100 * t * t + 0.0020936 * t * t * t
    elif year < 1961.0:
        t = year - 1950.0
        dt = 29.07 + 0.407 * t - t * t / 233.0 + t * t * t / 2547.0
    elif year < 1986.0:
        t = year - 1975.0
        dt = 45.45 + 1.067 * t - t * t / 260.0 - t * t * t / 718.0
    elif year < 2005.0:
        t = year - 2000.0
        dt = (63.86 + 0.3345 * t - 0.060374 * t * t + 0.0017275 * t * t * t
              + 0.000651814 * t ** 4 + 0.00002373599 * t ** 5)
    elif year < 2050.0:
        t = year - 2000.0
        dt = 62.92 + 0.32217 * t + 0.005589 * t * t
    else:
        u = (year - 1820.0) / 100.0
        dt = -20.0 + 32.0 * u * u
    return dt / 86400.0


def _jd_tt(jd_ut: float) -> float:
    return jd_ut + _delta_t(jd_ut)


def _mean_obliquity(jd_tt: float) -> float:
    """IAU mean obliquity of date in radians, as in astro::meanObliquity."""
    t_cent = (jd_tt - J2000) / 36525.0
    if abs(t_cent) < 2.0:
        eps = (((1.813e-3 * t_cent - 5.9e-4) * t_cent - 46.8150) * t_cent + 84381.448)
    else:
        t = t_cent / 10.0
        eps = (((((((((2.45e-10 * t + 5.79e-9) * t + 2.787e-7) * t + 7.12e-7) * t
                    - 3.905e-5) * t - 2.4967e-3) * t - 5.138e-3) * t + 1.99925) * t
                - 0.0155) * t - 468.093) * t + 84381.448
    return eps * DEG / 3600.0


def _mul_sin_cos(ss, cc, row):
    started = False
    sv = cv = 0.0
    for m in range(5):
        j = row[m]
        if j > 100:
            j = 0
        if not j:
            continue
        k = -j if j < 0 else j
        su = ss[m][k - 1]
        if j < 0:
            su = -su
        cu = cc[m][k - 1]
        if not started:
            sv, cv = su, cu
            started = True
        else:
            sw = su * cv + cu * sv
            cv = cu * cv - su * sv
            sv = sw
    return sv, cv


def _nutation(jd_tt: float) -> tuple[float, float]:
    """IAU 1980 nutation (dpsi, deps) in radians, as in astro::nutation."""
    t_cent = (jd_tt - J2000) / 36525.0
    t2 = t_cent * t_cent

    def arg(a, b, c, d):
        return _norm360((a + b * t_cent + (c + d * t_cent) * t2) / 3600.0) * DEG

    args = (
        arg(485866.733, 1717915922.633, 31.310, 0.064),
        arg(1287099.804, 129596581.224, -0.577, -0.012),
        arg(335778.877, 1739527263.137, -13.257, 0.011),
        arg(1072261.307, 1602961601.328, -6.891, 0.019),
        arg(450160.280, -6962890.539, 7.455, 0.008),
    )
    counts = (3, 2, 4, 4, 2)
    ss = []
    cc = []
    for k in range(5):
        su = math.sin(args[k])
        cu = math.cos(args[k])
        s_row = [su, 2.0 * su * cu]
        c_row = [cu, cu * cu - su * su]
        sv, cv = s_row[1], c_row[1]
        for _ in range(2, counts[k]):
            s_next = su * cv + cu * sv
            cv = cu * cv - su * sv
            sv = s_next
            s_row.append(sv)
            c_row.append(cv)
        ss.append(s_row)
        cc.append(c_row)

    c_sum = (-0.01742 * t_cent - 17.1996) * ss[4][0]
    d_sum = (0.00089 * t_cent + 9.2025) * cc[4][0]
    for row in NUTATION_TERMS:
        sv, cv = _mul_sin_cos(ss, cc, row)
        f = row[5] * 0.0001
        if row[6]:
            f += 0.00001 * t_cent * row[6]
        g = row[7] * 0.0001
        if row[8]:
            g += 0.00001 * t_cent * row[8]
        c_sum += f * sv
        d_sum += g * cv
    return DEG * c_sum / 3600.0, DEG * d_sum / 3600.0


def _nutation_lon_deg(jd_ut: float) -> float:
    dpsi, _ = _nutation(_jd_tt(jd_ut))
    return dpsi * RAD


def _precess(v: list[float], jd_tt: float, direction: int) -> None:
    """IAU 1976 precession between J2000 and jd_tt, in place, as in astro::precess."""
    if jd_tt == J2000:
        return
    t_cent = (jd_tt - J2000) / 36525.0
    zeta = ((0.017998 * t_cent + 0.30188) * t_cent + 2306.2181) * t_cent * DEG / 3600.0
    z = ((0.018203 * t_cent + 1.09468) * t_cent + 2306.2181) * t_cent * DEG / 3600.0
    theta = ((-0.041833 * t_cent - 0.42665) * t_cent + 2004.3109) * t_cent * DEG / 3600.0
    sinth, costh = math.sin(theta), math.cos(theta)
    sinz_big, cosz_big = math.sin(zeta), math.cos(zeta)
    sinz, cosz = math.sin(z), math.cos(z)
    a = cosz_big * costh
    b = sinz_big * costh
    if direction < 0:
        x = [
            (a * cosz - sinz_big * sinz) * v[0] - (b * cosz + cosz_big * sinz) * v[1]
            - sinth * cosz * v[2],
            (a * sinz + sinz_big * cosz) * v[0] - (b * sinz - cosz_big * cosz) * v[1]
            - sinth * sinz * v[2],
            cosz_big * sinth * v[0] - sinz_big * sinth * v[1] + costh * v[2],
        ]
    else:
        x = [
            (a * cosz - sinz_big * sinz) * v[0] + (a * sinz + sinz_big * cosz) * v[1]
            + cosz_big * sinth * v[2],
            -(b * cosz + cosz_big * sinz) * v[0] - (b * sinz - cosz_big * cosz) * v[1]
            - sinz_big * sinth * v[2],
            -sinth * cosz * v[0] - sinth * sinz * v[1] + costh * v[2],
        ]
    v[:] = x


def _coortrf(v: list[float], eps: float) -> None:
    s, c = math.sin(eps), math.cos(eps)
    y = v[1] * c + v[2] * s
    z = -v[1] * s + v[2] * c
    v[1] = y
    v[2] = z


def _zero_point_mean(jd_ut: float, slug: str) -> float:
    t0, ayan_t0 = ZERO_POINTS[slug]
    tt = _jd_tt(jd_ut)
    x = [1.0, 0.0, 0.0]
    if tt != J2000:
        _precess(x, tt, +1)
    _precess(x, t0, -1)
    _coortrf(x, _mean_obliquity(t0))
    lon = math.atan2(x[1], x[0]) * RAD
    return _norm360(-(lon - ayan_t0))


def _ut_civil(jd_ut: float) -> datetime:
    """UT calendar date and time of jd_ut. KP-Qt uses this when no KP date is set."""
    try:
        return (datetime(2000, 1, 1, 12) + timedelta(days=jd_ut - J2000)).replace(microsecond=0)
    except (OverflowError, ValueError) as exc:
        raise ValueError("jd_ut is outside the datetime range") from exc


def kp_qt_values(slug: str, jd_ut: float, civil: datetime | None) -> tuple[float, float]:
    """Return (mean ayanamsa, sidereal offset) in degrees for a KP-Qt system.

    The sidereal offset is what KP-Qt subtracts from tropical longitude: mean plus
    IAU 1980 nutation in longitude, except Nil Ayanamsa, where it is 0. KP closed
    forms use the civil local date and time. Without civil they use the UT
    calendar date and time of jd_ut, as KP-Qt does when no KP date is set.
    """
    item = system(slug)
    if item.kind == "swiss-sidereal":
        raise ValueError(f"{item.name} is computed by Swiss Ephemeris, not KP-Qt")
    if item.kind == "tropical":
        return 0.0, 0.0
    if not math.isfinite(jd_ut):
        raise ValueError("jd_ut must be finite")
    if item.kind == "kp-closed-form":
        mean = _kp_closed_form(slug, civil if civil is not None else _ut_civil(jd_ut))
    else:
        mean = _zero_point_mean(jd_ut, slug)
    return mean, mean + _nutation_lon_deg(jd_ut)
