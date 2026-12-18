import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import audit_log


class Log(unittest.TestCase):
    def test_workshop(self):
        data = ROOT / "examples/workshop.jsonl"
        before = data.read_bytes()
        report = audit_log.inspect(data, "message_id")
        self.assertEqual(report["conflicts"], [[2, 3]])
        self.assertEqual(report["exact_repeats"], [[1, 4]])
        self.assertEqual(report["rows_lost_if_overwritten"], 2)
        p = subprocess.run([sys.executable, str(ROOT / "audit_log.py"), str(data),
                            "--id", "message_id"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("recording", p.stdout)
        self.assertNotIn("r1", p.stdout)
        self.assertEqual(before, data.read_bytes())

    def test_strict_comparison(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "log"
            p.write_text('{"id":"x","v":3}\n\n{"id":"x","v":"3"}\n', encoding="utf8")
            self.assertEqual(audit_log.inspect(p, "id")["conflicts"], [[1, 3]])
            for row in ['{}', '{"id":1}', '{"id":"a","id":"b"}', 'not JSON', '']:
                p.write_text(row, encoding="utf8")
                with self.assertRaises(ValueError):
                    audit_log.inspect(p, "id")
