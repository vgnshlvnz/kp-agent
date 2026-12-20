import unittest

from significators import cuspal_signification, house_grades, planet_view, summarize


NAMES = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
# Owners of houses 1-12. House 7 and house 8 are both owned by Mars.
OWNERS = ["Saturn", "Jupiter", "Mars", "Sun", "Mercury", "Venus",
          "Mars", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]


def _cusps(sub_lords):
    return [
        {"house": house, "sign_lord": OWNERS[house - 1], "sub_lord": sub_lords[house - 1]}
        for house in range(1, 13)
    ]


def _planets(**placement):
    planets = {
        name: {"house": 12, "star_lord": "Ketu", "sign_lord": "Mars", "houses_owned": []}
        for name in NAMES
    }
    for name, values in placement.items():
        planets[name].update(values)
    return planets


class PlanetViewTests(unittest.TestCase):
    def test_four_groups_in_strongest_first_order(self):
        planets = _planets(
            Mars={"house": 2, "star_lord": "Moon", "houses_owned": [3, 9]},
            Moon={"house": 5, "star_lord": "Moon", "houses_owned": [6]},
        )
        view = planet_view(planets, "Mars")
        self.assertEqual(
            list(view),
            ["star_lord", "occupied_by_star_lord", "occupies", "owned_by_star_lord", "owns"],
        )
        self.assertEqual(view["occupied_by_star_lord"], [5])
        self.assertEqual(view["occupies"], [2])
        self.assertEqual(view["owned_by_star_lord"], [6])
        self.assertEqual(view["owns"], [3, 9])


class HouseGradeTests(unittest.TestCase):
    def setUp(self):
        self.cusps = _cusps(["Mars"] * 12)

    def test_a_lists_planets_whose_star_lord_is_an_occupant(self):
        planets = _planets(
            Sun={"house": 7, "star_lord": "Moon"},       # occupant of house 7
            Mercury={"house": 2, "star_lord": "Sun"},    # in the star of the Sun
            Venus={"house": 3, "star_lord": "Jupiter"},  # Jupiter is not an occupant
        )
        self.assertEqual(house_grades(planets, self.cusps, 7)["A"], ["Mercury"])

    def test_direction_is_star_lord_not_the_reverse(self):
        planets = _planets(
            Sun={"house": 7, "star_lord": "Moon"},  # Sun's star lord is Moon, which is not in 7
            Moon={"house": 2, "star_lord": "Sun"},  # Moon is in the star of the Sun, in 7
        )
        self.assertEqual(house_grades(planets, self.cusps, 7)["A"], ["Moon"])

    def test_b_is_the_occupants_in_order(self):
        planets = _planets(Sun={"house": 7}, Moon={"house": 7})
        self.assertEqual(house_grades(planets, self.cusps, 7)["B"], ["Sun", "Moon"])

    def test_c_lists_planets_in_the_star_of_the_owner_and_d_is_the_owner(self):
        planets = _planets(Venus={"house": 1, "star_lord": "Mars"})
        grades = house_grades(planets, self.cusps, 7)
        self.assertEqual(grades["owner"], "Mars")
        self.assertEqual(grades["C"], ["Venus"])
        self.assertEqual(grades["D"], ["Mars"])

    def test_empty_house_has_no_a_or_b_but_still_has_c_and_d(self):
        planets = _planets(Venus={"house": 1, "star_lord": "Mars"})
        grades = house_grades(planets, self.cusps, 8)
        self.assertEqual(grades["A"], [])
        self.assertEqual(grades["B"], [])
        self.assertEqual(grades["C"], ["Venus"])
        self.assertEqual(grades["D"], ["Mars"])


class CuspalSignificationTests(unittest.TestCase):
    def test_sub_lord_view_lists_star_lord_houses_then_own_house(self):
        # Rahu is the sub lord of cusp 1. Rahu sits in house 4; its star lord Ketu is in house 10.
        planets = _planets(
            Rahu={"house": 4, "star_lord": "Ketu"},
            Ketu={"house": 10, "star_lord": "Rahu"},
        )
        cusps = _cusps(["Rahu"] + ["Mars"] * 11)
        self.assertEqual(
            cuspal_signification(planets, cusps, 1),
            [
                {"house": 10, "reasons": ["occupied by star lord"]},
                {"house": 4, "reasons": ["occupies"]},
            ],
        )

    def test_a_house_reached_twice_keeps_both_reasons_in_order(self):
        planets = _planets(
            Rahu={"house": 4, "star_lord": "Ketu"},
            Ketu={"house": 4, "star_lord": "Rahu"},
        )
        cusps = _cusps(["Rahu"] + ["Mars"] * 11)
        self.assertEqual(
            cuspal_signification(planets, cusps, 1),
            [{"house": 4, "reasons": ["occupied by star lord", "occupies"]}],
        )

    def test_summarize_has_planets_houses_and_cusps(self):
        summary = summarize(_planets(), _cusps(["Mars"] * 12))
        self.assertEqual(set(summary), {"planets", "houses", "cusps"})
        self.assertEqual(len(summary["houses"]), 12)
        self.assertEqual(summary["cusps"]["1"]["sub_lord"], "Mars")


if __name__ == "__main__":
    unittest.main()
