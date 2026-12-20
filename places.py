"""Place lookup by name, using the GeoNames city data bundled with geonamescache.

Gives latitude, longitude, and the IANA time zone of a city, so the chart commands
can take a place name instead of coordinates.
"""

import geonamescache


def find_place(name: str, country: str | None = None) -> dict:
    """Return the one city called `name`, optionally within the ISO country code `country`."""
    matches = geonamescache.GeonamesCache().search_cities(
        name, attribute="name", contains_search=False
    )
    if country:
        matches = [city for city in matches if city["countrycode"] == country.upper()]
    if not matches:
        where = f" in {country.upper()}" if country else ""
        raise ValueError(f"no place named {name!r}{where}")
    if len(matches) > 1:
        options = ", ".join(
            f"{city['name']} ({city['countrycode']}, admin {city['admin1code']})" for city in matches
        )
        raise ValueError(f"{name!r} is ambiguous; add --country to choose one of: {options}")
    city = matches[0]
    return {
        "name": city["name"],
        "country": city["countrycode"],
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "timezone": city["timezone"],
        "population": city["population"],
    }
