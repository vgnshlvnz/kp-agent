import unittest

import swisseph as swe

from chart import chart_values
from zodiac import VIMSHOTTARI_ORDER, VIMSHOTTARI_YEARS, lords_at
from planets import ayanamsa_degrees


JD_2006 = 2453736.5  # 2006-01-01 00:00 UT
NAKSHATRA_SPAN = 360 / 27


def sub_lord(longitude):
    return lords_at(longitude)["sub_lord"]


class SubLordTests(unittest.TestCase):
    def test_each_nakshatra_starts_with_its_own_lord(self):
        for nakshatra in range(27):
            with self.subTest(nakshatra=nakshatra):
                longitude = nakshatra * NAKSHATRA_SPAN + 0.001
                self.assertEqual(sub_lord(longitude), VIMSHOTTARI_ORDER[nakshatra % 9])

    def test_sub_boundaries_in_the_first_nakshatra(self):
        # Ketu 7, Venus 20, Sun 6 years out of 120: boundaries at 3.0 and 3.6667 degrees
        self.assertEqual(sub_lord(0.77), "Ketu")
        self.assertEqual(sub_lord(0.79), "Venus")
        self.assertEqual(sub_lord(2.99), "Venus")
        self.assertEqual(sub_lord(3.01), "Sun")
        self.assertEqual(sub_lord(3.6), "Sun")
        self.assertEqual(sub_lord(3.7), "Moon")

    def test_proportions_sum_to_120_years(self):
        self.assertEqual(sum(VIMSHOTTARI_YEARS.values()), 120)

    def test_every_lord_appears_across_the_circle(self):
        seen = {sub_lord(step / 100) for step in range(36000)}
        self.assertEqual(seen, set(VIMSHOTTARI_ORDER))

    def test_wraps_at_360_degrees(self):
        self.assertEqual(sub_lord(360.001), sub_lord(0.001))


class ChartTests(unittest.TestCase):
    def test_placidus_first_and_tenth_cusps_are_ascendant_and_mc(self):
        cusps, ascmc = swe.houses(JD_2006, 13.0, 80.0, b"P")
        chart = chart_values(JD_2006, 13.0, 80.0, "old-kp")
        self.assertEqual(len(chart["house_cusps"]), 12)
        self.assertAlmostEqual(chart["ascendant"]["tropical_longitude"], ascmc[0], places=9)
        self.assertAlmostEqual(chart["house_cusps"][0]["tropical_longitude"], ascmc[0], places=9)
        self.assertAlmostEqual(chart["house_cusps"][9]["tropical_longitude"], ascmc[1], places=9)

    def test_sidereal_cusps_subtract_the_ayanamsa(self):
        chart = chart_values(JD_2006, 13.0, 80.0, "kp-new")
        offset = ayanamsa_degrees(JD_2006, "kp-new")
        for point in [chart["ascendant"], *chart["house_cusps"]]:
            with self.subTest(point=point):
                self.assertAlmostEqual(
                    point["sidereal_longitude"],
                    (point["tropical_longitude"] - offset) % 360,
                    places=9,
                )
                self.assertEqual(point["sub_lord"], sub_lord(point["sidereal_longitude"]))

    def test_latitude_limit_is_enforced(self):
        chart_values(JD_2006, 66.5, 0.0)
        chart_values(JD_2006, -66.5, 0.0)
        with self.assertRaisesRegex(ValueError, "latitude"):
            chart_values(JD_2006, 67.0, 0.0)
        with self.assertRaisesRegex(ValueError, "latitude"):
            chart_values(JD_2006, float("nan"), 0.0)

    def test_longitude_range_is_enforced(self):
        with self.assertRaisesRegex(ValueError, "longitude"):
            chart_values(JD_2006, 13.0, 181.0)


if __name__ == "__main__":
    unittest.main()
