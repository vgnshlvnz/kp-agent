"""Command-line access to the time and place calculations."""

import argparse
from datetime import datetime
import json
from zoneinfo import ZoneInfoNotFoundError

from datetimelocation import (
    local_mean_sidereal_time,
    local_to_utc,
    mean_obliquity,
    utc_to_julian_day,
)
from planets import AYANAMSAS, NODE_BODIES, planetary_positions


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate time and place values.")
    parser.add_argument("--local", required=True, help="Local date and time in ISO format")
    parser.add_argument("--zone", required=True, help="IANA time-zone ID")
    parser.add_argument(
        "--longitude", required=True, type=float, help="Longitude in degrees, east positive"
    )
    parser.add_argument("--fold", type=int, choices=(0, 1), help="Choose a repeated local time")
    parser.add_argument(
        "--node", choices=tuple(NODE_BODIES), default="mean", help="Rahu/Ketu node (default: mean)"
    )
    parser.add_argument(
        "--ayanamsa", choices=tuple(AYANAMSAS), default="kp-new",
        help="KP ayanamsa (default: kp-new)",
    )
    args = parser.parse_args()

    try:
        local = datetime.fromisoformat(args.local)
        utc = local_to_utc(local, args.zone, fold=args.fold)
        jd = utc_to_julian_day(utc)
        lst = local_mean_sidereal_time(jd, args.longitude)
        obliquity = mean_obliquity(jd)
        planets = planetary_positions(jd, node=args.node, ayanamsa=args.ayanamsa)
    except (ValueError, ZoneInfoNotFoundError, OverflowError) as exc:
        parser.error(str(exc))

    print(json.dumps({
        "utc": utc.isoformat(),
        "julian_day_utc": jd,
        "local_mean_sidereal_hours": lst,
        "mean_obliquity_degrees": obliquity,
        **planets,
    }))


if __name__ == "__main__":
    main()
