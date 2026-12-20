import unittest

from planets import planetary_positions
from relations import aspects, conjunctions, node_agents, summarize
from zodiac import SIGNS


JD_2006 = 2453736.5  # 2006-01-01 00:00 UT
NAMES = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")


def _placed(houses, signs=None):
    signs = signs or {}
    return {
        name: {
            "house": houses.get(name, 2),
            "sign": signs.get(name, SIGNS[index]),
            "sign_lord": "Mars",
            "star_lord": "Ketu",
        }
        for index, name in enumerate(NAMES)
    }


def _targets(planets, source):
    return {link["to"] for link in aspects(planets) if link["from"] == source}


class DrishtiTests(unittest.TestCase):
    def test_mars_aspects_fourth_seventh_and_eighth_houses(self):
        planets = _placed({"Mars": 1, "Venus": 4, "Moon": 7, "Sun": 8, "Mercury": 2})
        self.assertEqual(_targets(planets, "Mars"), {"Venus", "Moon", "Sun"})

    def test_jupiter_aspects_fifth_seventh_and_ninth_houses(self):
        planets = _placed({"Jupiter": 1, "Venus": 5, "Moon": 7, "Sun": 9, "Mercury": 3})
        self.assertEqual(_targets(planets, "Jupiter"), {"Venus", "Moon", "Sun"})

    def test_saturn_aspects_third_seventh_and_tenth_houses(self):
        planets = _placed({"Saturn": 1, "Venus": 3, "Moon": 7, "Sun": 10, "Mercury": 2})
        self.assertEqual(_targets(planets, "Saturn"), {"Venus", "Moon", "Sun"})

    def test_other_grahas_and_nodes_aspect_only_the_seventh(self):
        for source in ("Sun", "Moon", "Mercury", "Venus", "Rahu", "Ketu"):
            planets = _placed({source: 1, "Mars": 4, "Jupiter": 2, "Saturn": 3})
            with self.subTest(source=source):
                self.assertEqual(_targets(planets, source), set())
                planets[source]["house"] = 1
                planets["Mars"]["house"] = 7
                self.assertIn("Mars", _targets(planets, source))

    def test_no_planet_aspects_itself(self):
        planets = _placed({name: 1 for name in NAMES})
        self.assertTrue(all(link["from"] != link["to"] for link in aspects(planets)))

    def test_distance_is_reported(self):
        planets = _placed({"Mars": 1, "Venus": 4})
        link = next(item for item in aspects(planets) if item["from"] == "Mars" and item["to"] == "Venus")
        self.assertEqual(link["house_distance"], 4)


class ConjunctionTests(unittest.TestCase):
    def test_planets_in_the_same_sign_are_conjunct(self):
        planets = _placed({}, {"Sun": "Capricorn", "Mercury": "Capricorn", "Moon": "Aries"})
        pairs = conjunctions(planets)
        self.assertIn({"planets": ["Sun", "Mercury"], "sign": "Capricorn"}, pairs)
        self.assertFalse(any("Moon" in pair["planets"] for pair in pairs))

    def test_rahu_and_ketu_are_never_in_the_same_sign(self):
        planets = planetary_positions(JD_2006, ayanamsa="lahiri")["planets"]
        self.assertNotEqual(planets["Rahu"]["sign"], planets["Ketu"]["sign"])


class NodeAgentTests(unittest.TestCase):
    def test_node_agents_report_conjunctions_aspects_and_lords(self):
        planets = _placed(
            {"Rahu": 1, "Ketu": 7, "Moon": 1, "Sun": 4},
            {"Rahu": "Aries", "Moon": "Aries", "Sun": "Aries"},
        )
        summary = summarize(planets)
        rahu = summary["nodes"]["Rahu"]
        self.assertEqual(sorted(rahu["conjoined"]), ["Moon", "Sun"])
        self.assertIn("Ketu", rahu["aspects"])
        self.assertIn("Rahu", summary["nodes"]["Ketu"]["aspected_by"])
        self.assertEqual(rahu["sign_lord"], planets["Rahu"]["sign_lord"])
        self.assertEqual(rahu["star_lord"], planets["Rahu"]["star_lord"])

    def test_node_agents_are_empty_when_nothing_relates(self):
        planets = _placed({"Rahu": 1, "Ketu": 1})
        agents = node_agents(planets, [], [])
        self.assertEqual(agents["Rahu"]["conjoined"], [])
        self.assertEqual(agents["Rahu"]["aspected_by"], [])


if __name__ == "__main__":
    unittest.main()
