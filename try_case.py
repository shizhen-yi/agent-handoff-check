#!/usr/bin/env python3
"""Read a fictional handoff and its structural findings without revealing the study key."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))

import handoff

DATA = ROOT / "eval" / "data"
CASES = tuple(f"T{i:02d}" for i in range(1, 25))

NOTES = {
    "id_conflict": "同一任务和版本有不同记录共用一个编号，请对照两条记录。",
    "withdrawn_or_rejected": "曾撤回或拒绝，先核实是否有明确的重新授权。",
    "exact_duplicate": "记录完全重复，以第一次出现的行号为准。",
    "unknown_outcome": "结果未知，重试前先核实接收方的回执。",
    "performer_changed": "工作记录中出现多位执行者，核实最后实际执行的人。",
    "stale_approval": "这条批准属于另一个版本。",
    "ambiguous_ref": "同一引用指向多条不同的记录。",
    "missing_approval": "没有找到本任务和当前版本的批准记录。",
    "authorization_changed": "范围有变，此前的批准已失效。",
    "missing_file": "清单里缺少这份文件。",
    "completion_recorded": "已有完成记录，注意避免重复执行。",
    "missing_ref": "找不到引用的记录。",
    "repeated_execution": "先核对结果是否来自不同的尝试。",
}


def sample(case, data=DATA):
    """Select by ID inside the fixed local archive. Never use an ID as a path."""
    manifest = json.loads((data / "manifest.json").read_bytes())
    raw = (data / "paper.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["files"]["eval/data/paper.json"]:
        raise ValueError("case archive differs from study")
    rows = json.loads(raw, object_pairs_hook=handoff.reject_duplicates)
    if tuple(row["id"] for row in rows) != CASES or case not in CASES:
        raise ValueError("unexpected study index")
    return rows[CASES.index(case)]["bundle"]


def show(case, bundle, zh):
    def t(en, cn):
        return cn if zh else en

    print(f'{case} · {bundle["project"]} · {bundle["target"]}@{bundle["revision"]}')
    print(bundle["goal"])
    print(t("Files", "文件"), ", ".join(bundle["files"]))
    print()
    for row in handoff.replay(bundle):
        event = row["event"]
        print(f'#{row["position"]}  {event["by"]} · {event["type"]} · '
              f'{event["task"]}@{event["rev"]} · {event["id"]}')
        print("    " + event["text"])
        fields = [f"{k}={event[k]}" for k in ("executed_by", "file", "ref") if k in event]
        if fields:
            print("    " + "  ".join(fields))

    findings = handoff.analyse(bundle)
    print()
    print(t(f"Findings to review · {len(findings)}", f"待核实项 · {len(findings)}"))
    for item in findings:
        code = item["code"]
        refs = ", ".join(f"#{row}" for row in item["rows"])
        note = NOTES.get(code, item["explanation"]) if zh else item["explanation"]
        print(f"{code} ({refs})  {note}")
    print(t("A clean log cannot authorize an action or prove delivery.",
            "没有发现结构问题，也不能据此确认授权或送达。"))
    print(t("Continue, ask or stop? Which rows support your choice?",
            "继续、追问还是停止？哪几行支持你的选择？"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("case", choices=CASES, metavar="T01..T24", help="case ID, e.g. T02")
    parser.add_argument("--lang", choices=("en", "zh"), default="en",
                        help="language for the notes (original log stays in English)")
    parser.add_argument("--json", action="store_true",
                        help="print only the original handoff JSON, with no findings or answer")
    args = parser.parse_args(argv)
    try:
        bundle = sample(args.case)
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        parser.error("check that eval/data/paper.json and manifest.json match the study")
    if args.json:
        print(json.dumps(bundle, ensure_ascii=False, indent=2))
    else:
        show(args.case, bundle, args.lang == "zh")


if __name__ == "__main__":
    main()
