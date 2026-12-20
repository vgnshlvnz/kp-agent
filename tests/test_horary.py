import unittest

import swisseph as swe

from chart import chart_values
from horary import armc_of_ascendant, horary_chart
from zodiac import kp_table


JD = 2461394.6  # 2026-12-20 02:24 UT
KUALA_LUMPUR = 3.139
ROW_LORDS = ("sign", "star", "star_lord", "sub_lord")


def _gap(first: float, second: float) -> float:
    return abs((first - second + 180) % 360 - 180)


class HoraryAscendantTests(unittest.TestCase):
    def test_every_number_rises_at_the_start_of_its_sub(self):
        for row in kp_table():
            with self.subTest(number=row["no"]):
                ascendant = horary_chart(row["no"], JD, KUALA_LUMPUR)["ascendant"]
                self.assertEqual(ascendant["sidereal_longitude"], row["from"])
                self.assertEqual(
                    {key: ascendant[key] for key in ROW_LORDS}, {key: row[key] for key in ROW_LORDS}
                )

    def test_sub_sub_lord_is_the_sub_lord_except_for_second_halves_of_split_subs(self):
        second_halves = {23, 63, 106, 146, 189, 229}
        for number in range(1, 250):
            ascendant = horary_chart(number, JD, KUALA_LUMPUR)["ascendant"]
            same = ascendant["sub_sub_lord"] == ascendant["sub_lord"]
            self.assertEqual(same, number not in second_halves, number)

    def test_tropical_ascendant_adds_the_ayanamsa_of_the_moment(self):
        lahiri = horary_chart(147, JD, KUALA_LUMPUR, "lahiri")["ascendant"]
        sayana = horary_chart(147, JD, KUALA_LUMPUR, "nil-sayana")["ascendant"]
        self.assertEqual(lahiri["sidereal_longitude"], sayana["sidereal_longitude"])
        self.assertEqual(sayana["tropical_longitude"], sayana["sidereal_longitude"])
        self.assertAlmostEqual(
            lahiri["tropical_longitude"] - lahiri["sidereal_longitude"], 24.2, delta=0.2
        )

    def test_number_outside_1_to_249_is_rejected(self):
        for number in (0, 250, -1):
            with self.assertRaisesRegex(ValueError, "between 1 and 249"):
                horary_chart(number, JD, KUALA_LUMPUR)


class HoraryCuspTests(unittest.TestCase):
    def test_cusps_match_the_place_where_that_degree_is_rising(self):
        # The horary cusps must be the ordinary cusps of the same moment and latitude,
        # at whichever geographic longitude has the horary ascendant on the horizon.
        obliquity = swe.calc_ut(JD, swe.ECL_NUT, swe.FLG_MOSEPH)[0][0]
        greenwich = swe.sidtime(JD) * 15
        for latitude in (-66.0, -60.0, KUALA_LUMPUR, 51.5, 66.0):
            for number in (1, 62, 147, 249):
                with self.subTest(latitude=latitude, number=number):
                    horary = horary_chart(number, JD, latitude)
                    armc = armc_of_ascendant(
                        horary["ascendant"]["tropical_longitude"], latitude, obliquity
                    )
                    longitude = (armc - greenwich + 180) % 360 - 180
                    natal = chart_values(JD, latitude, longitude)
                    self.assertLess(
                        _gap(natal["mc"]["sidereal_longitude"], horary["mc"]["sidereal_longitude"]),
                        1e-6,
                    )
                    for ours, theirs in zip(horary["house_cusps"], natal["house_cusps"]):
                        self.assertLess(
                            _gap(ours["sidereal_longitude"], theirs["sidereal_longitude"]), 1e-6
                        )

    def test_armc_matches_swiss_ephemeris_for_a_real_chart(self):
        obliquity = swe.calc_ut(JD, swe.ECL_NUT, swe.FLG_MOSEPH)[0][0]
        for latitude, longitude in ((KUALA_LUMPUR, 101.6869), (51.5, -0.12), (-33.87, 151.21)):
            _, ascmc = swe.houses(JD, latitude, longitude, b"P")
            self.assertLess(_gap(armc_of_ascendant(ascmc[0], latitude, obliquity), ascmc[2]), 1e-9)

    def test_swiss_ephemeris_raises_the_horary_degree_at_the_derived_armc(self):
        # horary_chart writes the exact ascendant over the Swiss value, so check the raw one.
        obliquity = swe.calc_ut(JD, swe.ECL_NUT, swe.FLG_MOSEPH)[0][0]
        for latitude in (-66.0, -33.87, 0.0, KUALA_LUMPUR, 51.5, 66.0):
            for number in (1, 23, 62, 147, 189, 249):
                with self.subTest(latitude=latitude, number=number):
                    tropical = horary_chart(number, JD, latitude)["ascendant"]["tropical_longitude"]
                    armc = armc_of_ascendant(tropical, latitude, obliquity)
                    _, ascmc = swe.houses_armc(armc, latitude, obliquity, b"P")
                    self.assertLess(_gap(ascmc[0], tropical), 1e-9)

    def test_cusp_one_is_the_ascendant_and_cusp_ten_is_the_mc(self):
        chart = horary_chart(147, JD, KUALA_LUMPUR)
        cusps = chart["house_cusps"]
        self.assertEqual([cusp["house"] for cusp in cusps], list(range(1, 13)))
        self.assertEqual(cusps[0], {"house": 1, **chart["ascendant"]})
        self.assertEqual(cusps[9]["sidereal_longitude"], chart["mc"]["sidereal_longitude"])
        for house in range(6):
            self.assertLess(
                _gap(cusps[house]["sidereal_longitude"] + 180, cusps[house + 6]["sidereal_longitude"]),
                1e-9,
            )

    def test_latitude_moves_the_other_cusps_but_not_the_ascendant(self):
        equator = horary_chart(147, JD, 0.0)
        north = horary_chart(147, JD, 51.5)
        self.assertEqual(equator["ascendant"], north["ascendant"])
        self.assertGreater(
            _gap(equator["mc"]["sidereal_longitude"], north["mc"]["sidereal_longitude"]), 1.0
        )

    def test_latitude_beyond_the_placidus_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "latitude must be between"):
            horary_chart(147, JD, 70.0)

    def test_a_degree_that_never_rises_is_rejected(self):
        # In -3000 the obliquity is 24.02 degrees, so 66.5 north is inside the polar circle.
        with self.assertRaisesRegex(ValueError, "no Placidus cusps for horary number 62"):
            horary_chart(62, 625000.5, 66.5, "lahiri")


if __name__ == "__main__":
    unittest.main()
