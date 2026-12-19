"""KP significators: planet view, house grades A-D, and cuspal sub lord signification.

Planets must already carry `house` (from chart.add_houses) and `star_lord` and
`sign_lord` (from zodiac.lords_at). Cusps carry `sign_lord` and `sub_lord`.

"In the star of X" means the planet's star lord is X.
"""


GRADE_LEGEND = {
    "A": "planets in the star of the occupants",
    "B": "occupants",
    "C": "planets in the star of the owner",
    "D": "owner",
}
PLANET_VIEW_LABELS = {
    "occupied_by_star_lord": "occupied by star lord",
    "occupies": "occupies",
    "owned_by_star_lord": "owned by star lord",
    "owns": "owns",
}


def _cusp(house_cusps: list[dict], house: int) -> dict:
    return next(cusp for cusp in house_cusps if cusp["house"] == house)


def planet_view(planets: dict, name: str) -> dict:
    """Return what a planet signifies, strongest first."""
    planet = planets[name]
    star_lord = planets[planet["star_lord"]]
    return {
        "star_lord": planet["star_lord"],
        "occupied_by_star_lord": [star_lord["house"]],
        "occupies": [planet["house"]],
        "owned_by_star_lord": star_lord["houses_owned"],
        "owns": planet["houses_owned"],
    }


def house_grades(planets: dict, house_cusps: list[dict], house: int) -> dict:
    """Return the owner and the A-D grades of a house."""
    owner = _cusp(house_cusps, house)["sign_lord"]
    occupants = [name for name, planet in planets.items() if planet["house"] == house]
    return {
        "owner": owner,
        "A": [name for name, planet in planets.items() if planet["star_lord"] in occupants],
        "B": occupants,
        "C": [name for name, planet in planets.items() if planet["star_lord"] == owner],
        "D": [owner],
    }


def cuspal_signification(planets: dict, house_cusps: list[dict], house: int) -> list[dict]:
    """Return the houses a cusp's sub lord signifies, strongest first, with the reasons."""
    view = planet_view(planets, _cusp(house_cusps, house)["sub_lord"])
    reasons: dict[int, list[str]] = {}
    for group, label in PLANET_VIEW_LABELS.items():
        for signified in view[group]:
            reasons.setdefault(signified, []).append(label)
    return [{"house": signified, "reasons": why} for signified, why in reasons.items()]


def summarize(planets: dict, house_cusps: list[dict]) -> dict:
    """Return planet views, house grades, and cuspal signification."""
    houses = [cusp["house"] for cusp in house_cusps]
    return {
        "planets": {name: planet_view(planets, name) for name in planets},
        "houses": {str(house): house_grades(planets, house_cusps, house) for house in houses},
        "cusps": {
            str(house): {
                "sub_lord": _cusp(house_cusps, house)["sub_lord"],
                "signifies": cuspal_signification(planets, house_cusps, house),
            }
            for house in houses
        },
    }
