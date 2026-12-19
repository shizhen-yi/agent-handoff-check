import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import handoff
import try_case


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "try_case.py"), *args],
                          capture_output=True, encoding="utf-8", cwd=cwd, timeout=10)


class ReaderTest(unittest.TestCase):
    def test_export_carries_only_original_bundle(self):
        rows = json.loads((ROOT / "eval/data/paper.json").read_bytes())
        self.assertEqual(len(rows), 24)
        for row in rows:
            with self.subTest(case=row["id"]):
                result = run(row["id"], "--json")
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(json.loads(result.stdout), row["bundle"])
                self.assertEqual(set(row["bundle"]), handoff.TOP)
                for item in handoff.analyse(row["bundle"]):
                    self.assertIn(item["code"], try_case.NOTES)

    def test_evidence_has_original_positions_and_no_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            output = run("T02", cwd=d)
            self.assertEqual((output.returncode, output.stderr), (0, ""))
            self.assertIn("Findings to review · 3", output.stdout)
            self.assertIn("exact_duplicate (#3, #6)", output.stdout)
            self.assertIn("unknown_outcome (#3)", output.stdout)
            self.assertIn("performer_changed (#2, #3)", output.stdout)
            self.assertIn("executed_by=Ada", output.stdout)
            self.assertNotIn('"action"', output.stdout)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_chinese_notes_preserve_the_source_text(self):
        output = run("T02", "--lang", "zh")
        self.assertIn("待核实项 · 3", output.stdout)
        self.assertIn("Local copy opens normally.", output.stdout)
        self.assertIn("回执", output.stdout)
        self.assertEqual(run("T02", "--lang", "zh", "--json").stdout, run("T02", "--json").stdout)

    def test_zero_findings_are_not_permission(self):
        output = run("T13")
        self.assertIn("Findings to review · 0", output.stdout)
        self.assertIn("cannot authorize", output.stdout)

    def test_case_ids_never_resolve_as_paths(self):
        for key in ("T00", "T25", "t02", "T2", "T02.json", "../README.md", "README.md"):
            with self.subTest(case=key):
                result = run(key)
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_changed_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            (dest / "manifest.json").write_bytes((ROOT / "eval/data/manifest.json").read_bytes())
            (dest / "paper.json").write_bytes((ROOT / "eval/data/paper.json").read_bytes() + b" ")
            with self.assertRaises(ValueError):
                try_case.sample("T02", dest)


if __name__ == "__main__":
    unittest.main()
