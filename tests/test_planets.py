import unittest
from datetime import datetime, timezone

import swisseph as swe

from datetimelocation import utc_to_julian_day
from planets import GRAHAS, ayanamsa_degrees, planetary_positions


UTC = timezone.utc
JD_2006 = 2453736.5  # 2006-01-01 00:00 UT
JD_1900 = 2415020.5  # 1900-01-01 00:00 UT


def monthly_julian_days():
    for year in range(2000, 2031):
        for month in range(1, 13):
            yield utc_to_julian_day(datetime(year, month, 1, tzinfo=UTC))


class PlanetTests(unittest.TestCase):
    def test_sun_tropical_longitude_reference(self):
        sun = planetary_positions(JD_2006)["planets"]["Sun"]
        self.assertAlmostEqual(sun["tropical_longitude"], 280.42, delta=0.01)

    def test_old_kp_ayanamsa_matches_table_epoch(self):
        self.assertAlmostEqual(ayanamsa_degrees(JD_1900, "old-kp"), 22.363889, delta=0.01)

    def test_kp_new_ayanamsa_is_near_zero_at_its_epoch(self):
        # Julian calendar, 291 CE; the Swiss Ephemeris docs give t0 as 04:02:45 UT
        jd = swe.julday(291, 3, 21, 4 + 2 / 60 + 45 / 3600, 0)
        self.assertAlmostEqual(ayanamsa_degrees(jd, "kp-new"), 0, delta=0.01)

    def test_kp_new_differs_from_old_kp(self):
        difference = ayanamsa_degrees(JD_2006, "kp-new") - ayanamsa_degrees(JD_2006, "old-kp")
        self.assertAlmostEqual(difference, 0.0201, delta=0.0005)

    def test_tropical_longitudes_and_speeds_match_swiss_ephemeris(self):
        planets = planetary_positions(JD_2006)["planets"]
        for name, body in GRAHAS:
            with self.subTest(planet=name):
                values, _ = swe.calc_ut(JD_2006, body, swe.FLG_MOSEPH | swe.FLG_SPEED)
                self.assertAlmostEqual(planets[name]["tropical_longitude"], values[0] % 360, places=9)
                self.assertAlmostEqual(planets[name]["speed"], values[3], places=9)

    def test_sidereal_is_tropical_minus_ayanamsa(self):
        for ayanamsa in ("old-kp", "kp-new"):
            with self.subTest(ayanamsa=ayanamsa):
                result = planetary_positions(JD_2006, ayanamsa=ayanamsa)
                offset = ayanamsa_degrees(JD_2006, ayanamsa)
                self.assertEqual(result["ayanamsa"], ayanamsa)
                self.assertEqual(result["ayanamsa_degrees"], offset)
                for name, planet in result["planets"].items():
                    self.assertAlmostEqual(
                        planet["sidereal_longitude"],
                        (planet["tropical_longitude"] - offset) % 360,
                        places=9,
                        msg=name,
                    )

    def test_ketu_is_opposite_rahu(self):
        planets = planetary_positions(JD_2006)["planets"]
        self.assertAlmostEqual(
            planets["Ketu"]["tropical_longitude"],
            (planets["Rahu"]["tropical_longitude"] + 180) % 360,
            places=9,
        )
        self.assertEqual(planets["Ketu"]["speed"], planets["Rahu"]["speed"])
        self.assertEqual(planets["Ketu"]["retrograde"], planets["Rahu"]["retrograde"])

    def test_retrograde_flag_follows_speed(self):
        planets = planetary_positions(JD_2006)["planets"]
        for name, planet in planets.items():
            with self.subTest(planet=name):
                self.assertEqual(planet["retrograde"], planet["speed"] < 0)

    def test_mean_node_is_always_retrograde(self):
        for jd in monthly_julian_days():
            with self.subTest(jd=jd):
                self.assertTrue(planetary_positions(jd)["planets"]["Rahu"]["retrograde"])

    def test_sun_and_moon_are_never_retrograde(self):
        for jd in monthly_julian_days():
            planets = planetary_positions(jd)["planets"]
            with self.subTest(jd=jd):
                self.assertFalse(planets["Sun"]["retrograde"])
                self.assertFalse(planets["Moon"]["retrograde"])

    def test_true_node_differs_from_mean_node(self):
        gaps = []
        for jd in monthly_julian_days():
            mean = planetary_positions(jd, node="mean")["planets"]["Rahu"]["tropical_longitude"]
            true = planetary_positions(jd, node="true")["planets"]["Rahu"]["tropical_longitude"]
            gap = abs(mean - true) % 360
            gaps.append(min(gap, 360 - gap))
        # The true node wobbles about 1.9 degrees either side of the mean node in this span.
        self.assertLess(max(gaps), 2.0)
        self.assertGreater(max(gaps), 0.1)

    def test_invalid_settings_and_range_raise_value_error(self):
        with self.assertRaisesRegex(ValueError, "node"):
            planetary_positions(JD_2006, node="south")
        with self.assertRaisesRegex(ValueError, "ayanamsa"):
            planetary_positions(JD_2006, ayanamsa="not-a-system")
        with self.assertRaisesRegex(ValueError, "Moshier"):
            planetary_positions(5373484.5)
        with self.assertRaisesRegex(ValueError, "Moshier"):
            ayanamsa_degrees(float("nan"), "kp-new")


if __name__ == "__main__":
    unittest.main()
