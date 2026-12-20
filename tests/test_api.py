import json
import re
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

import api
from api import find_place, kp_chart, kp_dasha, kp_ruling_planets, kp_running, kp_significators
from datetimelocation import julian_day_to_utc


LOCAL = "2000-01-01T12:00:00"
ZONE = "Asia/Kuala_Lumpur"
PLACE = {"place": "Kuala Lumpur", "country": "MY"}
COORDINATES = {"latitude": 3.0, "longitude": 101.7, "zone": ZONE}
NEW_YORK = {"latitude": 40.7, "longitude": -74.0, "zone": "America/New_York"}
FALL_BACK = "2021-11-07T01:30:00"
SPRING_FORWARD = "2021-03-14T02:30:00"
AT = "2010-06-01T12:00:00"
PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
POINT_KEYS = ["sign", "degree", "sign_lord", "star", "star_lord", "sub_lord", "sub_sub_lord"]
LOCATION_KEYS = ["latitude", "longitude", "zone", "place", "country"]
BANNED_KEY_PARTS = ("longitude", "tropical", "sidereal", "speed", "jd")
LEAKED_TEXT = ("Traceback", ".py", ".se1", "TZPATH", "/etc", "passwd", "/usr", "/secret", "jd_", "--")
DEGREE = re.compile(r"^([0-9]|[12][0-9])°[0-5][0-9]'[0-5][0-9]\"$")
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
NOON_JD = 2451544.6666666665  # 2000-01-01T12:00:00 in Asia/Kuala_Lumpur, which lands at 11:59:59.999987


def _paths(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield path + (key,)
            yield from _paths(item, path + (key,))
    elif isinstance(value, list):
        for item in value:
            yield from _paths(item, path)


def _results():
    return {
        "kp_chart": kp_chart(LOCAL, **PLACE),
        "kp_significators": kp_significators(LOCAL, **PLACE),
        "kp_dasha": kp_dasha(LOCAL, **PLACE),
        "kp_running": kp_running(LOCAL, at=AT, **PLACE),
        "kp_ruling_planets": kp_ruling_planets(AT, with_sub=True, **PLACE),
        "find_place": find_place("Kuala Lumpur", "MY"),
    }


class RejectionMixin:
    def assertRejected(self, call, message):
        with self.assertRaisesRegex(ValueError, message) as caught:
            call()
        text = str(caught.exception)
        for leak in LEAKED_TEXT:
            self.assertNotIn(leak, text)


class OutputShapeMixin(RejectionMixin):
    def assertCompact(self, result):
        for path in _paths(result):
            key = path[-1]
            self.assertIsInstance(key, str, path)
            if path == ("location", "longitude"):
                continue
            for part in BANNED_KEY_PARTS:
                self.assertNotIn(part, key.lower(), path)

    def assertPoint(self, point, extra=()):
        self.assertEqual(list(point), POINT_KEYS + list(extra))
        self.assertRegex(point["degree"], DEGREE)

    def assertHeader(self, result, node="mean", ayanamsa="kp-straight-line-adjusted"):
        self.assertEqual(list(result)[:2], ["settings", "location"])
        self.assertEqual(list(result["settings"]), ["node", "ayanamsa", "ayanamsa_degrees"])
        self.assertEqual(result["settings"]["node"], node)
        self.assertEqual(result["settings"]["ayanamsa"], ayanamsa)
        self.assertIsInstance(result["settings"]["ayanamsa_degrees"], float)
        self.assertEqual(list(result["location"]), LOCATION_KEYS)


class ChartTests(OutputShapeMixin, unittest.TestCase):
    def test_chart_has_planets_ascendant_cusps_and_relations(self):
        result = kp_chart(LOCAL, **PLACE)
        self.assertHeader(result)
        self.assertEqual(
            list(result)[2:],
            ["local", "planets", "ascendant", "cusps", "conjunctions", "aspects", "node_agents"],
        )
        self.assertEqual(list(result["planets"]), PLANETS)
        for planet in result["planets"].values():
            self.assertPoint(planet, ("house", "houses_owned", "retrograde"))
        self.assertPoint(result["ascendant"])
        self.assertEqual([cusp["house"] for cusp in result["cusps"]], list(range(1, 13)))
        for cusp in result["cusps"]:
            self.assertEqual(list(cusp)[0], "house")
            self.assertPoint({key: cusp[key] for key in POINT_KEYS})
        self.assertEqual(result["ascendant"], {key: result["cusps"][0][key] for key in POINT_KEYS})
        self.assertEqual(list(result["node_agents"]), ["Rahu", "Ketu"])
        self.assertCompact(result)

    def test_place_is_echoed_with_its_coordinates_and_zone(self):
        location = kp_chart(LOCAL, **PLACE)["location"]
        self.assertEqual(location["place"], "Kuala Lumpur")
        self.assertEqual(location["country"], "MY")
        self.assertEqual(location["zone"], ZONE)
        self.assertAlmostEqual(location["latitude"], 3.14, delta=0.01)

    def test_place_gives_the_same_chart_as_its_coordinates(self):
        found = find_place("Kuala Lumpur", "MY")
        by_place = kp_chart(LOCAL, **PLACE)
        by_coordinates = kp_chart(
            LOCAL, latitude=found["latitude"], longitude=found["longitude"], zone=found["timezone"]
        )
        self.assertEqual(by_coordinates["location"]["place"], None)
        del by_place["location"], by_coordinates["location"]
        self.assertEqual(by_place, by_coordinates)

    def test_zone_overrides_the_place_zone(self):
        result = kp_chart(LOCAL, zone="UTC", **PLACE)
        self.assertEqual(result["location"]["zone"], "UTC")
        self.assertEqual(result["local"], "2000-01-01T12:00:00+00:00")

    def test_default_settings_are_echoed(self):
        result = kp_chart(LOCAL, **COORDINATES)
        self.assertHeader(result)
        self.assertAlmostEqual(result["settings"]["ayanamsa_degrees"], 23.84, delta=0.01)

    def test_other_settings_are_echoed_and_change_the_ayanamsa(self):
        default = kp_chart(LOCAL, **COORDINATES)
        other = kp_chart(LOCAL, node="true", ayanamsa="lahiri", **COORDINATES)
        self.assertHeader(other, node="true", ayanamsa="lahiri")
        self.assertNotEqual(
            other["settings"]["ayanamsa_degrees"], default["settings"]["ayanamsa_degrees"]
        )

    def test_repeated_time_needs_fold(self):
        self.assertRejected(
            lambda: kp_chart(FALL_BACK, **NEW_YORK),
            "local 2021-11-07T01:30:00 is ambiguous in America/New_York, where the clock "
            "repeated it; pass fold=0 or fold=1",
        )

    def test_fold_picks_the_earlier_or_the_later_time(self):
        earlier = kp_chart(FALL_BACK, fold=0, **NEW_YORK)["local"]
        later = kp_chart(FALL_BACK, fold=1, **NEW_YORK)["local"]
        self.assertEqual(earlier, "2021-11-07T01:30:00-04:00")
        self.assertEqual(later, "2021-11-07T01:30:00-05:00")

    def test_skipped_time_is_rejected(self):
        self.assertRejected(
            lambda: kp_chart(SPRING_FORWARD, **NEW_YORK),
            "local 2021-03-14T02:30:00 does not exist in America/New_York, where the clock "
            "skipped it; pass a time before or after the gap",
        )

    def test_place_beyond_placidus_latitude_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "latitude must be"):
            kp_chart(LOCAL, place="Tromsø")


class SignificatorTests(OutputShapeMixin, unittest.TestCase):
    def test_significators_have_planet_view_house_grades_cusps_and_node_agents(self):
        result = kp_significators(LOCAL, **COORDINATES)
        self.assertHeader(result)
        self.assertEqual(list(result)[2:], ["local", "planets", "houses", "cusps", "node_agents"])
        self.assertEqual(list(result["planets"]), PLANETS)
        self.assertEqual(
            list(result["planets"]["Sun"]),
            ["star_lord", "occupied_by_star_lord", "occupies", "owned_by_star_lord", "owns"],
        )
        self.assertEqual(list(result["houses"]), [str(house) for house in range(1, 13)])
        self.assertEqual(list(result["houses"]["1"]), ["owner", "A", "B", "C", "D"])
        self.assertEqual(list(result["cusps"]), [str(house) for house in range(1, 13)])
        self.assertEqual(list(result["cusps"]["1"]), ["sub_lord", "signifies"])
        self.assertEqual(list(result["node_agents"]), ["Rahu", "Ketu"])
        self.assertCompact(result)


class DashaTests(OutputShapeMixin, unittest.TestCase):
    def test_default_window_at_depth_two_runs_from_birth(self):
        result = kp_dasha(LOCAL, **PLACE)
        self.assertHeader(result)
        self.assertEqual(list(result)[2:], ["birth", "balance", "window", "depth", "periods"])
        self.assertEqual(result["birth"], "2000-01-01T12:00:00+08:00")
        self.assertEqual(result["window"]["start"], result["birth"])
        self.assertEqual(result["depth"], 2)
        self.assertEqual({row["level"] for row in result["periods"]}, {"dasha", "bhukti"})
        for row in result["periods"]:
            self.assertEqual(list(row), ["level", "lord", "start", "end"])
            self.assertRegex(row["start"], TIMESTAMP)
        self.assertEqual(result["balance"]["star_lord"], result["periods"][0]["lord"])
        self.assertCompact(result)

    def test_zone_alone_is_enough(self):
        result = kp_dasha(LOCAL, zone=ZONE, depth=1)
        self.assertEqual(
            result["location"],
            {"latitude": None, "longitude": None, "zone": ZONE, "place": None, "country": None},
        )
        self.assertEqual(result["periods"], kp_dasha(LOCAL, depth=1, **PLACE)["periods"])

    def test_depth_four_in_a_narrow_window_succeeds(self):
        result = kp_dasha(
            LOCAL, zone=ZONE, depth=4, start="2010-01-01T00:00:00", end="2011-01-01T00:00:00"
        )
        self.assertIn("sookshma", {row["level"] for row in result["periods"]})
        self.assertLessEqual(len(result["periods"]), api.MAX_DASHA_ROWS)
        self.assertEqual(result["window"]["end"], "2011-01-01T00:00:00+08:00")

    def test_too_many_rows_are_rejected_not_truncated(self):
        with self.assertRaisesRegex(ValueError, "over the limit of 1000; narrow start and end, or lower depth"):
            kp_dasha(LOCAL, zone=ZONE, depth=4)

    def test_window_outside_the_lifetime_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "start must lie between birth and 120 years after birth"):
            kp_dasha(LOCAL, zone=ZONE, start="1999-12-31T12:00:00")
        with self.assertRaisesRegex(ValueError, "end must lie between birth and 120 years after birth"):
            kp_dasha(LOCAL, zone=ZONE, end="2121-01-01T00:00:00")

    def test_end_before_start_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "end must not be before start"):
            kp_dasha(LOCAL, zone=ZONE, start="2010-01-01T00:00:00", end="2009-01-01T00:00:00")

    def test_depth_must_be_an_int_from_one_to_four(self):
        for depth in (0, 5, True, "2", 2.0, None):
            with self.subTest(depth=depth):
                with self.assertRaisesRegex(ValueError, "depth must be 1 \\(dasha\\)"):
                    kp_dasha(LOCAL, zone=ZONE, depth=depth)

    def test_repeated_window_time_takes_the_fold(self):
        self.assertRejected(
            lambda: kp_dasha(LOCAL, end=FALL_BACK, **NEW_YORK),
            "end 2021-11-07T01:30:00 is ambiguous in America/New_York.*fold=0 or fold=1",
        )
        result = kp_dasha(LOCAL, end=FALL_BACK, fold=1, **NEW_YORK)
        self.assertEqual(result["window"]["end"], "2021-11-07T01:30:00-05:00")

    def test_skipped_window_time_is_rejected_by_name(self):
        self.assertRejected(
            lambda: kp_dasha(LOCAL, start=SPRING_FORWARD, **NEW_YORK),
            "start 2021-03-14T02:30:00 does not exist in America/New_York.*before or after the gap",
        )

    def test_period_before_year_one_is_rejected(self):
        self.assertRejected(
            lambda: kp_dasha("0001-01-15T12:00:00", zone="UTC", depth=1),
            "a dasha period starts before year 1; pass a later birth time",
        )


class RunningTests(OutputShapeMixin, unittest.TestCase):
    def test_periods_and_transits_at_a_moment(self):
        result = kp_running(LOCAL, at=AT, **PLACE)
        self.assertHeader(result)
        self.assertEqual(list(result)[2:], ["birth", "at", "running", "transits"])
        self.assertEqual(result["at"], "2010-06-01T12:00:00+08:00")
        self.assertEqual(
            [row["level"] for row in result["running"]], ["dasha", "bhukti", "antara", "sookshma"]
        )
        lords = [row["lord"] for row in result["running"]]
        self.assertEqual(list(result["transits"]), list(dict.fromkeys(["Sun", "Moon", *lords])))
        for transit in result["transits"].values():
            self.assertPoint(transit, ("retrograde",))
        self.assertCompact(result)

    def test_at_defaults_to_now(self):
        result = kp_running(LOCAL, zone=ZONE)
        self.assertRegex(result["at"], TIMESTAMP)
        self.assertEqual(len(result["running"]), 4)

    def test_zone_alone_is_enough(self):
        self.assertEqual(
            kp_running(LOCAL, at=AT, zone=ZONE)["running"], kp_running(LOCAL, at=AT, **PLACE)["running"]
        )

    def test_at_outside_the_lifetime_is_rejected(self):
        for at in ("1999-01-01T12:00:00", "1970-01-01T12:00:00", "2121-01-01T12:00:00"):
            with self.subTest(at=at):
                with self.assertRaisesRegex(ValueError, "at must lie between birth and 120 years after birth"):
                    kp_running(LOCAL, at=at, zone=ZONE)

    def test_repeated_at_takes_the_fold(self):
        self.assertRejected(
            lambda: kp_running(LOCAL, at=FALL_BACK, **NEW_YORK),
            "at 2021-11-07T01:30:00 is ambiguous in America/New_York.*fold=0 or fold=1",
        )
        self.assertEqual(
            kp_running(LOCAL, at=FALL_BACK, fold=0, **NEW_YORK)["at"], "2021-11-07T01:30:00-04:00"
        )

    def test_skipped_at_is_rejected_by_name(self):
        self.assertRejected(
            lambda: kp_running(LOCAL, at=SPRING_FORWARD, **NEW_YORK),
            "at 2021-03-14T02:30:00 does not exist in America/New_York.*before or after the gap",
        )

    def test_period_before_year_one_is_rejected(self):
        self.assertRejected(
            lambda: kp_running("0001-01-15T12:00:00", at="0001-02-01T12:00:00", zone="UTC"),
            "a dasha period starts before year 1; pass a later birth time",
        )


class RulingPlanetTests(OutputShapeMixin, unittest.TestCase):
    def test_ruling_planets_at_a_moment(self):
        result = kp_ruling_planets(AT, **PLACE)
        self.assertHeader(result)
        self.assertEqual(
            list(result)[2:],
            ["at", "day_lord", "vedic_day_starts", "factors", "ruling_planets", "node_agents"],
        )
        self.assertEqual(result["at"], "2010-06-01T12:00:00+08:00")
        self.assertEqual(result["day_lord"], "Mars")
        self.assertRegex(result["vedic_day_starts"], r"2010-06-01T0[67]:\d\d:\d\d\+08:00")
        self.assertNotIn("lagna_sub_lord", result["factors"])
        self.assertCompact(result)

    def test_sub_lords_on_request(self):
        factors = kp_ruling_planets(AT, with_sub=True, **COORDINATES)["factors"]
        self.assertIn("lagna_sub_lord", factors)
        self.assertIn("moon_sub_lord", factors)

    def test_at_defaults_to_now(self):
        result = kp_ruling_planets(**PLACE)
        self.assertRegex(result["at"], TIMESTAMP)
        self.assertIn(result["day_lord"], result["ruling_planets"])

    def test_with_sub_must_be_a_bool(self):
        with self.assertRaisesRegex(ValueError, "with_sub must be True or False"):
            kp_ruling_planets(AT, with_sub="yes", **PLACE)

    def test_repeated_time_is_rejected_cleanly(self):
        self.assertRejected(
            lambda: kp_ruling_planets(FALL_BACK, fold=1, **NEW_YORK),
            "cannot yet be found across this clock change in America/New_York",
        )

    def test_clock_change_at_midnight_is_rejected_cleanly(self):
        self.assertRejected(
            lambda: kp_ruling_planets(
                "2021-03-14T12:00:00", latitude=23.1, longitude=-82.4, zone="America/Havana"
            ),
            "clock change in America/Havana; choose .* or another date",
        )

    def test_sunrise_errors_do_not_echo_library_text(self):
        failure = ValueError("/secret/path/x.se1 not found")
        with mock.patch.object(api, "day_of", side_effect=failure):
            with self.assertRaises(ValueError) as caught:
                kp_ruling_planets(AT, **PLACE)
        self.assertEqual(
            str(caught.exception),
            "sunrise could not be found for that date and place; try another date or a lower latitude",
        )
        self.assertTrue(caught.exception.__suppress_context__)

    def test_sunrise_before_year_one_is_rejected_cleanly(self):
        self.assertRejected(
            lambda: kp_ruling_planets("0001-01-01T03:00:00", latitude=3.0, longitude=101.7, zone="UTC"),
            "sunrise could not be found for that date and place",
        )


class FindPlaceTests(unittest.TestCase):
    def test_place_has_coordinates_country_and_zone(self):
        place = find_place("Paris", "FR")
        self.assertEqual(place["country"], "FR")
        self.assertEqual(place["timezone"], "Europe/Paris")
        self.assertAlmostEqual(place["latitude"], 48.85, delta=0.01)

    def test_unknown_place_says_how_to_fix_it(self):
        with self.assertRaisesRegex(ValueError, "no place named 'Nowhere Xyz'; check the spelling"):
            find_place("Nowhere Xyz")

    def test_ambiguous_place_asks_for_the_country_keyword(self):
        with self.assertRaisesRegex(ValueError, "ambiguous; pass country=") as caught:
            find_place("Springfield")
        self.assertNotIn("--country", str(caught.exception))

    def test_name_and_country_are_checked(self):
        cases = (
            (("",), "place must be a string of 1 to 100 characters"),
            (("x" * 101,), "place must be a string of 1 to 100 characters"),
            ((42,), "place must be a string"),
            (("Paris", "FRA"), "country must be a two-letter ISO code"),
            (("Paris", "F1"), "country must be a two-letter ISO code"),
            (("Paris", 5), "country must be a two-letter ISO code"),
        )
        for args, message in cases:
            with self.subTest(args=args):
                with self.assertRaisesRegex(ValueError, message):
                    find_place(*args)


class LocationErrorTests(unittest.TestCase):
    def test_location_errors(self):
        cases = (
            ({}, "give place, or latitude, longitude and zone"),
            ({**PLACE, "latitude": 3.0, "longitude": 101.7}, "not both"),
            ({"country": "MY", **COORDINATES}, "country needs place"),
            ({"latitude": 3.0, "longitude": 101.7}, "latitude and longitude need zone"),
            ({"latitude": 3.0, "zone": ZONE}, "give both latitude and longitude"),
            ({"longitude": 101.7, "zone": ZONE}, "give both latitude and longitude"),
            ({"place": "Nowhere Xyz"}, "no place named"),
            ({"place": "Kuala Lumpur", "country": "US"}, "no place named 'Kuala Lumpur' in US"),
        )
        for location, message in cases:
            with self.subTest(location=location):
                with self.assertRaisesRegex(ValueError, message):
                    kp_chart(LOCAL, **location)

    def test_ambiguous_place_in_a_chart_asks_for_the_country_keyword(self):
        with self.assertRaisesRegex(ValueError, "pass country=") as caught:
            kp_chart(LOCAL, place="Springfield")
        self.assertNotIn("--country", str(caught.exception))
        self.assertEqual(kp_chart(LOCAL, place="Paris", country="FR")["location"]["zone"], "Europe/Paris")

    def test_zone_alone_needs_coordinates_for_houses(self):
        calls = (
            lambda: kp_chart(LOCAL, zone=ZONE),
            lambda: kp_significators(LOCAL, zone=ZONE),
            lambda: kp_ruling_planets(AT, zone=ZONE),
        )
        for call in calls:
            with self.subTest(call=call):
                with self.assertRaisesRegex(ValueError, "zone alone is enough only for kp_dasha and kp_running"):
                    call()


class InputValidationTests(RejectionMixin, unittest.TestCase):
    def test_bad_zones_are_rejected_before_zoneinfo(self):
        cases = (
            ("../etc/passwd", "zone must be an IANA time-zone ID"),
            ("/etc/passwd", "zone must be an IANA time-zone ID"),
            ("Asia/Kuala_Lumpur\x00", "zone must be an IANA time-zone ID"),
            ("Asia//Kuala_Lumpur", "zone must be an IANA time-zone ID"),
            ("", "zone must be a string of 1 to 64 characters"),
            ("A" * 65, "zone must be a string of 1 to 64 characters"),
            (8, "zone must be a string"),
            ("Mars/Phobos", "unknown time zone 'Mars/Phobos'; pass an IANA time-zone ID"),
            ("America", "unknown time zone 'America'"),
            ("localtime", "unknown time zone 'localtime'; pass an IANA time-zone ID"),
            ("posixrules", "unknown time zone 'posixrules'; pass an IANA time-zone ID"),
            ("zone", "unknown time zone 'zone'"),
            ("leapseconds", "unknown time zone 'leapseconds'"),
        )
        for zone, message in cases:
            with self.subTest(zone=zone):
                self.assertRejected(
                    lambda: kp_chart(LOCAL, latitude=3.0, longitude=101.7, zone=zone), message
                )
                self.assertRejected(lambda: kp_dasha(LOCAL, zone=zone), message)

    def test_host_zone_link_cannot_override_a_place_zone(self):
        self.assertRejected(
            lambda: kp_chart(LOCAL, zone="localtime", **PLACE), "unknown time zone 'localtime'"
        )

    def test_iana_zones_are_accepted(self):
        for zone in ("UTC", "Etc/GMT+12", "Asia/Kuala_Lumpur", "America/Havana", "Europe/Paris"):
            with self.subTest(zone=zone):
                self.assertEqual(kp_dasha(LOCAL, zone=zone, depth=1)["location"]["zone"], zone)

    def test_bad_coordinates_are_rejected(self):
        cases = (
            ({"latitude": float("nan")}, "latitude must be a number from -66.5 to 66.5"),
            ({"latitude": float("inf")}, "latitude must be a number"),
            ({"latitude": True}, "latitude must be a number"),
            ({"latitude": "3.0"}, "latitude must be a number"),
            ({"latitude": 70.0}, "latitude must be a number from -66.5 to 66.5"),
            ({"latitude": 10**400}, "latitude must be a number"),
            ({"longitude": 181}, "longitude must be a number from -180 to 180"),
            ({"longitude": float("-inf")}, "longitude must be a number"),
            ({"longitude": False}, "longitude must be a number"),
        )
        for override, message in cases:
            with self.subTest(override=override):
                location = {**COORDINATES, **override}
                self.assertRejected(lambda: kp_chart(LOCAL, **location), message)
                self.assertRejected(lambda: kp_dasha(LOCAL, **location), message)

    def test_bad_times_are_rejected(self):
        cases = (
            ("2000-01-01T12:00:00+08:00", "local must be local time with no UTC offset or Z"),
            ("2000-01-01T04:00:00Z", "local must be local time with no UTC offset or Z"),
            ("2000-01-01", "local needs a time as well as a date"),
            ("20000101", "local needs a time as well as a date"),
            ("yesterday", "local must be an ISO local date and time"),
            (LOCAL + "0" * 14, "local must be a string of 1 to 32 characters"),
            ("", "local must be a string of 1 to 32 characters"),
            (None, "local must be a string"),
            (20000101, "local must be a string"),
        )
        for local, message in cases:
            with self.subTest(local=local):
                self.assertRejected(lambda: kp_chart(local, **COORDINATES), message)

    def test_other_times_are_checked_by_name(self):
        self.assertRejected(
            lambda: kp_running(LOCAL, at="2010-06-01T12:00:00Z", zone=ZONE), "at must be local time"
        )
        self.assertRejected(lambda: kp_ruling_planets("2010-06-01", **PLACE), "at needs a time")
        self.assertRejected(lambda: kp_dasha(LOCAL, start="soon", zone=ZONE), "start must be an ISO")
        self.assertRejected(lambda: kp_dasha(LOCAL, end=5, zone=ZONE), "end must be a string")

    def test_years_after_3000_are_rejected_by_name(self):
        for year in ("3001-01-01T00:00:00", "3500-01-01T12:00:00", "9999-12-31T23:00:00"):
            with self.subTest(year=year):
                self.assertRejected(
                    lambda: kp_chart(year, **COORDINATES), "local must fall in years 1 to 3000"
                )
                self.assertRejected(
                    lambda: kp_dasha(LOCAL, end=year, zone=ZONE), "end must fall in years 1 to 3000"
                )
                self.assertRejected(
                    lambda: kp_running(LOCAL, at=year, zone=ZONE), "at must fall in years 1 to 3000"
                )
                self.assertRejected(
                    lambda: kp_ruling_planets(year, **PLACE), "at must fall in years 1 to 3000"
                )

    def test_year_3000_is_accepted(self):
        result = kp_chart("3000-12-31T23:59:59", **NEW_YORK)
        self.assertEqual(result["local"], "3000-12-31T23:59:59-05:00")

    def test_time_before_year_one_in_utc_is_rejected_by_name(self):
        self.assertRejected(
            lambda: kp_chart("0001-01-01T00:00:00", **COORDINATES),
            "local 0001-01-01T00:00:00 falls before year 1 in UTC; pass a later time",
        )

    def test_bad_settings_are_rejected(self):
        cases = (
            ({"fold": 2}, "fold must be 0 \\(the earlier time\\) or 1"),
            ({"fold": True}, "fold must be 0"),
            ({"fold": "1"}, "fold must be 0"),
            ({"node": "south"}, "node must be one of: mean, true"),
            ({"node": None}, "node must be one of"),
            ({"ayanamsa": "user-defined"}, "ayanamsa must be one of: old-kp, .*kp-straight-line-adjusted"),
            ({"ayanamsa": ["lahiri"]}, "ayanamsa must be one of"),
        )
        for settings, message in cases:
            with self.subTest(settings=settings):
                self.assertRejected(lambda: kp_chart(LOCAL, **COORDINATES, **settings), message)
                self.assertRejected(lambda: kp_dasha(LOCAL, zone=ZONE, **settings), message)

    def test_bad_place_arguments_are_rejected(self):
        self.assertRejected(lambda: kp_chart(LOCAL, place=7), "place must be a string")
        self.assertRejected(lambda: kp_chart(LOCAL, place=""), "place must be a string of 1 to 100")
        self.assertRejected(lambda: kp_chart(LOCAL, place="x" * 101), "place must be a string of 1 to 100")
        self.assertRejected(lambda: kp_chart(LOCAL, place="Paris", country="FRA"), "two-letter ISO code")


class RoundingTests(unittest.TestCase):
    def test_seven_tenths_of_a_second_rounds_up(self):
        self.assertEqual(api._iso(2451545.0 + 0.7 / 86400, "UTC"), "2000-01-01T12:00:01+00:00")

    def test_three_tenths_of_a_second_rounds_down(self):
        self.assertEqual(api._iso(2451545.0 + 0.3 / 86400, "UTC"), "2000-01-01T12:00:00+00:00")

    def test_pinned_noon_lands_just_below_the_second(self):
        landed = julian_day_to_utc(NOON_JD).astimezone(ZoneInfo(ZONE))
        self.assertEqual(landed.replace(microsecond=0).isoformat(), "2000-01-01T11:59:59+08:00")
        self.assertEqual(api._iso(NOON_JD, ZONE), "2000-01-01T12:00:00+08:00")

    def test_results_echo_the_exact_input_second(self):
        self.assertEqual(kp_chart(LOCAL, **PLACE)["local"], "2000-01-01T12:00:00+08:00")
        self.assertEqual(kp_significators(LOCAL, **PLACE)["local"], "2000-01-01T12:00:00+08:00")
        self.assertEqual(kp_dasha(LOCAL, zone=ZONE)["birth"], "2000-01-01T12:00:00+08:00")
        self.assertEqual(kp_running(LOCAL, at=AT, zone=ZONE)["birth"], "2000-01-01T12:00:00+08:00")
        self.assertEqual(kp_ruling_planets(LOCAL, **PLACE)["at"], "2000-01-01T12:00:00+08:00")


class DegreeTests(unittest.TestCase):
    def test_degree_within_the_sign(self):
        self.assertEqual(api._degree(45.5), "15°30'00\"")
        self.assertEqual(api._degree(0.0), "0°00'00\"")

    def test_end_of_a_sign_is_capped(self):
        self.assertEqual(api._degree(29.9999999), "29°59'59\"")
        self.assertEqual(api._degree(359.9999999), "29°59'59\"")

    def test_rounding_carries_into_minutes_and_degrees(self):
        self.assertEqual(api._degree(10.99999), "11°00'00\"")
        self.assertEqual(api._degree(10 + 59 / 60 + 59.6 / 3600), "11°00'00\"")
        self.assertEqual(api._degree(10 + 4 / 60 + 59.6 / 3600), "10°05'00\"")


class GuardTests(unittest.TestCase):
    def test_module_errors_become_value_errors_without_their_text(self):
        for error in api._LEAKS:
            with self.subTest(error=error.__name__):
                @api._guarded
                def leaky():
                    raise error("/private/path/module.py")

                with self.assertRaisesRegex(
                    ValueError, "these inputs cannot be calculated; check that each argument"
                ) as caught:
                    leaky()
                self.assertNotIn("/private", str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)

    def test_programming_errors_are_not_hidden(self):
        for error in (TypeError, KeyError, AttributeError):
            with self.subTest(error=error.__name__):
                @api._guarded
                def broken():
                    raise error("a bug")

                with self.assertRaises(error):
                    broken()


class JsonTests(unittest.TestCase):
    def test_every_result_passes_json_dumps(self):
        for name, result in _results().items():
            with self.subTest(function=name):
                self.assertEqual(json.loads(json.dumps(result)), result)


if __name__ == "__main__":
    unittest.main()
