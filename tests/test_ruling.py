import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

from datetimelocation import julian_day_to_utc
from ruling import DAY_LORDS, day_of, ruling_planets, sunrise_jd


ZONE = "Asia/Kuala_Lumpur"
SETAPAK = (3.207, 101.727)


def _planet(sign, star_lord="Ketu", sub_lord="Ketu", sign_lord="Mars"):
    return {"sign": sign, "star_lord": star_lord, "sub_lord": sub_lord, "sign_lord": sign_lord}


def _planets(**overrides):
    planets = {name: _planet("Aries") for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")}
    planets["Rahu"] = _planet("Taurus")
    planets["Ketu"] = _planet("Libra")
    for name, values in overrides.items():
        planets[name].update(values)
    return planets


class DayLordTests(unittest.TestCase):
    def test_day_lords_run_from_monday_to_sunday(self):
        self.assertEqual(DAY_LORDS, ("Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun"))

    def test_moment_before_sunrise_takes_the_previous_weekday(self):
        lord, _ = day_of(datetime(1992, 3, 11, 6, 13, 30), ZONE, *SETAPAK)
        self.assertEqual(lord, DAY_LORDS[date(1992, 3, 10).weekday()])
        self.assertEqual(lord, "Mars")

    def test_moment_after_sunrise_keeps_the_date_and_runs_to_the_next_sunrise(self):
        lord, _ = day_of(datetime(1992, 3, 11, 20, 0), ZONE, *SETAPAK)
        self.assertEqual(lord, DAY_LORDS[date(1992, 3, 11).weekday()])
        self.assertEqual(lord, "Mercury")


class SunriseTests(unittest.TestCase):
    def test_sunrise_at_setapak_is_in_the_early_morning(self):
        jd = sunrise_jd(date(1992, 3, 11), ZONE, *SETAPAK)
        local = julian_day_to_utc(jd).astimezone(ZoneInfo(ZONE))
        self.assertGreaterEqual(local.hour * 60 + local.minute, 6 * 60 + 30)
        self.assertLessEqual(local.hour * 60 + local.minute, 7 * 60 + 30)

    def test_next_sunrise_is_about_a_day_later(self):
        first = sunrise_jd(date(1992, 3, 11), ZONE, *SETAPAK)
        second = sunrise_jd(date(1992, 3, 12), ZONE, *SETAPAK)
        self.assertAlmostEqual(second - first, 1.0, delta=0.01)

    def test_a_date_without_sunrise_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no sunrise"):
            sunrise_jd(date(1992, 12, 21), "Europe/Oslo", 80.0, 10.0)


class RulingPlanetTests(unittest.TestCase):
    def test_factors_are_in_the_listed_order(self):
        planets = _planets(Moon={"star_lord": "Venus", "sign_lord": "Saturn"})
        ascendant = {"star_lord": "Sun", "sign_lord": "Jupiter", "sub_lord": "Mars"}
        result = ruling_planets(planets, ascendant, "Mercury")
        self.assertEqual(
            list(result["factors"]),
            ["lagna_star_lord", "lagna_sign_lord", "moon_star_lord", "moon_sign_lord", "day_lord"],
        )
        self.assertEqual(result["ruling_planets"], ["Sun", "Jupiter", "Venus", "Saturn", "Mercury"])

    def test_sub_lords_are_added_only_on_request(self):
        planets = _planets(Moon={"sub_lord": "Rahu"})
        ascendant = {"star_lord": "Sun", "sign_lord": "Jupiter", "sub_lord": "Mars"}
        without = ruling_planets(planets, ascendant, "Mercury")
        with_sub = ruling_planets(planets, ascendant, "Mercury", with_sub=True)
        self.assertNotIn("lagna_sub_lord", without["factors"])
        self.assertEqual(with_sub["factors"]["lagna_sub_lord"], "Mars")
        self.assertEqual(with_sub["factors"]["moon_sub_lord"], "Rahu")

    def test_a_node_sharing_a_sign_with_a_ruling_planet_is_an_agent(self):
        planets = _planets(
            Moon={"star_lord": "Venus", "sign_lord": "Saturn"},
            Venus={"sign": "Scorpio"},
            Ketu={"sign": "Scorpio"},
        )
        ascendant = {"star_lord": "Sun", "sign_lord": "Jupiter", "sub_lord": "Mars"}
        result = ruling_planets(planets, ascendant, "Mercury")
        self.assertEqual(result["node_agents"], [{"node": "Ketu", "shares_sign_with": ["Venus"]}])
        self.assertIn("Ketu", result["ruling_planets"])

    def test_a_node_in_a_different_sign_is_not_an_agent(self):
        ascendant = {"star_lord": "Sun", "sign_lord": "Jupiter", "sub_lord": "Mars"}
        result = ruling_planets(_planets(), ascendant, "Mercury")
        self.assertEqual(result["node_agents"], [])
        self.assertNotIn("Rahu", result["ruling_planets"])

    def test_a_node_that_is_already_a_ruling_planet_is_not_repeated(self):
        ascendant = {"star_lord": "Rahu", "sign_lord": "Jupiter", "sub_lord": "Mars"}
        result = ruling_planets(_planets(Rahu={"sign": "Taurus"}), ascendant, "Mercury")
        self.assertEqual(result["ruling_planets"].count("Rahu"), 1)
        self.assertEqual(result["node_agents"], [])


if __name__ == "__main__":
    unittest.main()
