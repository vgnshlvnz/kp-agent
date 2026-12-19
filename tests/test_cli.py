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
        self.assertEqual(output["ayanamsa"], "kp-new")
        self.assertAlmostEqual(output["ayanamsa_degrees"], 23.8636, delta=0.001)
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


if __name__ == "__main__":
    unittest.main()
