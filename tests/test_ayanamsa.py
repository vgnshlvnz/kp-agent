import json
import unittest
from datetime import datetime
from pathlib import Path

import swisseph as swe

import ayanamsa
from planets import ayanamsa_degrees


FIXTURE = Path(__file__).parent / "fixtures" / "ayanamsa_reference.json"
JD_2006 = 2453736.5  # 2006-01-01 00:00 UT
CIVIL_2006 = datetime(2006, 1, 1, 0, 0, 0)


class GoldenTests(unittest.TestCase):
    def test_matches_kp_qt_reference_for_every_system_and_epoch(self):
        reference = json.loads(FIXTURE.read_text())
        epochs = {epoch["id"]: epoch for epoch in reference["epochs"]}
        slug_by_name = {
            item.name: item.slug for item in ayanamsa.SYSTEMS if item.source == "KP-Qt"
        }
        checked = 0
        for record in reference["systems"]:
            if record["name"] == "User Defined":
                continue
            slug = slug_by_name[record["name"]]
            for value in record["values"]:
                epoch = epochs[value["epoch"]]
                calendar = epoch["calendar"]
                civil = datetime(
                    calendar["year"], calendar["month"], calendar["day"],
                    calendar["hour"], calendar["minute"], calendar["second"],
                )
                mean, offset = ayanamsa.kp_qt_values(slug, epoch["jd_ut"], civil)
                with self.subTest(system=slug, epoch=value["epoch"]):
                    self.assertAlmostEqual(mean, value["mean_deg"], delta=1e-9)
                    self.assertAlmostEqual(offset, value["true_deg"], delta=1e-9)
                checked += 1
        self.assertEqual(checked, 90)


class BasisTests(unittest.TestCase):
    def test_swiss_ayanamsa_includes_the_same_nutation_as_kp_qt(self):
        # Swiss's default ayanamsa minus its NONUT value should equal KP-Qt's dpsi.
        for jd in (JD_2006, swe.julday(2025, 6, 1, 12.0), swe.julday(1900, 1, 1, 0.0)):
            with self.subTest(jd=jd):
                swe.set_sid_mode(swe.SIDM_KRISHNAMURTI, 0, 0)
                default = swe.get_ayanamsa_ex_ut(jd, swe.FLG_MOSEPH)[1]
                no_nutation = swe.get_ayanamsa_ex_ut(jd, swe.FLG_MOSEPH | swe.FLG_NONUT)[1]
                mean, offset = ayanamsa.kp_qt_values("lahiri", jd, None)
                self.assertAlmostEqual(default - no_nutation, offset - mean, delta=1e-5)


class OffsetTests(unittest.TestCase):
    def test_offset_is_mean_plus_nutation(self):
        mean, offset = ayanamsa.kp_qt_values("lahiri", JD_2006, None)
        self.assertNotAlmostEqual(offset, mean, places=4)
        self.assertLess(abs(offset - mean), 0.01)

    def test_nil_ayanamsa_is_zero(self):
        self.assertEqual(ayanamsa.kp_qt_values("nil-sayana", JD_2006, None), (0.0, 0.0))

    def test_kp_closed_form_follows_the_civil_clock(self):
        morning = ayanamsa.kp_qt_values("kp-ayanamsa", JD_2006, datetime(2025, 6, 1, 8, 0))
        evening = ayanamsa.kp_qt_values("kp-ayanamsa", JD_2006, datetime(2025, 6, 1, 20, 0))
        self.assertNotEqual(morning[0], evening[0])

    def test_zero_point_systems_ignore_the_civil_clock(self):
        first = ayanamsa.kp_qt_values("lahiri", JD_2006, datetime(2025, 6, 1, 8, 0))
        second = ayanamsa.kp_qt_values("lahiri", JD_2006, datetime(2025, 6, 1, 20, 0))
        self.assertEqual(first, second)

    def test_kp_closed_form_without_civil_uses_ut_calendar(self):
        self.assertEqual(
            ayanamsa.kp_qt_values("kp-ayanamsa", JD_2006, None),
            ayanamsa.kp_qt_values("kp-ayanamsa", JD_2006, CIVIL_2006),
        )

    def test_default_is_kp_qt_recorded_decision(self):
        self.assertEqual(ayanamsa.DEFAULT_AYANAMSA, "kp-straight-line-adjusted")
        self.assertAlmostEqual(ayanamsa_degrees(JD_2006), 23.9287, delta=0.0001)

    def test_swiss_systems_are_not_kp_qt_values(self):
        with self.assertRaisesRegex(ValueError, "Swiss Ephemeris"):
            ayanamsa.kp_qt_values("kp-new", JD_2006, None)

    def test_unknown_system_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown ayanamsa"):
            ayanamsa.system("not-a-system")

    def test_planet_offset_dispatches_to_kp_qt(self):
        _, offset = ayanamsa.kp_qt_values("lahiri", JD_2006, CIVIL_2006)
        self.assertEqual(ayanamsa_degrees(JD_2006, "lahiri"), offset)

    def test_registry_names_are_unique(self):
        slugs = [item.slug for item in ayanamsa.SYSTEMS]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(len(slugs), 12)

    def test_nutation_table_has_all_rows(self):
        self.assertEqual(len(ayanamsa.NUTATION_TERMS), 105)


if __name__ == "__main__":
    unittest.main()
