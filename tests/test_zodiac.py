import json
import unittest
from pathlib import Path

import zodiac


FIXTURES = Path(__file__).parent / "fixtures"
ABBREVIATIONS = {
    "Ke": "Ketu", "Ve": "Venus", "Su": "Sun", "Mo": "Moon", "Ma": "Mars",
    "Ra": "Rahu", "Ju": "Jupiter", "Sa": "Saturn", "Me": "Mercury",
}


class KpTableTests(unittest.TestCase):
    def setUp(self):
        self.reference = json.loads((FIXTURES / "subref.json").read_text())["rows"]

    def test_table_has_249_rows_matching_kp_qt(self):
        rows = zodiac.kp_table()
        self.assertEqual(len(rows), 249)
        self.assertEqual(len(self.reference), 249)
        for ours, theirs in zip(rows, self.reference):
            with self.subTest(no=theirs["no"]):
                self.assertEqual(ours["no"], theirs["no"])
                self.assertAlmostEqual(ours["from"], theirs["from"], delta=1e-8)
                self.assertAlmostEqual(ours["to"], theirs["to"], delta=1e-8)
                self.assertEqual(ours["star_lord"], ABBREVIATIONS[theirs["star_lord"]])
                self.assertEqual(ours["sub_lord"], ABBREVIATIONS[theirs["sub_lord"]])

    def test_rows_are_contiguous_and_cover_the_circle(self):
        rows = zodiac.kp_table()
        self.assertEqual(rows[0]["from"], 0.0)
        self.assertEqual(rows[-1]["to"], 360.0)
        for before, after in zip(rows, rows[1:]):
            self.assertEqual(before["to"], after["from"])

    def test_six_subs_are_split_at_sign_boundaries(self):
        rows = zodiac.kp_table()
        splits = [
            before for before, after in zip(rows, rows[1:])
            if before["sub_lord"] == after["sub_lord"] and before["star"] == after["star"]
        ]
        self.assertEqual(len(splits), 6)
        self.assertTrue(all(row["to"] % 30 == 0 for row in splits))
        self.assertEqual({row["sub_lord"] for row in splits}, {"Rahu", "Moon"})


class SubSubTests(unittest.TestCase):
    def test_sub_sub_spans_match_kp_qt(self):
        reference = json.loads((FIXTURES / "subref.json").read_text())["naks"]
        checked = 0
        for star in reference:
            for sub in star["subs"]:
                for subsub in sub["subsubs"]:
                    midpoint = (subsub["from"] + subsub["to"]) / 2
                    with self.subTest(midpoint=midpoint):
                        found = zodiac.lords_at(midpoint)
                        self.assertEqual(found["sub_lord"], ABBREVIATIONS[sub["lord"]])
                        self.assertEqual(found["sub_sub_lord"], ABBREVIATIONS[subsub["lord"]])
                    checked += 1
        self.assertEqual(checked, 243 * 9)


class RulingGoldenTests(unittest.TestCase):
    def test_lords_match_kp_qt_ruling_rows(self):
        rows = json.loads((FIXTURES / "rulingref_lords.json").read_text())["rows"]
        checked = 0
        for row in rows:
            for point in ("asc", "moon", "sun", "rahu", "ketu"):
                with self.subTest(id=row["id"], point=point):
                    found = zodiac.lords_at(row[f"{point}_lon"])
                    self.assertEqual(found["sign_lord"], ABBREVIATIONS[row[f"{point}_sign_lord"]])
                    self.assertEqual(found["star_lord"], ABBREVIATIONS[row[f"{point}_star_lord"]])
                    self.assertEqual(found["sub_lord"], ABBREVIATIONS[row[f"{point}_sub_lord"]])
                    self.assertEqual(
                        found["sub_sub_lord"], ABBREVIATIONS[row[f"{point}_subsub_lord"]]
                    )
                checked += 1
        self.assertGreater(checked, 2900)


class LookupTests(unittest.TestCase):
    def test_longitude_zero_is_first_star_and_sign(self):
        self.assertEqual(
            zodiac.lords_at(0.0),
            {
                "sign": "Aries", "sign_lord": "Mars", "star": "Ashwini",
                "star_lord": "Ketu", "sub_lord": "Ketu", "sub_sub_lord": "Ketu",
            },
        )

    def test_longitude_360_wraps_to_zero(self):
        self.assertEqual(zodiac.lords_at(360.0), zodiac.lords_at(0.0))

    def test_sign_boundary_at_30_degrees(self):
        self.assertEqual(zodiac.lords_at(29.999)["sign"], "Aries")
        found = zodiac.lords_at(30.0)
        self.assertEqual((found["sign"], found["sign_lord"]), ("Taurus", "Venus"))

    def test_split_sub_keeps_its_lord_across_the_sign_boundary(self):
        before = zodiac.lords_at(29.9)
        after = zodiac.lords_at(30.1)
        self.assertEqual((before["sign"], after["sign"]), ("Aries", "Taurus"))
        self.assertEqual((before["sub_lord"], after["sub_lord"]), ("Rahu", "Rahu"))

    def test_star_lords_repeat_every_nine_stars(self):
        for star in range(27):
            with self.subTest(star=star):
                longitude = star * 40 / 3 + 0.001
                found = zodiac.lords_at(longitude)
                self.assertEqual(found["star"], zodiac.STAR_NAMES[star])
                self.assertEqual(found["star_lord"], zodiac.VIMSHOTTARI_ORDER[star % 9])

    def test_sign_lord_table(self):
        self.assertEqual(
            zodiac.SIGN_LORDS,
            ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
             "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"),
        )

    def test_years_sum_to_120(self):
        self.assertEqual(sum(zodiac.VIMSHOTTARI_YEARS.values()), 120)

    def test_nan_is_rejected(self):
        with self.assertRaises(ValueError):
            zodiac.lords_at(float("nan"))


if __name__ == "__main__":
    unittest.main()
