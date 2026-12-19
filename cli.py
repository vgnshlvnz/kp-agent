"""Command-line access to the time and place calculations."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import sys
from zoneinfo import ZoneInfoNotFoundError

from ayanamsa import DEFAULT_AYANAMSA, SYSTEMS
from chart import add_houses, chart_values
from datetimelocation import (
    local_mean_sidereal_time,
    local_to_utc,
    mean_obliquity,
    utc_to_julian_day,
)
from planets import NODE_BODIES, planetary_positions
from relations import summarize
from zodiac import kp_table, lords_at


SUBCOMMANDS = ("time", "planets", "range", "ayanamsas", "zodiac", "relations")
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
    relations_parser.add_argument("--local", required=True, help="Local date and time in ISO format")
    relations_parser.add_argument("--zone", required=True, help="IANA time-zone ID")
    relations_parser.add_argument("--fold", type=int, choices=(0, 1), help="Choose a repeated local time")
    relations_parser.add_argument(
        "--latitude", required=True, type=float, help="Latitude in degrees, north positive"
    )
    relations_parser.add_argument(
        "--longitude", required=True, type=float, help="Longitude in degrees, east positive"
    )
    _add_planet_arguments(relations_parser)

    args = parser.parse_args(argv)

    if args.command == "relations":
        try:
            local = datetime.fromisoformat(args.local)
            utc = local_to_utc(local, args.zone, fold=args.fold)
            jd = utc_to_julian_day(utc)
            positions = planetary_positions(jd, node=args.node, ayanamsa=args.ayanamsa, civil=local)
            chart = chart_values(jd, args.latitude, args.longitude, args.ayanamsa, civil=local)
        except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
            parser.error(str(exc))
        add_houses(positions["planets"], chart["house_cusps"])
        print(json.dumps(summarize(positions["planets"])))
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
