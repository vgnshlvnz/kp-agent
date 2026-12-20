import unittest

from places import find_place


class FindPlaceTests(unittest.TestCase):
    def test_setapak_has_coordinates_country_and_zone(self):
        place = find_place("Setapak")
        self.assertEqual(place["name"], "Setapak")
        self.assertEqual(place["country"], "MY")
        self.assertAlmostEqual(place["latitude"], 3.207, places=3)
        self.assertAlmostEqual(place["longitude"], 101.727, places=3)
        self.assertEqual(place["timezone"], "Asia/Kuala_Lumpur")

    def test_name_match_ignores_case(self):
        self.assertEqual(find_place("setapak")["name"], "Setapak")

    def test_unknown_name_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no place named"):
            find_place("Nonexistent Place X")

    def test_ambiguous_name_lists_the_candidates(self):
        with self.assertRaisesRegex(ValueError, "ambiguous.*Springfield \\(US, admin IL\\)"):
            find_place("Springfield")

    def test_country_chooses_between_places_with_one_name(self):
        self.assertAlmostEqual(find_place("Paris", "FR")["latitude"], 48.85, delta=0.01)
        self.assertEqual(find_place("Paris", "fr")["country"], "FR")

    def test_country_filter_excludes_other_countries(self):
        with self.assertRaisesRegex(ValueError, "no place named 'Setapak' in US"):
            find_place("Setapak", "US")


if __name__ == "__main__":
    unittest.main()
