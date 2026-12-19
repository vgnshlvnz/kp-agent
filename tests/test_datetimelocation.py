import math
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfoNotFoundError

from datetimelocation import (
    AmbiguousLocalTimeError,
    NonexistentLocalTimeError,
    julian_day_to_utc,
    local_mean_sidereal_time,
    local_to_utc,
    mean_obliquity,
    utc_to_julian_day,
)


UTC = timezone.utc


class CivilTimeTests(unittest.TestCase):
    def test_historical_offsets_and_date_rollover(self):
        self.assertEqual(
            local_to_utc(datetime(1981, 6, 1, 3), "Asia/Kuala_Lumpur"),
            datetime(1981, 5, 31, 19, 30, tzinfo=UTC),
        )
        self.assertEqual(
            local_to_utc(datetime(1982, 6, 1, 3), "Asia/Kuala_Lumpur"),
            datetime(1982, 5, 31, 19, tzinfo=UTC),
        )
        self.assertEqual(
            local_to_utc(datetime(1900, 1, 1, 12), "Asia/Kolkata"),
            datetime(1900, 1, 1, 6, 38, 50, tzinfo=UTC),
        )

    def test_fold_requires_selection(self):
        birth = datetime(2021, 11, 7, 1, 30)
        with self.assertRaises(AmbiguousLocalTimeError):
            local_to_utc(birth, "America/New_York")
        self.assertEqual(
            local_to_utc(birth, "America/New_York", fold=0),
            datetime(2021, 11, 7, 5, 30, tzinfo=UTC),
        )
        self.assertEqual(
            local_to_utc(birth, "America/New_York", fold=1),
            datetime(2021, 11, 7, 6, 30, tzinfo=UTC),
        )

    def test_gaps_and_invalid_inputs(self):
        with self.assertRaises(NonexistentLocalTimeError):
            local_to_utc(datetime(2021, 3, 14, 2, 30), "America/New_York")
        with self.assertRaises(NonexistentLocalTimeError):
            local_to_utc(datetime(2011, 12, 30, 12), "Pacific/Apia", fold=0)
        with self.assertRaises(ZoneInfoNotFoundError):
            local_to_utc(datetime(2000, 1, 1), "Unknown/Place")
        with self.assertRaises(ValueError):
            local_to_utc(datetime(2000, 1, 1, tzinfo=UTC), "UTC")
        with self.assertRaises(ValueError):
            local_to_utc(datetime(2000, 1, 1), "UTC", fold=2)


class JulianDayTests(unittest.TestCase):
    def test_known_dates_and_round_trip(self):
        self.assertEqual(utc_to_julian_day(datetime(2000, 1, 1, 12, tzinfo=UTC)), 2451545.0)
        self.assertEqual(utc_to_julian_day(datetime(1987, 1, 27, tzinfo=UTC)), 2446822.5)
        moment = datetime(1965, 2, 3, 4, 5, 6, 123456, tzinfo=UTC)
        converted = julian_day_to_utc(utc_to_julian_day(moment))
        self.assertLess(abs(converted - moment), timedelta(microseconds=50))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            utc_to_julian_day(datetime(2000, 1, 1))
        with self.assertRaises(ValueError):
            utc_to_julian_day(datetime(2000, 1, 1, tzinfo=timezone(timedelta(hours=1))))
        for value in (float("nan"), float("inf"), 1e30):
            with self.subTest(value=value), self.assertRaises(ValueError):
                julian_day_to_utc(value)


class AstronomyTests(unittest.TestCase):
    def test_iau_2006_sidereal_reference_and_longitude(self):
        jd = 2453736.5
        expected_hours = 1.754174971870091203 * 12 / math.pi
        greenwich = local_mean_sidereal_time(jd, 0, jd_tt=jd)
        self.assertAlmostEqual(greenwich, expected_hours, delta=1e-9)
        self.assertAlmostEqual(local_mean_sidereal_time(jd, 150), (greenwich + 10) % 24)
        self.assertAlmostEqual(local_mean_sidereal_time(jd, -150), (greenwich - 10) % 24)

    def test_civil_time_to_sidereal_reference(self):
        utc = local_to_utc(datetime(2006, 1, 1, 8), "Asia/Kuala_Lumpur")
        jd = utc_to_julian_day(utc)
        expected_hours = 1.754174971870091203 * 12 / math.pi
        self.assertAlmostEqual(local_mean_sidereal_time(jd, 0), expected_hours, delta=1e-9)
        self.assertGreater(
            abs(local_mean_sidereal_time(jd, 0, jd_tt=jd + 0.5) - expected_hours),
            1e-8,
        )

    def test_iau_2006_mean_obliquity_reference(self):
        expected_degrees = math.degrees(0.4090749229387258204)
        self.assertAlmostEqual(mean_obliquity(2454388.5), expected_degrees, delta=1e-11)

    def test_invalid_astronomical_values(self):
        for longitude in (-181, 181, float("nan")):
            with self.subTest(longitude=longitude), self.assertRaises(ValueError):
                local_mean_sidereal_time(2451545.0, longitude)
        with self.assertRaises(ValueError):
            local_mean_sidereal_time(float("inf"), 0)
        with self.assertRaises(ValueError):
            local_mean_sidereal_time(2451545.0, 0, jd_tt=float("nan"))
        with self.assertRaises(ValueError):
            mean_obliquity(float("nan"))
        with self.assertRaises(ValueError):
            mean_obliquity(1e308)


if __name__ == "__main__":
    unittest.main()
