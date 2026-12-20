"""Command-line access to the time and place calculations."""

import argparse
from datetime import datetime
import json
import sys
from zoneinfo import ZoneInfoNotFoundError

from datetimelocation import (
    local_mean_sidereal_time,
    local_to_utc,
    mean_obliquity,
    utc_to_julian_day,
)
from planets import AYANAMSAS, NODE_BODIES, planetary_positions


SUBCOMMANDS = ("time", "planets")
FORMATS = ("json", "text", "table")


def _add_shared_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--local", required=True, help="Local date and time in ISO format")
    parser.add_argument("--zone", required=True, help="IANA time-zone ID")
    parser.add_argument("--fold", type=int, choices=(0, 1), help="Choose a repeated local time")
    parser.add_argument(
        "--node", choices=tuple(NODE_BODIES), default="mean", help="Rahu/Ketu node (default: mean)"
    )
    parser.add_argument(
        "--ayanamsa", choices=tuple(AYANAMSAS), default="kp-new",
        help="KP ayanamsa (default: kp-new)",
    )
    parser.add_argument(
        "--format", choices=FORMATS, default="json", help="Output format (default: json)"
    )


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
    table = [header, *rows]
    widths = [max(len(row[column]) for row in table) for column in range(len(header))]
    lines += [
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip()
        for row in table
    ]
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

    args = parser.parse_args(argv)

    try:
        local = datetime.fromisoformat(args.local)
        utc = local_to_utc(local, args.zone, fold=args.fold)
        jd = utc_to_julian_day(utc)
        result = {"utc": utc.isoformat(), "julian_day_utc": jd}
        if args.command == "time":
            result["local_mean_sidereal_hours"] = local_mean_sidereal_time(jd, args.longitude)
            result["mean_obliquity_degrees"] = mean_obliquity(jd)
        result.update(planetary_positions(jd, node=args.node, ayanamsa=args.ayanamsa))
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))

    print(_format_result(result, args.format))


if __name__ == "__main__":
    main()
