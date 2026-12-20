"""Combined handoff review, with the single-row command as a reference."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import handoff
import prepare
import build_receipt
import trace_refs
from test_trace_refs import bundle, event


def run(path, *args):
    return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "trace_refs.py"),
                           str(path), "--all", *args], capture_output=True, text=True, timeout=10)


class CombinedTests(unittest.TestCase):
    def test_loop_hidden_from_structural_check(self):
        source = ROOT / "examples/refs/receipt_loop.json"
        result = run(source, "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {
            "checked": 3, "review_rows": [1, 2, 3], "cycles": [[2, 3, 2]],
            "outside_scope": [], "missing_files": [], "missing_refs": [],
            "ambiguous_refs": [], "structural": [], "review": True})
        self.assertIn("--row 1", run(source).stdout)
        result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "prepare.py"), str(source)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, prepare.build(handoff.load(source)))
        self.assertIn('"evidence_paths"', result.stdout)

    def test_nonmatching_revision_never_supplies_unflagged_evidence(self):
        b = bundle(event("a", "b", type="approve"), event("b", "c"),
                   event("c", rev="v1"), event("x", task="another"))
        self.assertEqual(handoff.analyse(b), [])
        r = trace_refs.scan(b)
        self.assertEqual(r["outside_scope"], [3])
        self.assertEqual(r["review_rows"], [1, 2])
        self.assertEqual(r["checked"], 2)
        self.assertTrue(r["review"])

    def test_empty_target_preserves_structural_signal(self):
        r = trace_refs.scan(bundle(event("a", task="other")))
        self.assertTrue(r["review"])
        self.assertEqual(r["checked"], 0)
        self.assertEqual(r["review_rows"], [])
        self.assertIn({"code": "no_relevant_events", "rows": []}, r["structural"])

    def test_shared_suffix_is_not_flagged_for_parent_file_or_replay(self):
        a = event("a", "b", type="approve", file="missing")
        r = trace_refs.scan(bundle(a, event("b"), event("c", "b"), a))
        self.assertEqual(r["checked"], 3)
        self.assertEqual(r["review_rows"], [1])
        self.assertEqual(r["missing_files"], [1])
        self.assertIn({"code": "exact_duplicate", "rows": [1, 4]}, r["structural"])

    def test_two_loops_and_unresolved_edges(self):
        r = trace_refs.scan(bundle(event("a", "b"), event("b", "a"), event("c", "b"),
                                   event("d", "d"), event("e", "f"), event("f"),
                                   event("f", rev="other"), event("g", "absent")))
        self.assertEqual(r["cycles"], [[1, 2, 1], [4, 4]])
        self.assertEqual(r["ambiguous_refs"], [5])
        self.assertEqual(r["missing_refs"], [8])
        self.assertEqual(r["outside_scope"], [])
        self.assertEqual(r["review_rows"], [1, 2, 3, 4, 5, 8])

    def test_shared_paths_resolved_at_most_once(self):
        n = 4000
        events = [event(str(i), str(i+1)) for i in range(n)]
        events += [event("leaf" + str(i), "0") for i in range(n)]
        visited = []
        resolve = trace_refs._Index.matches

        def counted(index, pos):
            visited.append(pos)
            return resolve(index, pos)

        with patch.object(trace_refs._Index, "matches", counted):
            r = trace_refs.scan(bundle(*events))
        self.assertEqual(len(visited), 2*n)
        self.assertEqual(r["review_rows"], list(range(1, 2*n+1)))
        self.assertEqual(r["missing_refs"], [n])

    def test_matches_every_single_row_in_the_study(self):
        cases = json.loads((ROOT / "eval/data/paper.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 24)
        for case in cases:
            b = case["bundle"]
            starts = [r["position"] for r in handoff.replay(b) if not r["exact_duplicate"]
                      and r["event"]["task"] == b["target"] and r["event"]["rev"] == b["revision"]]
            result = trace_refs.scan(b)
            self.assertEqual(result["checked"], len(starts))
            self.assertEqual(result["review_rows"], [p for p in starts if trace_refs.trace(b, p)["review"]])

    def test_print_desk_changes_only_the_last_record(self):
        page = build_receipt.build()
        samples = json.loads(page.split("const samples=", 1)[1].splitlines()[0].removesuffix(";"))
        self.assertEqual([x["scan"]["review_rows"] for x in samples], [[1, 2, 3], [1, 2], []])
        self.assertEqual([x["trace"]["path"] for x in samples], [[1, 2, 3, 2], [1, 2, 3], [1, 2, 3]])
        self.assertEqual(samples[1]["scan"]["outside_scope"], [3])
        for sample in samples:
            self.assertEqual(sample["bundle"]["events"][:2], samples[0]["bundle"]["events"][:2])
            self.assertEqual(sample["scan"]["structural"], [])
            self.assertEqual(sample["scan"], trace_refs.scan(sample["bundle"]))

    def test_cli_exits_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private-name.json"
            for text, code in [
                (json.dumps(bundle(event("private-key", type="approve"))), 0),
                (json.dumps(bundle(event("private-key", "private-ref"))), 1),
                ('{"private-key":1,"private-key":2}', 2),
            ]:
                path.write_text(text, encoding="utf-8")
                for args in [[], ["--json"]]:
                    result = run(path, *args)
                    self.assertEqual(result.returncode, code)
                    self.assertNotIn("private", result.stdout + result.stderr)
            self.assertEqual(run(path, "--row", "1").returncode, 2)


if __name__ == "__main__":
    unittest.main()
