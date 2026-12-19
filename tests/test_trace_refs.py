import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import handoff
from trace_refs import trace


def event(key, ref=None, **fields):
    row = dict(id=key, task="release", rev="v2", type="note", by="Uma", text="private note")
    if ref is not None:
        row["ref"] = ref
    row.update(fields)
    return row


def bundle(*events):
    return dict(project="proof", target="release", revision="v2", goal="Print",
                files=["receipt.pdf"], events=list(events))


def cli(source, row):
    return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "trace_refs.py"),
                           str(source), "--row", str(row), "--json"],
                          capture_output=True, text=True, timeout=10)


class TraceTests(unittest.TestCase):
    def test_loop_enters_after_the_first_row(self):
        path = ROOT / "examples/refs/receipt_loop.json"
        self.assertEqual(handoff.analyse(handoff.load(path)), [])
        result = cli(path, 1)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), dict(
            requested=1, path=[1, 2, 3, 2], cycle=[2, 3, 2], end="cycle",
            review=True, outside_scope=[], missing_files=[]))

    def test_exact_replay_uses_first_row_even_if_field_order_changes(self):
        a = event("a", "b")
        b = event("b", file="receipt.pdf")
        copy = dict(reversed(list(a.items())))
        result = trace(bundle(a, b, copy, b), 3)
        self.assertEqual(result["requested"], 3)
        self.assertEqual(result["path"], [1, 2])
        self.assertEqual(result["end"], "no_ref")
        self.assertFalse(result["review"])

    def test_competing_sources_are_not_resolved_by_task_match_or_recency(self):
        a = event("a", "b")
        b = event("b")
        result = trace(bundle(a, b, b, event("b", rev="v1")), 1)
        self.assertEqual(result["end"], "ambiguous_ref")
        self.assertEqual(result["path"], [1])
        self.assertEqual(result["candidates"], [2, 4])
        self.assertTrue(result["review"])

    def test_self_reference_and_missing_reference(self):
        b = bundle(event("a", "a"), event("b", "missing"))
        self.assertEqual(trace(b, 1)["cycle"], [1, 1])
        self.assertEqual(trace(b, 2)["end"], "missing_ref")
        self.assertTrue(trace(b, 2)["review"])

    def test_flags_only_visited_scope_and_file_gaps(self):
        b = bundle(event("a", "b"), event("b", "c", rev="v1"),
                   event("c", task="quote", file="draft.pdf"), event("d", file="no"))
        report = trace(b, 1)
        self.assertEqual(report["end"], "no_ref")
        self.assertEqual(report["missing_files"], [3])
        self.assertEqual(report["outside_scope"], [2, 3])
        self.assertTrue(report["review"])

    def test_iterative_walk(self):
        rows = [event(str(n), str(n + 1)) for n in range(3000)]
        report = trace(bundle(*rows, event("3000", "2999")), 1)
        self.assertEqual(report["cycle"], [3000, 3001, 3000])
        self.assertEqual(len(report["path"]), 3002)

    def test_private_fields_are_not_reported_on_success_or_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "private-file"
            source.write_text(json.dumps(bundle(event("private-id"))), encoding="utf-8")
            for row, code in ((1, 0), (0, 2), (2, 2), (-1, 2)):
                reply = cli(source, row)
                self.assertEqual(reply.returncode, code)
                self.assertNotIn("private", reply.stdout + reply.stderr)
            source.write_text('{"private-key":1,"private-key":2}', encoding="utf-8")
            reply = cli(source, 1)
            self.assertEqual(reply.returncode, 2)
            self.assertNotIn("private", reply.stdout + reply.stderr)


if __name__ == "__main__":
    unittest.main()
