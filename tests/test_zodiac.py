import unittest

import zodiac


class KpTableTests(unittest.TestCase):
    def test_table_has_249_rows(self):
        self.assertEqual(len(zodiac.kp_table()), 249)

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


class HoraryNumberTests(unittest.TestCase):
    def test_every_number_starts_its_row_and_looks_up_to_that_sub(self):
        for row in zodiac.kp_table():
            with self.subTest(number=row["no"]):
                longitude = zodiac.horary_longitude(row["no"])
                self.assertAlmostEqual(longitude, row["from"], places=9)
                lords = zodiac.lords_at(longitude)
                self.assertEqual(
                    (lords["sign"], lords["star"], lords["sub_lord"]),
                    (row["sign"], row["star"], row["sub_lord"]),
                )

    def test_numbers_outside_1_to_249_are_rejected(self):
        for number in (0, 250):
            with self.assertRaisesRegex(ValueError, "between 1 and 249"):
                zodiac.horary_longitude(number)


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
