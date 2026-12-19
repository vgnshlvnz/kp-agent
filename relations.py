"""KP relations between grahas: conjunctions, aspects, and Rahu/Ketu agents.

A conjunction is two planets in the same sign. Aspects are Vedic drishti counted by
house, as in KP-Qt's VPA table (src/livedata/livedata.cpp). Planets must already
carry `sign` (from zodiac.lords_at) and `house` (from chart.add_houses).
"""


DRISHTI = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}
NODES = ("Rahu", "Ketu")


def _drishti(name: str) -> tuple[int, ...]:
    return DRISHTI.get(name, (7,))


def conjunctions(planets: dict) -> list[dict]:
    """Return each pair of planets that share a sign."""
    names = list(planets)
    return [
        {"planets": [first, second], "sign": planets[first]["sign"]}
        for index, first in enumerate(names)
        for second in names[index + 1:]
        if planets[first]["sign"] == planets[second]["sign"]
    ]


def aspects(planets: dict) -> list[dict]:
    """Return each aspect from one planet to another, with the house distance."""
    links = []
    for source, planet in planets.items():
        for target, other in planets.items():
            if target == source:
                continue
            distance = (other["house"] - planet["house"]) % 12 + 1
            if distance in _drishti(source):
                links.append({"from": source, "to": target, "house_distance": distance})
    return links


def node_agents(planets: dict, pairs: list[dict], links: list[dict]) -> dict:
    """Return, for Rahu and Ketu, the planets they conjoin and aspect and their lords."""
    agents = {}
    for node in NODES:
        agents[node] = {
            "conjoined": [
                other for pair in pairs if node in pair["planets"]
                for other in pair["planets"] if other != node
            ],
            "aspected_by": [link["from"] for link in links if link["to"] == node],
            "aspects": [link["to"] for link in links if link["from"] == node],
            "sign_lord": planets[node]["sign_lord"],
            "star_lord": planets[node]["star_lord"],
        }
    return agents


def summarize(planets: dict) -> dict:
    """Return conjunctions, aspects, and node agents for a set of placed planets."""
    pairs = conjunctions(planets)
    links = aspects(planets)
    return {
        "conjunctions": pairs,
        "aspects": links,
        "nodes": node_agents(planets, pairs, links),
    }
