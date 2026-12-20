#!/usr/bin/env python3
"""Render the three fictional handoffs and their real CLI results as one HTML file."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import handoff
from trace_refs import scan, trace


def build():
    samples = []
    for name in ("loop", "v1", "v2"):
        filename = "receipt_" + name + ".json"
        bundle = handoff.load(ROOT / "examples" / "refs" / filename)
        samples.append(dict(filename=filename, bundle=bundle, trace=trace(bundle, 1),
                            scan=scan(bundle)))
    data = json.dumps(samples, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (ROOT / "web" / "receipt.in.html").read_text(encoding="utf-8")
    html = template.replace("__SAMPLES__", data)
    script = html.split("<script>")[1].split("</script>")[0]
    digest = hashlib.sha256(script.encode()).digest()
    return html.replace("__HASH__", base64.b64encode(digest).decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New HTML file")
    args = parser.parse_args()
    try:
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(build())
    except FileExistsError:
        parser.error("Choose a new filename. No file was overwritten.")
