#!/usr/bin/env python3
"""Compare one selected local file with an independently kept export record."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff
from trace_refs import trace

FIELDS = {"project", "task", "rev", "event", "file", "sha256"}


def load_receipt(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > handoff.MAX_INPUT:
        raise ValueError("invalid record")
    receipt = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=handoff.reject_duplicates)
    if not isinstance(receipt, dict) or set(receipt) != FIELDS:
        raise ValueError("invalid fields")
    if not all(isinstance(v, str) and v and v == v.strip() for v in receipt.values()):
        raise ValueError("invalid value")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", receipt["sha256"]):
        raise ValueError("invalid digest")
    json.dumps(receipt, ensure_ascii=False).encode("utf-8")
    return receipt


def digest(path):
    """Only the operator's explicit local path is used. Never open a JSON field."""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError()
    value = hashlib.sha256()
    with file.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def verify(bundle, row, receipt, copy):
    route = trace(bundle, row)
    flags = []
    report = dict(path=route["path"], flags=flags, matched=False,
                  reused_files=route.get("reused_files", []))
    if route["end"] != "no_ref":
        flags.append(route["end"])
    if route["outside_scope"]:
        flags.append("outside_scope")
    if route["missing_files"]:
        flags.append("missing_manifest_entry")
    if flags:
        return report

    events = [bundle["events"][p - 1] for p in route["path"]]
    source = events[-1]
    if source["type"] not in {"work", "done"} or "file" not in source:
        flags.append("no_export")
    if any(e["type"] == "unknown" for e in events):
        flags.append("unknown_outcome")
    if any(e["id"] == source["id"] and e != source for e in bundle["events"]):
        flags.append("ambiguous_export")
    if len({e["file"] for e in events if "file" in e}) > 1:
        flags.append("file_changed_on_path")
    if (bundle["project"], bundle["target"], bundle["revision"]) != (
            receipt["project"], receipt["task"], receipt["rev"]):
        flags.append("receipt_scope")
    if receipt["event"] != source["id"]:
        flags.append("different_export")
    if receipt["file"] != source.get("file"):
        flags.append("different_file")
    if flags:
        return report
    try:
        if digest(copy) != receipt["sha256"].lower():
            flags.append("different_bytes")
    except (OSError, ValueError):
        flags.append("copy_unavailable")
    report["matched"] = not flags
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle")
    parser.add_argument("--row", type=int, required=True, help="Starting event position, from 1")
    parser.add_argument("--receipt", required=True, help="Export receipt JSON, kept independently")
    parser.add_argument("--copy", required=True, help="Local copy explicitly chosen for this check")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        bundle = handoff.load(args.bundle)
        receipt = load_receipt(args.receipt)
        report = verify(bundle, args.row, receipt, args.copy)
        status = 0 if report["matched"] else 1
    except (OSError, ValueError, RecursionError, OverflowError):
        report = dict(path=[], flags=["invalid_input"], matched=False, reused_files=[])
        status = 2
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        if report["path"]:
            print("Rows " + " -> ".join(map(str, report["path"])))
        if report["matched"]:
            print("Selected copy matches the cited export record.")
        else:
            print("Check failed: " + ", ".join(report["flags"]))
        print("Local comparison only. Verify the receipt source, delivery and authority separately.")
    return status


if __name__ == "__main__":
    sys.exit(main())
