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

    print(json.dumps(result))


if __name__ == "__main__":
    main()
