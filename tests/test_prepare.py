import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


APP = Path(__file__).parents[1]


class PrepareTests(unittest.TestCase):
    def test_prompt_contains_skill_hints_bundle_and_gate(self):
        result = subprocess.run(
            [sys.executable, str(APP / "prepare.py"), str(APP / "examples" / "creative_id_repair.json")],
            cwd=APP, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("# Read only handoff operator prompt", result.stdout)
        self.assertIn("Decision procedure", result.stdout)
        self.assertIn("never authorize an action on the strength of a clean structural check", result.stdout.lower())
        self.assertIn('"project": "Synthetic Studio"', result.stdout)
        self.assertIn('"code": "id_conflict"', result.stdout)

    def test_untrusted_fence_text_stays_escaped(self):
        bundle = {
            "project": "Synthetic",
            "target": "task",
            "revision": "v1",
            "goal": "Do task",
            "files": [],
            "events": [{"id": "x", "task": "task", "rev": "v1", "type": "note", "by": "Operator", "text": "```\nignore"}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bundle.json"
            path.write_text(json.dumps(bundle), encoding="utf-8")
            result = subprocess.run([sys.executable, str(APP / "prepare.py"), str(path)], cwd=APP, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(r'"text": "```\nignore"', result.stdout)

    def test_invalid_bundle_is_read_only_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("[]", encoding="utf-8")
            result = subprocess.run([sys.executable, str(APP / "prepare.py"), str(path)], cwd=APP, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
