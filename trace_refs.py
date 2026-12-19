#!/usr/bin/env python3
"""Follow one event's evidence by position. Reads only the supplied handoff."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff


def trace(bundle, row):
    """Trace an explicit ref chain without guessing between competing records."""
    events = bundle["events"]
    if type(row) is not int or not 1 <= row <= len(events):
        raise ValueError("row out of range")

    first = {}
    positions = {}
    for item in handoff.replay(bundle):
        pos = item["position"]
        first[pos] = item.get("duplicate_of", pos)
        if not item["exact_duplicate"]:
            positions.setdefault(item["event"]["id"], []).append(pos)

    path = []
    scope = []
    missing = []
    files = set(bundle["files"])
    visited = {}
    pos = first[row]
    report = dict(requested=row, path=path, outside_scope=scope, missing_files=missing)
    while True:
        if pos in visited:
            path.append(pos)
            report.update(end="cycle", cycle=path[visited[pos]:])
            break
        visited[pos] = len(path)
        path.append(pos)
        event = events[pos - 1]
        if event["task"] != bundle["target"] or event["rev"] != bundle["revision"]:
            scope.append(pos)
        if "file" in event and event["file"] not in files:
            missing.append(pos)
        if "ref" not in event:
            report["end"] = "no_ref"
            break
        matches = positions.get(event["ref"], [])
        if not matches:
            report["end"] = "missing_ref"
            break
        if len(matches) > 1:
            report.update(end="ambiguous_ref", candidates=matches)
            break
        pos = matches[0]

    report["review"] = bool(scope or missing or report["end"] != "no_ref")
    return report


def display(report):
    lines = ["Rows " + " -> ".join(map(str, report["path"]))]
    if report["requested"] != report["path"][0]:
        lines.append("Exact repeat. Starting at the first occurrence.")
    lines.append({
        "cycle": "Circular reference. Look for independent evidence outside this loop.",
        "missing_ref": "The last row points to a missing event.",
        "ambiguous_ref": "Multiple events match. No branch was selected.",
        "no_ref": "The last row has no further reference.",
    }[report["end"]])
    for field, label in (("candidates", "Candidate rows"),
                         ("outside_scope", "Other task or revision at"),
                         ("missing_files", "File missing from the manifest at")):
        if report.get(field):
            lines.append(label + " " + ", ".join(map(str, report[field])))
    lines.append("Positions only. Check the source, conditions and authority before acting.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle")
    parser.add_argument("--row", required=True, type=int, help="One-based event position")
    parser.add_argument("--json", action="store_true", help="Output positions and flags as JSON")
    args = parser.parse_args()
    try:
        result = trace(handoff.load(args.bundle), args.row)
    except (OSError, ValueError, RecursionError, OverflowError):
        print("Invalid handoff or event position.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True) if args.json else display(result))
    return int(result["review"])


if __name__ == "__main__":
    sys.exit(main())
