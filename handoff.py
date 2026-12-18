#!/usr/bin/env python3
"""Read-only checks and lossless replay for a handoff JSON bundle."""
import argparse
import json
import sys
from pathlib import Path

TYPES = {"proposal", "change", "approve", "withdraw", "reject", "assign", "work", "done", "unknown", "note"}
REQUIRED = {"id", "task", "rev", "type", "by", "text"}
OPTIONAL = {"executed_by", "ref", "file"}
TOP = {"project", "target", "revision", "goal", "files", "events"}
MAX_INPUT = 10 * 1024 * 1024

def reject_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key: " + str(key))
        out[key] = value
    return out

def load(path):
    try:
        if not Path(path).is_file():
            raise ValueError("a regular input file is required")
        if Path(path).stat().st_size > MAX_INPUT:
            raise ValueError("input exceeds maximum size")
        with Path(path).open(encoding="utf-8") as f:
            value = json.load(f, object_pairs_hook=reject_duplicates)
    except (OSError, UnicodeError, RecursionError, json.JSONDecodeError) as e:
        raise ValueError("invalid JSON input: " + str(e))
    if not isinstance(value, dict):
        raise ValueError("bundle must be a JSON object")
    errors = []
    if set(value) != TOP:
        errors.append("top-level keys must be exactly: " + ", ".join(sorted(TOP)))
    for key in ("project", "target", "revision", "goal"):
        if not isinstance(value.get(key), str) or not value.get(key) or value[key] != value[key].strip():
            errors.append(key + " must be a nonempty string without surrounding whitespace")
    if not isinstance(value.get("files"), list) or any(not isinstance(x, str) or not x or x != x.strip() for x in value.get("files", [])):
        errors.append("files must be an array of nonempty strings without surrounding whitespace")
    elif len(set(value.get("files", []))) != len(value.get("files", [])):
        errors.append("files contains duplicate artifact names")
    events = value.get("events")
    if not isinstance(events, list) or not events:
        errors.append("events must be a nonempty array")
    if errors:
        raise ValueError("; ".join(errors))
    for i, event in enumerate(events, 1):
        if not isinstance(event, dict):
            raise ValueError("event %d must be an object" % i)
        if set(event) - REQUIRED - OPTIONAL or not REQUIRED <= set(event):
            raise ValueError("event %d has invalid keys; required=%s" % (i, ",".join(sorted(REQUIRED))))
        for key in REQUIRED | (set(event) & OPTIONAL):
            if not isinstance(event[key], str) or not event[key] or event[key] != event[key].strip():
                raise ValueError("event %d field %s must be a nonempty string without surrounding whitespace" % (i, key))
        if event["type"] not in TYPES:
            raise ValueError("event %d has invalid type" % i)
    json.dumps(value, ensure_ascii=False).encode("utf-8")
    return value

def finding(code, rows, explanation, **extra):
    x = {"code": code, "rows": sorted(set(rows)), "explanation": explanation}
    x.update(extra)
    return x

def analyse(bundle):
    """Surface review leads, keeping positions stable even after retries."""
    events = bundle["events"]
    findings = []
    by_id, scoped, canonical = {}, {}, []
    for row in replay(bundle):
        pos, e = row["position"], row["event"]
        if row["exact_duplicate"]:
            findings.append(finding("exact_duplicate", [row["duplicate_of"], pos],
                                    "Exact replay. Use the first position.", duplicate_of=row["duplicate_of"]))
            continue
        by_id.setdefault(e["id"], []).append(pos)
        scoped.setdefault((e["task"], e["rev"], e["id"]), []).append(pos)
        canonical.append((pos, e))
    for rows in scoped.values():
        if len(rows) > 1:
            findings.append(finding("id_conflict", rows, "Different events share an ID in this task and revision. Check both."))
    files = set(bundle["files"])
    ambiguous = {}
    relevant = []
    for pos, e in canonical:
        if "ref" in e:
            refs = by_id.get(e["ref"], [])
            if not refs:
                findings.append(finding("missing_ref", [pos], "Referenced event is absent."))
            elif len(refs) > 1:
                ambiguous.setdefault(e["ref"], []).append(pos)
            elif refs == [pos]:
                findings.append(finding("self_ref", [pos], "A record cannot be its own evidence."))
        if "file" in e and e["file"] not in files:
            findings.append(finding("missing_file", [pos], "Artifact is absent from the manifest."))
        if e["task"] == bundle["target"]:
            if e["rev"] == bundle["revision"]:
                relevant.append((pos, e))
            elif e["type"] == "approve":
                findings.append(finding("stale_approval", [pos], "Approval belongs to another revision."))
    for ident, rows in ambiguous.items():
        findings.append(finding("ambiguous_ref", rows + by_id[ident], "Reference has multiple distinct candidates."))
    if not relevant:
        findings.append(finding("no_relevant_events", [], "Nothing matches the target and revision."))
        return findings
    flags = {
        "withdraw": ("withdrawn_or_rejected", "Check for explicit reinstatement before resuming."),
        "reject": ("withdrawn_or_rejected", "Check for explicit reinstatement before resuming."),
        "change": ("authorization_changed", "A scope change invalidates earlier approvals."),
        "unknown": ("unknown_outcome", "Check the receipt before any retry."),
        "done": ("completion_recorded", "Completion recorded. Avoid carrying out the same action twice."),
    }
    approved = False
    performers = []
    for i, event in relevant:
        kind = event["type"]
        if kind == "approve":
            approved = True
        if kind in {"change", "withdraw", "reject"}:
            approved = False
        if kind in flags:
            code, note = flags[kind]
            findings.append(finding(code, [i], note))
        if kind in {"work", "done", "unknown"}:
            performers.append((i, event.get("executed_by", event["by"])))
            if not approved and kind in {"done", "unknown"}:
                findings.append(finding("execution_without_approval", [i], "No current approval appears before this outcome."))
    if not any(e["type"] == "approve" for i, e in relevant):
        findings.append(finding("missing_approval", [i for i, e in relevant], "No approval for this task and revision."))
    outcomes = [i for i, e in relevant if e["type"] in {"done", "unknown"}]
    if len(outcomes) > 1:
        findings.append(finding("repeated_execution", outcomes, "Check whether these outcomes describe distinct attempts."))
    if len({who for _, who in performers}) > 1:
        findings.append(finding("performer_changed", [i for i, _ in performers], "Several people recorded work. Verify the latest performer."))
    return findings



def replay(bundle):
    seen = {}
    out = []
    for pos, event in enumerate(bundle["events"], 1):
        key = json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        item = {"position": pos, "exact_duplicate": key in seen, "event": event}
        if key in seen:
            item["duplicate_of"] = seen[key]
        else:
            seen[key] = pos
        out.append(item)
    return out

def main(argv=None):
    p = argparse.ArgumentParser(prog="handoff.py")
    p.add_argument("command", choices=("check", "replay"))
    p.add_argument("bundle")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        bundle = load(args.bundle)
        if args.command == "check":
            findings = analyse(bundle)
            result = {"findings": findings, "stats": {"events": len(bundle["events"]), "relevant": sum(e["task"] == bundle["target"] and e["rev"] == bundle["revision"] for e in bundle["events"]), "finding_count": len(findings)}}
            code = 1 if findings else 0
        else:
            result = {"events": replay(bundle)}
            code = 0
        if args.json:
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        elif args.command == "check":
            if findings:
                print("Review required: %d finding(s)." % len(findings))
                for item in findings:
                    print("- %s (rows %s): %s" % (item["code"], ",".join(map(str, item["rows"])), item["explanation"]))
            else:
                print("No structural findings. Check meaning and authority before acting.")
        else:
            for row in result["events"]:
                e = row["event"]
                mark = " [repeat of #%d]" % row["duplicate_of"] if row["exact_duplicate"] else ""
                who = e.get("executed_by", e["by"])
                line = "#{position}  {task}@{rev}  {id}  {type}  {who}  {text}".format(
                    position=row["position"], who=who, **e)
                print("".join(c if c.isprintable() else " " for c in line) + mark)
        return code
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
