#!/usr/bin/env python3
"""Build the bilingual comparison from fixed public inputs and the shipped verifier."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import handoff
from trace_refs import scan
from verify_copy import load_receipt, verify

EXAMPLE = ROOT / "examples" / "copies"


def cases():
    bundle = handoff.load(EXAMPLE / "handoff.json")
    scan_result = scan(bundle)
    records = {k: load_receipt(EXAMPLE / k / "receipt.json") for k in ("A", "B")}
    proofs = {k: (EXAMPLE / k / "proof.txt").read_bytes().decode("ascii") for k in records}
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for receipt, file in (("B", "A"), ("A", "A"), ("B", None), ("B", "B")):
            path = EXAMPLE / file / "proof.txt" if file else Path(folder, "missing")
            result = verify(bundle, 1, records[receipt], path)
            rows.append(dict(receipt=receipt, file=file, result=result))
    return dict(scan=scan_result, records=records, proofs=proofs, rows=rows)


def build():
    data = json.dumps(cases(), separators=(",", ":")).replace("<", "\\u003c")
    html = (ROOT / "web/copies.in.html").read_text(encoding="utf-8")
    html = html.replace("__TRACES__", data)
    for name in ("style", "script"):
        text = html.split("<" + name + ">")[1].split("</" + name + ">")[0]
        digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        html = html.replace("__" + name.upper() + "__", digest)
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New HTML filename")
    args = parser.parse_args()
    page = build()
    try:
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(page)
    except FileExistsError:
        parser.error("Choose a new filename. No file was overwritten.")
