import json
import unittest
from pathlib import Path

import swisseph as swe

from chart import add_houses, chart_values, house_of
from zodiac import VIMSHOTTARI_ORDER, VIMSHOTTARI_YEARS, lords_at
from planets import ayanamsa_degrees


FIXTURES = Path(__file__).parent / "fixtures"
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


def _cusps(starts):
    return [
        {"house": house, "sidereal_longitude": start, "sign_lord": "Mars"}
        for house, start in enumerate(starts, start=1)
    ]


class HouseTests(unittest.TestCase):
    def test_cusp_belongs_to_its_house_and_the_longitude_before_it_does_not(self):
        cusps = _cusps([10 * house for house in range(12)])
        self.assertEqual(house_of(20.0, cusps), 3)
        self.assertEqual(house_of(19.999, cusps), 2)

    def test_house_twelve_wraps_past_360_to_the_first_cusp(self):
        cusps = _cusps([5 + 30 * house for house in range(12)])
        self.assertEqual(house_of(340.0, cusps), 12)
        self.assertEqual(house_of(4.999, cusps), 12)
        self.assertEqual(house_of(5.0, cusps), 1)

    def test_longitude_360_is_the_same_point_as_zero(self):
        cusps = _cusps([5 + 30 * house for house in range(12)])
        self.assertEqual(house_of(360.0, cusps), house_of(0.0, cusps))

    def test_seven_grahas_own_every_house_exactly_once(self):
        chart = chart_values(JD_2006, 13.0, 80.0, "lahiri")
        planets = {
            name: {"sidereal_longitude": longitude}
            for name, longitude in zip(
                ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"),
                (10.0, 40.0, 80.0, 120.0, 160.0, 200.0, 240.0, 280.0, 320.0),
            )
        }
        add_houses(planets, chart["house_cusps"])
        owned = sorted(house for planet in planets.values() for house in planet["houses_owned"])
        self.assertEqual(owned, list(range(1, 13)))
        self.assertEqual(planets["Rahu"]["houses_owned"], [])
        self.assertEqual(planets["Ketu"]["houses_owned"], [])


class HousesGoldenTests(unittest.TestCase):
    def test_cusps_ascendant_and_mc_match_kp_qt(self):
        charts = json.loads((FIXTURES / "houses_golden.json").read_text())["charts"]
        for golden in charts:
            name = "lahiri" if golden["ayanamsa"] == "lahiri" else "old-kp"
            # Old KP matches KP-Qt exactly. Lahiri differs by under 0.25 arcsec.
            tolerance = 0.25 / 3600 if name == "lahiri" else 1e-6
            with self.subTest(chart=golden["id"]):
                chart = chart_values(golden["jd_ut"], golden["lat"], golden["lon"], name)
                self.assertAlmostEqual(
                    chart["ascendant"]["sidereal_longitude"], golden["asc"], delta=tolerance
                )
                self.assertAlmostEqual(
                    chart["mc"]["sidereal_longitude"], golden["mc"], delta=tolerance
                )
                for ours, theirs in zip(chart["house_cusps"], golden["cusps"]):
                    self.assertAlmostEqual(
                        ours["sidereal_longitude"], theirs, delta=tolerance
                    )

    def test_golden_bodies_fall_in_houses_of_kp_qt_cusps(self):
        charts = json.loads((FIXTURES / "houses_golden.json").read_text())["charts"]
        for golden in charts:
            cusps = _cusps(golden["cusps"])
            for body, longitude in golden["bodies"].items():
                with self.subTest(chart=golden["id"], body=body):
                    self.assertIn(house_of(longitude, cusps), range(1, 13))


if __name__ == "__main__":
    unittest.main()
