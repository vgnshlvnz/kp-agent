import json
import math
from pathlib import Path
import subprocess
import sys
import unittest


CLI = Path(__file__).resolve().parents[1] / "cli.py"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class CliTests(unittest.TestCase):
    def test_single_line_results(self):
        result = run_cli(
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "0",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        output = json.loads(result.stdout)
        self.assertEqual(output["utc"], "2006-01-01T00:00:00+00:00")
        self.assertEqual(output["julian_day_utc"], 2453736.5)
        expected_hours = 1.754174971870091203 * 12 / math.pi
        self.assertAlmostEqual(output["local_mean_sidereal_hours"], expected_hours, delta=1e-9)
        self.assertAlmostEqual(output["mean_obliquity_degrees"], 23.4384988316, places=8)

    def test_repeated_time_requires_fold(self):
        args = (
            "--local", "2021-11-07T01:30",
            "--zone", "America/New_York",
            "--longitude", "-74",
        )
        result = run_cli(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ambiguous", result.stderr)
        self.assertEqual(result.stdout, "")
        result = run_cli(*args, "--fold", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["utc"], "2021-11-07T06:30:00+00:00")

    def test_invalid_inputs_report_errors(self):
        cases = (
            ("2021-03-14T02:30", "America/New_York", "0", "does not exist"),
            ("2021-01-01T00:00", "Unknown/Place", "0", "Unknown/Place"),
            ("not-a-date", "UTC", "0", "Invalid isoformat"),
            ("2021-01-01T00:00", "UTC", "181", "longitude_degrees"),
        )
        for local, zone, longitude, message in cases:
            with self.subTest(local=local, zone=zone, longitude=longitude):
                result = run_cli("--local", local, "--zone", zone, "--longitude", longitude)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_planets_in_output_with_default_settings(self):
        result = run_cli(
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "0",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["node"], "mean")
        self.assertEqual(output["ayanamsa"], "kp-straight-line-adjusted")
        self.assertAlmostEqual(output["ayanamsa_degrees"], 23.9287, delta=0.001)
        self.assertEqual(
            list(output["planets"]),
            ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"],
        )
        self.assertAlmostEqual(output["planets"]["Sun"]["tropical_longitude"], 280.42, delta=0.01)

    def test_node_and_ayanamsa_settings(self):
        result = run_cli(
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "0",
            "--node", "true",
            "--ayanamsa", "old-kp",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["node"], "true")
        self.assertEqual(output["ayanamsa"], "old-kp")
        self.assertAlmostEqual(output["ayanamsa_degrees"], 23.8435, delta=0.001)

    def test_invalid_planet_settings_are_rejected(self):
        result = run_cli(
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "0",
            "--node", "south",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_time_subcommand_matches_legacy_form(self):
        args = (
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "0",
        )
        legacy = run_cli(*args)
        explicit = run_cli("time", *args)
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertEqual(explicit.returncode, 0, explicit.stderr)
        self.assertEqual(json.loads(legacy.stdout), json.loads(explicit.stdout))

    def test_planets_subcommand_omits_civil_time_fields(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            list(json.loads(result.stdout)),
            ["utc", "julian_day_utc", "node", "ayanamsa", "ayanamsa_degrees", "planets"],
        )

    def test_time_subcommand_requires_longitude(self):
        result = run_cli("time", "--local", "2006-01-01T08:00:00", "--zone", "UTC")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--longitude", result.stderr)

    def test_help_lists_subcommands(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("planets", result.stdout)
        self.assertIn("time", result.stdout)

    def test_text_format_lists_each_body(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--format", "text",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        bodies = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
        for body in bodies:
            with self.subTest(body=body):
                matches = [line for line in lines if line.startswith(f"{body}: tropical ")]
                self.assertEqual(len(matches), 1)
        self.assertIn("ayanamsa: kp-straight-line-adjusted", lines)

    def test_table_format_has_header_and_one_row_per_body(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--format", "table",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        header = lines.index(next(line for line in lines if line.startswith("Body")))
        rows = lines[header + 1:]
        self.assertEqual(
            [row.split()[0] for row in rows],
            ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"],
        )
        self.assertEqual(
            lines[header].split(), ["Body", "Tropical", "Sidereal", "Speed", "Retrograde"]
        )

    def test_json_is_the_default_format(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["node"], "mean")

    def test_invalid_format_is_rejected(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "UTC",
            "--format", "xml",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def range_records(self, *extra):
        result = run_cli(
            "range",
            "--start", "2006-01-01",
            "--end", "2006-12-31",
            "--step-days", "1",
            *extra,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_range_emits_one_sample_per_step(self):
        result = run_cli(
            "range",
            "--start", "2006-01-01",
            "--end", "2006-01-31",
            "--step-days", "1",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        samples = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(samples), 31)
        self.assertEqual(samples[0]["utc"], "2006-01-01T00:00:00+00:00")
        self.assertEqual(samples[-1]["utc"], "2006-01-31T00:00:00+00:00")
        self.assertIn("Mercury", samples[0]["planets"])

    def test_range_reports_retrograde_changes_consistent_with_samples(self):
        records = self.range_records()
        samples = {record["utc"]: record["planets"] for record in records if "planets" in record}
        events = [record for record in records if "event" in record]
        self.assertTrue(any(e["body"] == "Mercury" and e["event"] == "retrograde_start" for e in events))
        for event in events:
            with self.subTest(event=event):
                before, after = event["between"]
                body = event["body"]
                self.assertNotEqual(
                    samples[before][body]["retrograde"], samples[after][body]["retrograde"]
                )
                self.assertEqual(
                    samples[after][body]["retrograde"], event["event"] == "retrograde_start"
                )

    def test_mean_node_has_no_retrograde_events(self):
        records = self.range_records()
        bodies = {e["body"] for e in records if "event" in e}
        self.assertNotIn("Rahu", bodies)
        self.assertNotIn("Ketu", bodies)

    def test_range_rejects_bad_input(self):
        cases = (
            (("--start", "2006-02-01", "--end", "2006-01-01", "--step-days", "1"), "must not be before"),
            (("--start", "2006-01-01", "--end", "2006-02-01", "--step-days", "0"), "at least 1"),
            (("--start", "1900-01-01", "--end", "2100-01-01", "--step-days", "1"), "limit"),
            (("--start", "2006-13-01", "--end", "2006-02-01", "--step-days", "1"), "invalid ISO date"),
            (("--start", "2006-01-01T00:00+00:00", "--end", "2006-02-01", "--step-days", "1"), "time zone"),
        )
        for args, message in cases:
            with self.subTest(args=args):
                result = run_cli("range", *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_chart_adds_cusps_and_sub_lords(self):
        result = run_cli(
            "time",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "101.6869",
            "--latitude", "3.139",
            "--chart",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertIn("ascendant", output)
        self.assertEqual(len(output["house_cusps"]), 12)
        self.assertEqual([cusp["house"] for cusp in output["house_cusps"]], list(range(1, 13)))
        self.assertIn("sub_lord", output["ascendant"])
        for planet in output["planets"].values():
            self.assertIn("sub_lord", planet)

    def test_chart_places_planets_in_houses_and_adds_mc(self):
        result = run_cli(
            "time",
            "--local", "1992-03-11T06:14:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "101.6869",
            "--latitude", "3.139",
            "--chart",
            "--ayanamsa", "lahiri",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertIn("mc", output)
        owned = sorted(
            house for planet in output["planets"].values() for house in planet["houses_owned"]
        )
        self.assertEqual(owned, list(range(1, 13)))
        for planet in output["planets"].values():
            self.assertIn(planet["house"], range(1, 13))

    def test_planets_chart_needs_latitude_and_longitude(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--latitude", "3.139",
            "--chart",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--chart requires --latitude and --longitude", result.stderr)

    def test_chart_rejects_latitude_beyond_placidus_limit(self):
        result = run_cli(
            "time",
            "--local", "2006-01-01T08:00:00",
            "--zone", "UTC",
            "--longitude", "0",
            "--latitude", "70",
            "--chart",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("latitude", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_without_chart_there_are_no_cusps_but_planets_carry_lords(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "UTC",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertNotIn("house_cusps", output)
        sun = output["planets"]["Sun"]
        self.assertEqual(sun["sign"], "Sagittarius")
        self.assertIn("sub_sub_lord", sun)

    def test_zodiac_lookup(self):
        result = run_cli("zodiac", "--longitude", "307.63", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["sign"], "Aquarius")
        self.assertEqual(output["sign_lord"], "Saturn")
        self.assertEqual(output["star"], "Shatabhisha")
        self.assertEqual(output["sub_lord"], "Rahu")
        self.assertEqual(output["sub_sub_lord"], "Mercury")

    def test_zodiac_table_has_249_rows(self):
        result = run_cli("zodiac", "--table", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 249)
        self.assertEqual(rows[0]["sub_lord"], "Ketu")
        self.assertEqual(rows[-1]["to"], 360.0)

    def test_zodiac_table_text_layout(self):
        result = run_cli("zodiac", "--table")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 250)
        self.assertEqual(lines[0].split()[0], "No")
        self.assertIn("0°00'00\"", lines[1])

    def test_zodiac_needs_longitude_or_table(self):
        result = run_cli("zodiac")
        self.assertEqual(result.returncode, 2)
        self.assertIn("required", result.stderr)

    def test_ayanamsas_lists_every_system(self):
        result = run_cli("ayanamsas")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0].split(), ["Slug", "Name", "Source", "Kind"])
        slugs = [line.split()[0] for line in lines[1:]]
        self.assertEqual(len(slugs), 12)
        self.assertIn("lahiri", slugs)
        self.assertIn("kp-ayanamsa", slugs)

    def test_ayanamsas_json_format(self):
        result = run_cli("ayanamsas", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        systems = json.loads(result.stdout)
        self.assertEqual(len(systems), 12)
        lahiri = next(item for item in systems if item["slug"] == "lahiri")
        self.assertEqual(lahiri["source"], "KP-Qt")
        self.assertEqual(lahiri["kind"], "zero-point")

    def test_kp_qt_ayanamsa_is_selectable(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--ayanamsa", "lahiri",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["ayanamsa"], "lahiri")

    def test_kp_closed_form_uses_local_clock(self):
        values = []
        for local in ("2025-06-01T08:00:00", "2025-06-01T20:00:00"):
            result = run_cli(
                "planets",
                "--local", local,
                "--zone", "Asia/Kuala_Lumpur",
                "--ayanamsa", "kp-ayanamsa",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            values.append(json.loads(result.stdout)["ayanamsa_degrees"])
        self.assertNotEqual(values[0], values[1])

    def test_unknown_ayanamsa_is_rejected(self):
        result = run_cli(
            "planets",
            "--local", "2006-01-01T08:00:00",
            "--zone", "UTC",
            "--ayanamsa", "not-a-system",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)
        self.assertEqual(result.stdout, "")


    def test_relations_output_has_conjunctions_aspects_and_nodes(self):
        result = run_cli(
            "relations",
            "--local", "1992-03-11T06:14:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--latitude", "3.139",
            "--longitude", "101.6869",
            "--ayanamsa", "lahiri",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(set(output), {"conjunctions", "aspects", "nodes"})
        self.assertEqual(set(output["nodes"]), {"Rahu", "Ketu"})
        self.assertIn({"planets": ["Sun", "Venus"], "sign": "Aquarius"}, output["conjunctions"])
        self.assertEqual(output["nodes"]["Rahu"]["star_lord"], "Ketu")

    def test_relations_needs_latitude_and_longitude(self):
        result = run_cli(
            "relations",
            "--local", "1992-03-11T06:14:00",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "101.6869",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--latitude", result.stderr)

    def test_significators_json_has_planets_houses_and_cusps(self):
        result = run_cli(
            "significators",
            "--local", "1992-03-11T06:13:30",
            "--zone", "Asia/Kuala_Lumpur",
            "--latitude", "3.19",
            "--longitude", "101.72",
            "--format", "json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(set(output), {"planets", "houses", "cusps"})
        self.assertEqual(len(output["houses"]), 12)
        self.assertEqual(set(output["houses"]["7"]), {"owner", "A", "B", "C", "D"})

    def test_significators_text_labels_each_grade(self):
        result = run_cli(
            "significators",
            "--local", "1992-03-11T06:13:30",
            "--zone", "Asia/Kuala_Lumpur",
            "--latitude", "3.19",
            "--longitude", "101.72",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertIn("A = planets in the star of the occupants; B = occupants; "
                      "C = planets in the star of the owner; D = owner",
                      [line.strip() for line in lines])
        for grade in ("A", "B", "C", "D"):
            self.assertEqual(sum(1 for line in lines if line.startswith(f"    {grade}  ")), 12)

    def test_significators_needs_latitude(self):
        result = run_cli(
            "significators",
            "--local", "1992-03-11T06:13:30",
            "--zone", "Asia/Kuala_Lumpur",
            "--longitude", "101.72",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--latitude", result.stderr)

    def test_place_command_prints_the_lookup(self):
        result = run_cli("place", "Setapak")
        self.assertEqual(result.returncode, 0, result.stderr)
        place = json.loads(result.stdout)
        self.assertEqual((place["name"], place["country"]), ("Setapak", "MY"))

    def test_place_command_rejects_unknown_names(self):
        result = run_cli("place", "Nonexistent Place X")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no place named", result.stderr)

    def test_place_option_gives_the_same_chart_as_its_coordinates(self):
        common = ("--local", "1992-03-11T06:13:30", "--format", "json")
        by_place = run_cli("significators", *common, "--place", "Setapak")
        by_coordinates = run_cli(
            "significators", *common,
            "--latitude", "3.207", "--longitude", "101.727", "--zone", "Asia/Kuala_Lumpur",
        )
        self.assertEqual(by_place.returncode, 0, by_place.stderr)
        self.assertEqual(json.loads(by_place.stdout), json.loads(by_coordinates.stdout))

    def test_country_without_place_is_rejected(self):
        result = run_cli("significators", "--local", "1992-03-11T06:13:30", "--country", "MY")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--country needs --place", result.stderr)

    def test_dasha_lists_balance_and_periods_to_the_requested_depth(self):
        result = run_cli(
            "dasha",
            "--local", "1987-10-03T22:28:00",
            "--zone", "Asia/Kolkata",
            "--to", "1995-01-01",
            "--depth", "1",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["balance"]["star_lord"], "Mars")
        self.assertEqual([row["lord"] for row in output["periods"]], ["Mars", "Rahu"])
        self.assertEqual({row["level"] for row in output["periods"]}, {"dasha"})
        self.assertTrue(output["periods"][0]["start"].startswith("1984-04-28T12:01:44"))

    def test_dasha_rejects_an_end_before_the_start(self):
        result = run_cli(
            "dasha",
            "--local", "1987-10-03T22:28:00",
            "--zone", "Asia/Kolkata",
            "--from", "2000-01-01", "--to", "1990-01-01",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--to must not be before --from", result.stderr)

    def test_running_gives_the_chain_and_transits(self):
        result = run_cli(
            "running",
            "--local", "1987-10-03T22:28:00",
            "--zone", "Asia/Kolkata",
            "--at", "1990-06-01T12:00:00",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual([row["level"] for row in output["running"]],
                         ["dasha", "bhukti", "antara", "sookshma"])
        self.assertTrue({"Sun", "Moon"} <= set(output["transits"]))
        for name in [row["lord"] for row in output["running"]]:
            self.assertIn(name, output["transits"])
        self.assertEqual(
            set(output["transits"]["Sun"]), {"sidereal_longitude", "sign", "star", "sub_lord"}
        )

    def test_running_needs_a_zone(self):
        result = run_cli("running", "--local", "1987-10-03T22:28:00", "--at", "1990-06-01T12:00:00")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--zone", result.stderr)

    def test_sunrise_gives_the_date_and_the_next_sunrise(self):
        result = run_cli("sunrise", "--local", "1992-03-11", "--zone", "Asia/Kuala_Lumpur", "--place", "Setapak")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["date"], "1992-03-11")
        self.assertTrue(output["sunrise"].startswith("1992-03-11T07:24"))
        self.assertTrue(output["next_sunrise"].startswith("1992-03-12T07:23"))

    def test_ruling_gives_the_day_lord_factors_and_node_agents(self):
        result = run_cli(
            "ruling", "--local", "1992-03-11T06:13:30", "--zone", "Asia/Kuala_Lumpur",
            "--place", "Setapak",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["day_lord"], "Mars")
        self.assertEqual(
            list(output["factors"]),
            ["lagna_star_lord", "lagna_sign_lord", "moon_star_lord", "moon_sign_lord", "day_lord"],
        )
        self.assertEqual(output["factors"]["day_lord"], "Mars")
        self.assertIn("node_agents", output)

    def test_ruling_sub_option_adds_sub_lord_factors(self):
        result = run_cli(
            "ruling", "--local", "1992-03-11T06:13:30", "--zone", "Asia/Kuala_Lumpur",
            "--place", "Setapak", "--sub",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        factors = json.loads(result.stdout)["factors"]
        self.assertIn("lagna_sub_lord", factors)
        self.assertIn("moon_sub_lord", factors)

    def test_ruling_place_matches_its_coordinates(self):
        common = ("ruling", "--local", "1992-03-11T06:13:30")
        by_place = run_cli(*common, "--zone", "Asia/Kuala_Lumpur", "--place", "Setapak")
        by_coordinates = run_cli(
            *common, "--latitude", "3.207", "--longitude", "101.727", "--zone", "Asia/Kuala_Lumpur"
        )
        self.assertEqual(by_place.returncode, 0, by_place.stderr)
        self.assertEqual(json.loads(by_place.stdout), json.loads(by_coordinates.stdout))

    def test_ruling_needs_a_place_or_coordinates(self):
        result = run_cli("ruling", "--local", "1992-03-11T06:13:30", "--zone", "Asia/Kuala_Lumpur")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--place", result.stderr)

    def test_horary_gives_the_number_cusps_and_the_planets_of_the_moment(self):
        moment = ("--local", "2026-12-20T10:11:00", "--zone", "Asia/Kuala_Lumpur")
        result = run_cli("horary", "147", *moment, "--latitude", "3.139")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["number"], 147)
        self.assertEqual(output["moment"], "2026-12-20T10:11:00+08:00")
        self.assertEqual(output["node"], "mean")
        self.assertEqual(output["ayanamsa"], "kp-straight-line-adjusted")
        table = json.loads(run_cli("zodiac", "--table", "--format", "json").stdout)
        row = table[146]
        self.assertEqual(output["ascendant"]["sidereal_longitude"], row["from"])
        self.assertEqual(output["ascendant"]["sub_lord"], row["sub_lord"])
        self.assertEqual(len(output["house_cusps"]), 12)
        planets = json.loads(run_cli("planets", *moment).stdout)["planets"]
        for name, planet in output["planets"].items():
            self.assertEqual(planet["sidereal_longitude"], planets[name]["sidereal_longitude"])
            self.assertIn(planet["house"], range(1, 13))
            self.assertIn("houses_owned", planet)

    def test_horary_does_not_use_the_geographic_longitude(self):
        args = ("horary", "62", "--local", "2026-12-20T10:11:00", "--zone", "Asia/Kuala_Lumpur")
        without = run_cli(*args, "--latitude", "3.139")
        east = run_cli(*args, "--latitude", "3.139", "--longitude", "101.6869")
        west = run_cli(*args, "--latitude", "3.139", "--longitude", "-74")
        self.assertEqual(without.returncode, 0, without.stderr)
        self.assertEqual(without.stdout, east.stdout)
        self.assertEqual(without.stdout, west.stdout)

    def test_horary_rejects_a_number_outside_the_table_and_a_missing_latitude(self):
        moment = ("--local", "2026-12-20T10:11:00", "--zone", "Asia/Kuala_Lumpur")
        result = run_cli("horary", "250", *moment, "--latitude", "3.139")
        self.assertEqual(result.returncode, 2)
        self.assertIn("between 1 and 249", result.stderr)
        result = run_cli("horary", "147", *moment)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--latitude and --zone", result.stderr)

    def test_horary_option_swaps_the_cusps_for_significators_and_relations(self):
        moment = ("--local", "2026-12-20T10:11:00", "--zone", "Asia/Kuala_Lumpur", "--latitude", "3.139")
        chart = json.loads(run_cli("horary", "147", *moment).stdout)
        result = run_cli("significators", *moment, "--horary", "147", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        for cusp in chart["house_cusps"]:
            house = str(cusp["house"])
            self.assertEqual(summary["cusps"][house]["sub_lord"], cusp["sub_lord"])
            self.assertEqual(summary["houses"][house]["owner"], cusp["sign_lord"])
        for name, planet in chart["planets"].items():
            self.assertEqual(summary["planets"][name]["occupies"], [planet["house"]])

        natal = json.loads(
            run_cli("significators", *moment, "--longitude", "101.6869", "--format", "json").stdout
        )
        self.assertNotEqual(summary["cusps"], natal["cusps"])

        result = run_cli("relations", *moment, "--horary", "147")
        self.assertEqual(result.returncode, 0, result.stderr)
        houses = {name: planet["house"] for name, planet in chart["planets"].items()}
        for link in json.loads(result.stdout)["aspects"]:
            distance = (houses[link["to"]] - houses[link["from"]]) % 12 + 1
            self.assertEqual(link["house_distance"], distance)


if __name__ == "__main__":
    unittest.main()
