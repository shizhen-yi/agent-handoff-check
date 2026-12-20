#!/usr/bin/env python3
"""Review a whole handoff or follow one event by position. Reads only the supplied handoff."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff


class _Index:
    """Resolve IDs across all tasks, retaining first positions of exact repeats."""

    def __init__(self, bundle):
        self.first = {}
        self.positions = {}
        self.rows = {}
        self.current = set()
        self.absent = set()
        files = set(bundle["files"])
        claims = {}
        for item in handoff.replay(bundle):
            pos = item["position"]
            self.first[pos] = item.get("duplicate_of", pos)
            if item["exact_duplicate"]:
                continue
            event = item["event"]
            self.rows[pos] = event
            self.positions.setdefault(event["id"], []).append(pos)
            if event["task"] == bundle["target"] and event["rev"] == bundle["revision"]:
                self.current.add(pos)
            if "file" in event and event["file"] not in files:
                self.absent.add(pos)
            elif "file" in event:
                claims.setdefault(event["file"], []).append(pos)

        # One string in the manifest cannot distinguish multiple exports.
        # Repeated notes alone do not create another execution.
        self.groups = []
        self.reused = set()
        for positions in claims.values():
            owners = {(self.rows[p]["task"], self.rows[p]["rev"]) for p in positions}
            attempts = sum(self.rows[p]["type"] in {"work", "done", "unknown"} for p in positions)
            if len(owners) > 1 or attempts > 1:
                self.groups.append(positions)
                self.reused.update(positions)

    def add_groups(self, report, visited):
        groups = [group for group in self.groups if any(p in visited for p in group)]
        if groups:
            report["reused_files"] = groups
        return report

    def matches(self, pos):
        ref = self.rows[pos].get("ref")
        return None if ref is None else self.positions.get(ref, [])


def scan(bundle, *, findings=None):
    """Combine structural findings and all current reference paths, without event text."""
    index = _Index(bundle)
    if findings is None:
        findings = handoff.analyse(bundle)
    structural = [dict(code=item["code"], rows=item["rows"]) for item in findings]
    cycles = []
    unresolved = set()
    ambiguous = set()
    # Each row has at most one unambiguous successor. Cache the verdict of each
    # suffix so a hundred approvals citing one chain do not expand it a hundred times.
    flagged = {}
    for start in index.rows:
        if start not in index.current or start in flagged:
            continue
        pos = start
        path = []
        visited = {}
        while True:
            if pos in flagged:
                review = flagged[pos]
                break
            if pos in visited:
                cycles.append(path[visited[pos]:] + [pos])
                review = True
                break
            visited[pos] = len(path)
            path.append(pos)
            matches = index.matches(pos)
            if matches is None:
                review = False
                break
            if len(matches) != 1:
                problems = ambiguous if matches else unresolved
                problems.add(pos)
                review = True
                break
            pos = matches[0]
        # Propagate only toward the caller. A missing file on a parent does
        # not taint a valid source shared by another parent.
        for pos in reversed(path):
            review = review or pos not in index.current or pos in index.absent or pos in index.reused
            flagged[pos] = review

    review_rows = [p for p in index.rows if p in index.current and flagged[p]]
    report = dict(checked=len(index.current), review_rows=review_rows, cycles=cycles,
                outside_scope=[p for p in index.rows if p in flagged and p not in index.current],
                missing_files=[p for p in index.rows if p in flagged and p in index.absent],
                missing_refs=[p for p in index.rows if p in unresolved],
                ambiguous_refs=[p for p in index.rows if p in ambiguous],
                structural=structural, review=bool(review_rows or structural))
    return index.add_groups(report, flagged)


def _show_reuse(lines, report):
    for group in report.get("reused_files", []):
        lines.append("One filename spans tasks, revisions or execution records at rows "
                     + ", ".join(map(str, group)) + ". Compare the export receipt and the selected copy.")


def display_scan(report):
    def numbers(rows):
        return ", ".join(map(str, rows))

    lines = ["Current rows checked: %d (exact repeats counted once)." % report["checked"]]
    for issue in report["structural"]:
        suffix = " at " + numbers(issue["rows"]) if issue["rows"] else ""
        lines.append("Structural finding: " + issue["code"] + suffix)
    for cycle in report["cycles"]:
        lines.append("Circular reference: " + " -> ".join(map(str, cycle)))
    for field, label in (("outside_scope", "Other task or revision"),
                         ("missing_files", "File absent from manifest"),
                         ("missing_refs", "Missing reference"),
                         ("ambiguous_refs", "Ambiguous reference")):
        if report[field]:
            lines.append(label + " at " + numbers(report[field]))
    _show_reuse(lines, report)
    if report["review_rows"]:
        lines.append("Recheck paths from rows " + numbers(report["review_rows"]) + ".")
        lines.append("Replace --all with --row %d to see one path." % report["review_rows"][0])
    if not report["review"]:
        lines.append("No structural or reference flags.")
    lines.append("Check the underlying evidence and authority before acting.")
    return "\n".join(lines)


def trace(bundle, row):
    """Trace an explicit ref chain without guessing between competing records."""
    events = bundle["events"]
    if type(row) is not int or not 1 <= row <= len(events):
        raise ValueError("row out of range")

    index = _Index(bundle)
    path = []
    scope = []
    missing = []
    visited = {}
    pos = index.first[row]
    report = dict(requested=row, path=path, outside_scope=scope, missing_files=missing)
    while True:
        if pos in visited:
            path.append(pos)
            report.update(end="cycle", cycle=path[visited[pos]:])
            break
        visited[pos] = len(path)
        path.append(pos)
        if pos not in index.current:
            scope.append(pos)
        if pos in index.absent:
            missing.append(pos)
        matches = index.matches(pos)
        if matches is None:
            report["end"] = "no_ref"
            break
        if not matches:
            report["end"] = "missing_ref"
            break
        if len(matches) > 1:
            report.update(end="ambiguous_ref", candidates=matches)
            break
        pos = matches[0]

    index.add_groups(report, visited)
    report["review"] = bool(scope or missing or report.get("reused_files") or report["end"] != "no_ref")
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
    _show_reuse(lines, report)
    lines.append("Positions only. Check the source, conditions and authority before acting.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", action="store_true", help="Structural checks and every current evidence path")
    mode.add_argument("--row", type=int, help="One-based event position")
    parser.add_argument("--json", action="store_true", help="Output positions and flags as JSON")
    args = parser.parse_args()
    try:
        bundle = handoff.load(args.bundle)
        result = scan(bundle) if args.all else trace(bundle, args.row)
    except (OSError, ValueError, RecursionError, OverflowError):
        print("Invalid handoff or event position.", file=sys.stderr)
        return 2
    render = display_scan if args.all else display
    print(json.dumps(result, sort_keys=True) if args.json else render(result))
    return int(result["review"])


if __name__ == "__main__":
    sys.exit(main())
