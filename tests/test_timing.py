import unittest

from timing import YEAR_DAYS, balance_at_birth, periods, running
from zodiac import VIMSHOTTARI_ORDER, VIMSHOTTARI_YEARS


TEXTBOOK_BIRTH_JD = 2451545.0  # any birth instant; the Moon's position is what matters


class BalanceTests(unittest.TestCase):
    def test_moon_at_start_of_ashwini_gives_full_ketu_dasha(self):
        balance = balance_at_birth(0.0)
        self.assertEqual(balance["star_lord"], "Ketu")
        self.assertEqual(balance["elapsed_years"], 0.0)
        self.assertAlmostEqual(balance["balance_years"], 7.0, places=9)
        self.assertAlmostEqual(balance["balance_days"], 7 * YEAR_DAYS, places=6)

    def test_moon_halfway_through_its_star_leaves_half_the_dasha(self):
        balance = balance_at_birth(20 / 3)  # half of Ashwini, 13 degrees 20 minutes
        self.assertEqual(balance["star_lord"], "Ketu")
        self.assertAlmostEqual(balance["elapsed_years"], 3.5, places=6)
        self.assertAlmostEqual(balance["balance_years"], 3.5, places=6)


class PeriodTests(unittest.TestCase):
    def test_first_dasha_starts_at_birth_and_the_next_follows_its_full_years(self):
        rows = periods(TEXTBOOK_BIRTH_JD, 0.0, 1, TEXTBOOK_BIRTH_JD, TEXTBOOK_BIRTH_JD + 60 * YEAR_DAYS)
        self.assertEqual([row["lord"] for row in rows[:3]], ["Ketu", "Venus", "Sun"])
        self.assertEqual(rows[0]["start_jd"], TEXTBOOK_BIRTH_JD)
        self.assertAlmostEqual(rows[1]["start_jd"], TEXTBOOK_BIRTH_JD + 7 * YEAR_DAYS, places=9)

    def test_sub_periods_follow_the_order_and_years_over_120(self):
        rows = periods(TEXTBOOK_BIRTH_JD, 0.0, 2, TEXTBOOK_BIRTH_JD, TEXTBOOK_BIRTH_JD + 7 * YEAR_DAYS)
        bhuktis = [row for row in rows if row["level"] == "bhukti"]
        self.assertEqual(
            [row["lord"] for row in bhuktis], list(VIMSHOTTARI_ORDER),
        )
        venus = bhuktis[1]
        self.assertAlmostEqual(
            venus["end_jd"] - venus["start_jd"], 7 * YEAR_DAYS * 20 / 120, places=6
        )

    def test_each_level_is_contiguous_with_no_gaps(self):
        rows = periods(TEXTBOOK_BIRTH_JD, 0.0, 4, TEXTBOOK_BIRTH_JD, TEXTBOOK_BIRTH_JD + 30 * YEAR_DAYS)
        for level in ("dasha", "bhukti", "antara", "sookshma"):
            with self.subTest(level=level):
                same = [row for row in rows if row["level"] == level]
                for before, after in zip(same, same[1:]):
                    self.assertAlmostEqual(before["end_jd"], after["start_jd"], places=6)

    def test_children_cover_their_parent_exactly(self):
        rows = periods(TEXTBOOK_BIRTH_JD, 0.0, 2, TEXTBOOK_BIRTH_JD, TEXTBOOK_BIRTH_JD + 7 * YEAR_DAYS)
        dasha = next(row for row in rows if row["level"] == "dasha")
        bhuktis = [row for row in rows if row["level"] == "bhukti"]
        self.assertAlmostEqual(bhuktis[0]["start_jd"], dasha["start_jd"], places=6)
        self.assertAlmostEqual(bhuktis[-1]["end_jd"], dasha["end_jd"], places=6)

    def test_window_returns_only_overlapping_periods(self):
        window = (TEXTBOOK_BIRTH_JD + 100, TEXTBOOK_BIRTH_JD + 200)
        found = periods(TEXTBOOK_BIRTH_JD, 0.0, 4, *window)
        self.assertTrue(found)
        for row in found:
            self.assertTrue(row["start_jd"] < window[1] and row["end_jd"] > window[0])

    def test_window_matches_a_filter_of_a_wider_listing(self):
        wide = periods(TEXTBOOK_BIRTH_JD, 0.0, 2, TEXTBOOK_BIRTH_JD, TEXTBOOK_BIRTH_JD + 40 * YEAR_DAYS)
        window = (TEXTBOOK_BIRTH_JD + 3000, TEXTBOOK_BIRTH_JD + 9000)
        narrow = periods(TEXTBOOK_BIRTH_JD, 0.0, 2, *window)
        expected = [row for row in wide if row["start_jd"] < window[1] and row["end_jd"] > window[0]]
        self.assertEqual(narrow, expected)


class RunningTests(unittest.TestCase):
    def test_running_chain_contains_the_date_at_every_level(self):
        at = TEXTBOOK_BIRTH_JD + 7 * YEAR_DAYS + 400  # inside the Venus dasha
        chain = running(TEXTBOOK_BIRTH_JD, 0.0, at)
        self.assertEqual([row["level"] for row in chain], ["dasha", "bhukti", "antara", "sookshma"])
        self.assertEqual(chain[0]["lord"], "Venus")
        for row in chain:
            self.assertTrue(row["start_jd"] <= at < row["end_jd"])

    def test_a_period_start_belongs_to_the_new_period(self):
        start = TEXTBOOK_BIRTH_JD + 7 * YEAR_DAYS
        self.assertEqual(running(TEXTBOOK_BIRTH_JD, 0.0, start)[0]["lord"], "Venus")


if __name__ == "__main__":
    unittest.main()
