"""Check planned activity minutes against each available slot and any overall cap."""

import argparse
import re
import sys


def minutes(token):
    if not re.fullmatch(r"[0-9]+", token):
        raise argparse.ArgumentTypeError(f"{token!r} must be whole, nonnegative minutes")
    return int(token)


def block(token):
    """One slot, e.g. 3+5+2. A single 0 means leave this slot unused."""
    parts = [minutes(value) for value in token.split("+")]
    if len(parts) > 1 and 0 in parts:
        raise argparse.ArgumentTypeError("Use 0 alone for an unused slot")
    return sum(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slots", nargs="+", required=True, type=minutes,
                        help="Available minutes in each slot, in order")
    parser.add_argument("--blocks", nargs="+", required=True, type=block,
                        help="One activity sum per slot, e.g. 3+7 5+10+5 0")
    parser.add_argument("--total", type=minutes, help="Optional overall minute limit")
    args = parser.parse_args(argv)
    if len(args.blocks) != len(args.slots):
        parser.error("Provide one activity sum per slot. Use 0 to leave a slot unused.")

    issues = []
    for index, (planned, available) in enumerate(zip(args.blocks, args.slots), 1):
        print(f"Slot {index} | {planned}/{available} min")
        if planned > available:
            issues.append(f"Slot {index} exceeds availability by {planned - available} min")

    capacity = sum(args.slots)
    cap = capacity if args.total is None else min(capacity, args.total)
    used = sum(args.blocks)
    print(f"Total | {used}/{cap} min usable ({capacity} min in listed slots)")
    if used > cap:
        issues.append(f"Plan exceeds usable total by {used - cap} min")
    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1
    print(f"Fits | {cap - used} usable min unallocated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
