"""Command-line access to the time and place calculations."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ayanamsa import DEFAULT_AYANAMSA, SYSTEMS
from chart import add_houses, chart_values
from datetimelocation import (
    julian_day_to_utc,
    local_mean_sidereal_time,
    local_to_utc,
    mean_obliquity,
    utc_to_julian_day,
)
from horary import horary_chart
from places import find_place
from ruling import day_of, ruling_planets, sunrise_jd
from planets import NODE_BODIES, planetary_positions
from relations import summarize as relations_summary
from timing import LIFETIME_YEARS, YEAR_DAYS, balance_at_birth, periods, running
from significators import GRADE_LEGEND, PLANET_VIEW_LABELS, summarize as significator_summary
from zodiac import kp_table, lords_at


SUBCOMMANDS = (
    "time", "planets", "range", "ayanamsas", "zodiac", "relations", "significators", "place",
    "dasha", "running", "sunrise", "ruling", "horary",
)
FORMATS = ("json", "text", "table")
AYANAMSA_FORMATS = ("table", "json")
ZODIAC_FORMATS = ("table", "json")
MAX_RANGE_SAMPLES = 10000


def _utc_date(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid ISO date: {value!r}") from exc
    if parsed.tzinfo is not None:
        raise argparse.ArgumentTypeError("dates must not include a time zone; they are read as UTC")
    return parsed.replace(tzinfo=timezone.utc)


def _add_planet_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--node", choices=tuple(NODE_BODIES), default="mean", help="Rahu/Ketu node (default: mean)"
    )
    parser.add_argument(
        "--ayanamsa", choices=tuple(s.slug for s in SYSTEMS), default=DEFAULT_AYANAMSA,
        help=f"Ayanamsa (default: {DEFAULT_AYANAMSA}; see the ayanamsas command)",
    )


def _add_placement_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--local", required=True, help="Local date and time in ISO format")
    parser.add_argument("--fold", type=int, choices=(0, 1), help="Choose a repeated local time")
    parser.add_argument("--place", help="Place name, looked up in the GeoNames city data")
    parser.add_argument("--country", help="ISO country code, to choose between places with one name")
    parser.add_argument("--zone", help="IANA time-zone ID (default: the place's zone)")
    parser.add_argument("--latitude", type=float, help="Latitude in degrees, north positive")
    parser.add_argument("--longitude", type=float, help="Longitude in degrees, east positive")
    _add_planet_arguments(parser)


def _add_horary_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--horary", type=int, metavar="N",
        help="Use the cusps of horary number N (1-249) in place of the cusps of the moment",
    )


def _location(
    args: argparse.Namespace, parser: argparse.ArgumentParser, needs_longitude: bool = True
) -> tuple[float, float | None, str]:
    if args.place:
        try:
            place = find_place(args.place, args.country)
        except ValueError as exc:
            parser.error(str(exc))
        return place["latitude"], place["longitude"], args.zone or place["timezone"]
    if args.country:
        parser.error("--country needs --place")
    wanted = "--latitude, --longitude and --zone" if needs_longitude else "--latitude and --zone"
    if args.latitude is None or args.zone is None or (needs_longitude and args.longitude is None):
        parser.error(f"give --place, or {wanted}")
    return args.latitude, args.longitude, args.zone


def _placed_chart(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[str, dict, dict]:
    """Return the moment, the positions, and the chart, with each planet placed in a house.

    With a horary number the cusps are that number's, and the longitude is not needed.
    """
    horary = getattr(args, "horary", None)
    latitude, longitude, zone = _location(args, parser, needs_longitude=horary is None)
    try:
        local = datetime.fromisoformat(args.local)
        utc = local_to_utc(local, zone, fold=args.fold)
        jd = utc_to_julian_day(utc)
        positions = planetary_positions(jd, node=args.node, ayanamsa=args.ayanamsa, civil=local)
        if horary is None:
            chart = chart_values(jd, latitude, longitude, args.ayanamsa, civil=local)
        else:
            chart = horary_chart(horary, jd, latitude, args.ayanamsa, civil=local)
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))
    add_houses(positions["planets"], chart["house_cusps"])
    return _iso(jd, zone), positions, chart


def _placed_planets(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[dict, list[dict]]:
    _, positions, chart = _placed_chart(args, parser)
    return positions["planets"], chart["house_cusps"]


def _iso(jd: float, zone: str) -> str:
    return julian_day_to_utc(jd).replace(microsecond=0).astimezone(ZoneInfo(zone)).isoformat()


def _jd_at_local(text: str, zone: str, parser: argparse.ArgumentParser) -> float:
    try:
        return utc_to_julian_day(local_to_utc(datetime.fromisoformat(text), zone))
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))


def _period_rows(rows: list[dict], zone: str) -> list[dict]:
    return [
        {
            "level": row["level"],
            "lord": row["lord"],
            "start": _iso(row["start_jd"], zone),
            "end": _iso(row["end_jd"], zone),
        }
        for row in rows
    ]


def _birth_moon(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[float, float]:
    """Return the birth Julian day and the Moon's sidereal longitude at birth."""
    birth_jd = _jd_at_local(args.local, args.zone, parser)
    try:
        moon = planetary_positions(
            birth_jd, node=args.node, ayanamsa=args.ayanamsa, civil=datetime.fromisoformat(args.local)
        )["planets"]["Moon"]["sidereal_longitude"]
    except ValueError as exc:
        parser.error(str(exc))
    return birth_jd, moon


def _names(items: list) -> str:
    return ", ".join(str(item) for item in items) or "-"


def _format_significators(summary: dict) -> str:
    lines = ["Planets (strongest first)"]
    for name, view in summary["planets"].items():
        lines.append(f"  {name} (star lord {view['star_lord']})")
        for group, label in PLANET_VIEW_LABELS.items():
            lines.append(f"    {label}: {_names(view[group])}")
    lines += ["", "Houses (grades A-D)"]
    lines.append("  " + "; ".join(f"{grade} = {meaning}" for grade, meaning in GRADE_LEGEND.items()))
    for house, grades in summary["houses"].items():
        lines.append(f"  House {house}  owner {grades['owner']}")
        for grade in ("A", "B", "C", "D"):
            lines.append(f"    {grade}  {GRADE_LEGEND[grade]}: {_names(grades[grade])}")
    lines += ["", "Cusps (sub lord signification)"]
    for house, cusp in summary["cusps"].items():
        signified = "; ".join(
            f"house {item['house']} ({', '.join(item['reasons'])})" for item in cusp["signifies"]
        ) or "-"
        lines.append(f"  Cusp {house}  sub lord {cusp['sub_lord']} signifies: {signified}")
    return "\n".join(lines)


def _add_shared_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--local", required=True, help="Local date and time in ISO format")
    parser.add_argument("--zone", required=True, help="IANA time-zone ID")
    parser.add_argument("--fold", type=int, choices=(0, 1), help="Choose a repeated local time")
    _add_planet_arguments(parser)
    parser.add_argument(
        "--format", choices=FORMATS, default="json", help="Output format (default: json)"
    )
    parser.add_argument(
        "--chart", action="store_true",
        help="Add ascendant, Placidus house cusps, and sub-lords (needs --latitude and --longitude)",
    )
    parser.add_argument(
        "--latitude", type=float, help="Latitude in degrees, north positive (with --chart)"
    )


def _range_lines(
    start: datetime, end: datetime, step_days: int, node: str, ayanamsa: str
) -> list[str]:
    if end < start:
        raise ValueError("--end must not be before --start")
    if step_days < 1:
        raise ValueError("--step-days must be at least 1")
    count = (end - start) // timedelta(days=step_days) + 1
    if count > MAX_RANGE_SAMPLES:
        raise ValueError(f"range has {count} samples; the limit is {MAX_RANGE_SAMPLES}")

    samples = []
    for index in range(count):
        when = start + timedelta(days=step_days * index)
        planets = planetary_positions(
            utc_to_julian_day(when), node=node, ayanamsa=ayanamsa, civil=when
        )["planets"]
        samples.append((when, planets))

    lines = []
    for (previous_when, previous), (when, planets) in zip(samples, samples[1:]):
        lines.append(json.dumps({"utc": previous_when.isoformat(), "planets": previous}))
        for name, planet in planets.items():
            if planet["retrograde"] != previous[name]["retrograde"]:
                lines.append(json.dumps({
                    "event": "retrograde_start" if planet["retrograde"] else "retrograde_end",
                    "body": name,
                    "between": [previous_when.isoformat(), when.isoformat()],
                }))
    last_when, last_planets = samples[-1]
    lines.append(json.dumps({"utc": last_when.isoformat(), "planets": last_planets}))
    return lines


def _aligned(rows: list[tuple[str, ...]]) -> list[str]:
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    return [
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip()
        for row in rows
    ]


def _dms(degrees: float) -> str:
    seconds = round(degrees * 3600, 2)
    whole, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    text = f"{int(secs):02d}" if secs == int(secs) else f"{secs:05.2f}"
    return f"{int(whole)}°{int(minutes):02d}'{text}\""


def _format_kp_table(output_format: str) -> str:
    rows = kp_table()
    if output_format == "json":
        return json.dumps(rows)
    header = ("No", "From", "To", "Sign", "Star", "Star lord", "Sub lord")
    body = [
        (str(row["no"]), _dms(row["from"]), _dms(row["to"]), row["sign"],
         row["star"], row["star_lord"], row["sub_lord"])
        for row in rows
    ]
    return "\n".join(_aligned([header, *body]))


def _format_lookup(longitude: float, output_format: str) -> str:
    result = {"longitude": longitude, **lords_at(longitude)}
    if output_format == "json":
        return json.dumps(result)
    return "\n".join(_aligned([(key, str(value)) for key, value in result.items()]))


def _format_ayanamsas(output_format: str) -> str:
    if output_format == "json":
        return json.dumps([
            {"slug": item.slug, "name": item.name, "source": item.source, "kind": item.kind}
            for item in SYSTEMS
        ])
    header = ("Slug", "Name", "Source", "Kind")
    rows = [(item.slug, item.name, item.source, item.kind) for item in SYSTEMS]
    return "\n".join(_aligned([header, *rows]))


def _format_result(result: dict, output_format: str) -> str:
    if output_format == "json":
        return json.dumps(result)

    lines = [f"{key}: {value}" for key, value in result.items() if key != "planets"]
    rows = [
        (
            name,
            f"{planet['tropical_longitude']:.5f}",
            f"{planet['sidereal_longitude']:.5f}",
            f"{planet['speed']:.5f}",
            "yes" if planet["retrograde"] else "no",
        )
        for name, planet in result["planets"].items()
    ]
    if output_format == "text":
        lines += [
            f"{name}: tropical {tropical}, sidereal {sidereal}, speed {speed}, retrograde {retro}"
            for name, tropical, sidereal, speed, retro in rows
        ]
        return "\n".join(lines)

    header = ("Body", "Tropical", "Sidereal", "Speed", "Retrograde")
    lines += _aligned([header, *rows])
    return "\n".join(lines)


def main() -> None:
    argv = sys.argv[1:]
    if not argv or argv[0] not in (*SUBCOMMANDS, "-h", "--help"):
        argv = ["time", *argv]

    parser = argparse.ArgumentParser(description="Calculate time and place values.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    time_parser = subparsers.add_parser("time", help="civil time, sidereal time, and planets")
    _add_shared_arguments(time_parser)
    time_parser.add_argument(
        "--longitude", required=True, type=float, help="Longitude in degrees, east positive"
    )

    planets_parser = subparsers.add_parser("planets", help="planet positions only")
    _add_shared_arguments(planets_parser)
    planets_parser.add_argument(
        "--longitude", type=float, help="Longitude in degrees, east positive (with --chart)"
    )

    range_parser = subparsers.add_parser(
        "range", help="planet positions and retrograde changes over a date range"
    )
    range_parser.add_argument(
        "--start", required=True, type=_utc_date, help="Start date, read as UTC (YYYY-MM-DD)"
    )
    range_parser.add_argument(
        "--end", required=True, type=_utc_date, help="End date, read as UTC (YYYY-MM-DD)"
    )
    range_parser.add_argument(
        "--step-days", required=True, type=int, help="Days between samples (at least 1)"
    )
    _add_planet_arguments(range_parser)

    ayanamsas_parser = subparsers.add_parser("ayanamsas", help="list the available ayanamsas")
    ayanamsas_parser.add_argument(
        "--format", choices=AYANAMSA_FORMATS, default="table", help="Output format (default: table)"
    )

    zodiac_parser = subparsers.add_parser(
        "zodiac", help="sign, star, and sub lords of a sidereal longitude"
    )
    zodiac_mode = zodiac_parser.add_mutually_exclusive_group(required=True)
    zodiac_mode.add_argument("--longitude", type=float, help="Sidereal longitude in degrees")
    zodiac_mode.add_argument("--table", action="store_true", help="Print the 249-row KP sub table")
    zodiac_parser.add_argument(
        "--format", choices=ZODIAC_FORMATS, default="table", help="Output format (default: table)"
    )

    relations_parser = subparsers.add_parser(
        "relations", help="conjunctions, aspects, and Rahu/Ketu agents"
    )
    _add_placement_arguments(relations_parser)
    _add_horary_option(relations_parser)

    place_parser = subparsers.add_parser("place", help="look up a place's coordinates and time zone")
    place_parser.add_argument("name", help="Place name, for example Setapak")
    place_parser.add_argument("--country", help="ISO country code, to choose between places with one name")

    significators_parser = subparsers.add_parser(
        "significators", help="planet view, house grades A-D, and cuspal signification"
    )
    _add_placement_arguments(significators_parser)
    _add_horary_option(significators_parser)
    significators_parser.add_argument(
        "--format", choices=("text", "json"), default="text", help="Output format (default: text)"
    )

    dasha_parser = subparsers.add_parser("dasha", help="Vimshottari balance at birth and dasha periods")
    dasha_parser.add_argument("--local", required=True, help="Birth date and time, local, ISO format")
    dasha_parser.add_argument("--zone", required=True, help="IANA time-zone ID of the birth place")
    dasha_parser.add_argument("--from", dest="start", help="Window start, local (default: birth)")
    dasha_parser.add_argument("--to", dest="end", help="Window end, local (default: 120 years after birth)")
    dasha_parser.add_argument(
        "--depth", type=int, choices=(1, 2, 3, 4), default=2,
        help="Levels to list: 1 dasha, 2 bhukti, 3 antara, 4 sookshma (default: 2)",
    )
    _add_planet_arguments(dasha_parser)

    running_parser = subparsers.add_parser("running", help="periods running on a date, and transits")
    running_parser.add_argument("--local", required=True, help="Birth date and time, local, ISO format")
    running_parser.add_argument("--zone", required=True, help="IANA time-zone ID of the birth place")
    running_parser.add_argument("--at", required=True, help="Date and time to examine, local, ISO format")
    _add_planet_arguments(running_parser)

    sunrise_parser = subparsers.add_parser("sunrise", help="sunrise for the date, and the next sunrise")
    _add_placement_arguments(sunrise_parser)

    ruling_parser = subparsers.add_parser("ruling", help="ruling planets at a moment of judgement")
    _add_placement_arguments(ruling_parser)
    ruling_parser.add_argument(
        "--sub", action="store_true", help="Also list the sub lords of the Lagna and the Moon"
    )

    horary_parser = subparsers.add_parser(
        "horary", help="horary (prashna) chart: cusps from a number, planets of the moment"
    )
    horary_parser.add_argument("horary", type=int, metavar="number", help="Horary number, 1 to 249")
    _add_placement_arguments(horary_parser)

    args = parser.parse_args(argv)

    if args.command == "horary":
        moment, positions, chart = _placed_chart(args, parser)
        print(json.dumps({"number": args.horary, "moment": moment, **chart, **positions}))
        return

    if args.command == "dasha":
        birth_jd, moon = _birth_moon(args, parser)
        start = _jd_at_local(args.start, args.zone, parser) if args.start else birth_jd
        end = (
            _jd_at_local(args.end, args.zone, parser) if args.end
            else birth_jd + LIFETIME_YEARS * YEAR_DAYS
        )
        if end < start:
            parser.error("--to must not be before --from")
        rows = periods(birth_jd, moon, args.depth, start, end)
        print(json.dumps({"balance": balance_at_birth(moon), "periods": _period_rows(rows, args.zone)}))
        return

    if args.command == "running":
        birth_jd, moon = _birth_moon(args, parser)
        at_jd = _jd_at_local(args.at, args.zone, parser)
        chain = running(birth_jd, moon, at_jd)
        try:
            planets = planetary_positions(
                at_jd, node=args.node, ayanamsa=args.ayanamsa, civil=datetime.fromisoformat(args.at)
            )["planets"]
        except ValueError as exc:
            parser.error(str(exc))
        names = list(dict.fromkeys(["Sun", "Moon", *(row["lord"] for row in chain)]))
        transits = {
            name: {key: planets[name][key] for key in ("sidereal_longitude", "sign", "star", "sub_lord")}
            for name in names
        }
        print(json.dumps({
            "at": _iso(at_jd, args.zone),
            "running": _period_rows(chain, args.zone),
            "transits": transits,
        }))
        return

    if args.command in ("sunrise", "ruling"):
        latitude, longitude, zone = _location(args, parser)
        try:
            moment = datetime.fromisoformat(args.local)
            if args.command == "sunrise":
                day = moment.date()
                rise = sunrise_jd(day, zone, latitude, longitude)
                next_rise = sunrise_jd(day + timedelta(days=1), zone, latitude, longitude)
                print(json.dumps({
                    "date": day.isoformat(),
                    "sunrise": _iso(rise, zone),
                    "next_sunrise": _iso(next_rise, zone),
                }))
                return
            utc = local_to_utc(moment, zone, fold=args.fold)
            jd = utc_to_julian_day(utc)
            positions = planetary_positions(jd, node=args.node, ayanamsa=args.ayanamsa, civil=moment)
            chart = chart_values(jd, latitude, longitude, args.ayanamsa, civil=moment)
            day_lord, day_start = day_of(moment, zone, latitude, longitude)
        except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
            parser.error(str(exc))
        print(json.dumps({
            "moment": _iso(jd, zone),
            "day_lord": day_lord,
            "vedic_day_starts": _iso(day_start, zone),
            **ruling_planets(positions["planets"], chart["ascendant"], day_lord, args.sub),
        }))
        return

    if args.command == "place":
        try:
            place = find_place(args.name, args.country)
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(place))
        return

    if args.command == "relations":
        planets, _ = _placed_planets(args, parser)
        print(json.dumps(relations_summary(planets)))
        return

    if args.command == "significators":
        planets, cusps = _placed_planets(args, parser)
        summary = significator_summary(planets, cusps)
        print(json.dumps(summary) if args.format == "json" else _format_significators(summary))
        return

    if args.command == "zodiac":
        try:
            output = (
                _format_kp_table(args.format) if args.table
                else _format_lookup(args.longitude, args.format)
            )
        except ValueError as exc:
            parser.error(str(exc))
        print(output)
        return

    if args.command == "ayanamsas":
        print(_format_ayanamsas(args.format))
        return

    if args.command == "range":
        try:
            lines = _range_lines(
                args.start, args.end, args.step_days, args.node, args.ayanamsa
            )
        except ValueError as exc:
            parser.error(str(exc))
        print("\n".join(lines))
        return

    if args.chart and (args.latitude is None or args.longitude is None):
        parser.error("--chart requires --latitude and --longitude")

    try:
        local = datetime.fromisoformat(args.local)
        utc = local_to_utc(local, args.zone, fold=args.fold)
        jd = utc_to_julian_day(utc)
        result = {"utc": utc.isoformat(), "julian_day_utc": jd}
        if args.command == "time":
            result["local_mean_sidereal_hours"] = local_mean_sidereal_time(jd, args.longitude)
            result["mean_obliquity_degrees"] = mean_obliquity(jd)
        positions = planetary_positions(
            jd, node=args.node, ayanamsa=args.ayanamsa, civil=local
        )
        if args.chart:
            chart = chart_values(jd, args.latitude, args.longitude, args.ayanamsa, civil=local)
            add_houses(positions["planets"], chart["house_cusps"])
            result.update(chart)
        result.update(positions)
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))

    print(_format_result(result, args.format))


if __name__ == "__main__":
    main()
