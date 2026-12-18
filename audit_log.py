#!/usr/bin/env python3
"""Locate identifier collisions in a JSON Lines archive without exposing its text."""
import argparse
import json
from pathlib import Path
import sys

from handoff import reject_duplicates, MAX_INPUT


def inspect(path, key):
    source = Path(path)
    if not source.is_file() or source.stat().st_size > MAX_INPUT:
        raise ValueError("Expected a regular file up to 10 MiB")
    seen = {}
    count = 0

    def invalid_constant(value):
        raise ValueError("invalid number")

    with source.open(encoding="utf-8-sig") as f:
        for line, raw in enumerate(f, 1):
            if not raw.strip():
                continue
            try:
                item = json.loads(raw, object_pairs_hook=reject_duplicates,
                                  parse_constant=invalid_constant, parse_int=Number, parse_float=Number)
                if not isinstance(item, dict) or type(item.get(key)) is not str or not item[key].strip():
                    raise ValueError("invalid ID")
                # Keep numeric literals distinct from strings, including high-precision numbers.
                signature = canonical(item)
            except (ValueError, RecursionError) as error:
                raise ValueError("Invalid record or ID on line %d" % line) from error
            seen.setdefault(item[key], {}).setdefault(signature, []).append(line)
            count += 1
    if not count:
        raise ValueError("No records")
    collisions = []
    repeats = []
    for variants in seen.values():
        if len(variants) > 1:
            collisions.append(sorted(n for rows in variants.values() for n in rows))
        repeats.extend(rows for rows in variants.values() if len(rows) > 1)
    return dict(records=count, unique_ids=len(seen), exact_repeats=repeats,
                conflicts=collisions, rows_lost_if_overwritten=count - len(seen))


class Number(str):
    """A JSON number stored verbatim for conservative comparison."""


def canonical(value):
    if isinstance(value, dict):
        return ("object", tuple((k, canonical(v)) for k, v in sorted(value.items())))
    if isinstance(value, list):
        return ("array", tuple(canonical(v) for v in value))
    return (type(value).__name__, value)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input")
    p.add_argument("--id", default="id", help="top-level string identifier field")
    args = p.parse_args()
    try:
        report = inspect(args.input, args.id)
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc) if type(exc) is ValueError else "Unreadable archive", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 1 if report["conflicts"] or report["exact_repeats"] else 0


if __name__ == "__main__":
    sys.exit(main())
