"""Repeated filenames and the boundary between copy identity and delivery."""
import hashlib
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
import trace_refs
import verify_copy

HERE = ROOT / "examples" / "copies"


class CopyChecks(unittest.TestCase):
    def setUp(self):
        self.bundle = handoff.load(HERE / "handoff.json")
        self.events = self.bundle["events"]
        self.receipt = verify_copy.load_receipt(HERE / "B/receipt.json")

    def verify(self, receipt=None, copy="B"):
        return verify_copy.verify(self.bundle, 1, receipt or self.receipt, HERE / copy / "proof.txt")

    def test_same_name_and_size_still_different(self):
        self.assertEqual((HERE / "A/proof.txt").stat().st_size, (HERE / "B/proof.txt").stat().st_size)
        self.assertFalse(handoff.analyse(self.bundle))
        scan = trace_refs.scan(self.bundle)
        self.assertEqual(scan["reused_files"], [[4, 5]])
        self.assertEqual(scan["review_rows"], [1, 2, 3, 4, 5])
        self.assertEqual(self.verify(copy="A")["flags"], ["different_bytes"])
        self.assertEqual(self.verify(copy="absent")["flags"], ["copy_unavailable"])
        self.assertTrue(self.verify()["matched"])
        self.assertFalse(self.verify(dict(self.receipt, event="export-A"))["matched"])

    def test_digest_does_not_replace_the_receipt_context(self):
        for key in ["project", "task", "rev", "event", "file"]:
            changed = dict(self.receipt)
            changed[key] += "-other"
            with patch("verify_copy.digest", side_effect=AssertionError("must stop before reading any bytes")):
                self.assertFalse(self.verify(changed)["matched"], key)
        self.assertTrue(self.verify(dict(self.receipt, sha256=self.receipt["sha256"].upper()))["matched"])

    def test_old_matching_pair_cannot_replace_the_named_export(self):
        old = verify_copy.load_receipt(HERE / "A/receipt.json")
        self.assertEqual(self.verify(old, "A")["flags"], ["different_export"])
        self.events[-1]["rev"] = "v1"
        self.assertEqual(self.verify()["flags"], ["outside_scope"])
        self.assertEqual(trace_refs.trace(self.bundle, 1)["outside_scope"], [5])

    def test_a_renamed_copy_is_valid_and_a_path_in_a_record_is_inert(self):
        with tempfile.TemporaryDirectory() as temp:
            f = Path(temp, "local.txt")
            f.write_bytes((HERE / "B/proof.txt").read_bytes())
            untrusted = "../../missing.txt"
            self.events[-1]["file"] = untrusted
            self.bundle["files"].append(untrusted)
            receipt = dict(self.receipt, file=untrusted)
            self.assertTrue(verify_copy.verify(self.bundle, 1, receipt, f)["matched"])
            self.assertEqual(verify_copy.verify(self.bundle, 1, receipt, temp)["flags"], ["copy_unavailable"])

    def test_parent_does_not_taint_a_clean_sibling(self):
        self.events.append(dict(self.events[1], id="unrelated", file="ok.txt"))
        self.events[-1].pop("ref")
        self.bundle["files"].append("ok.txt")
        self.assertNotIn(6, trace_refs.scan(self.bundle)["review_rows"])
        self.assertFalse(trace_refs.trace(self.bundle, 6)["review"])
        self.events[3]["task"] = "unrelated"
        self.assertEqual(trace_refs.trace(self.bundle, 1)["reused_files"], [[4, 5]])
        self.assertEqual(trace_refs.scan(self.bundle)["review_rows"], [1, 2, 3, 5])

    def test_exact_replay_and_notes_do_not_invent_attempts(self):
        self.events[3] = dict(self.events[4])
        self.events[1]["file"] = "proof.txt"
        self.assertNotIn("reused_files", trace_refs.scan(self.bundle))
        self.assertEqual(self.verify()["path"], [1, 2, 3, 4])
        self.assertTrue(self.verify()["matched"])
        self.events[4]["text"] = "Incompatible report"
        self.assertEqual(self.verify()["flags"], ["ambiguous_ref"])

    def test_broken_chain_and_hearsay(self):
        self.events[-1]["type"] = "note"
        self.assertIn("no_export", self.verify()["flags"])
        self.events[-1]["type"] = "unknown"
        self.assertIn("unknown_outcome", self.verify()["flags"])
        self.events[-1]["type"] = "work"
        self.events[2]["file"] = "different.txt"
        self.assertIn("missing_manifest_entry", self.verify()["flags"])
        self.bundle["files"].append("different.txt")
        self.assertIn("file_changed_on_path", self.verify()["flags"])
        self.events[2]["ref"] = "board"
        self.assertEqual(self.verify()["flags"], ["cycle"])
        self.events[2]["ref"] = "gone"
        self.assertEqual(self.verify()["flags"], ["missing_ref"])

    def test_prompt_and_cli_expose_the_right_amount(self):
        hints = prepare.build(self.bundle).rsplit("```json\n", 1)[1].split("\n```")[0]
        self.assertEqual(json.loads(hints)["evidence_paths"]["reused_files"], [[4, 5]])
        for name, rc in [("A", 1), ("B", 0), ("missing", 1)]:
            proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "verify_copy.py"),
                str(HERE / "handoff.json"), "--row", "1", "--receipt", str(HERE / "B/receipt.json"),
                "--copy", str(HERE / name / "proof.txt"), "--json"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, rc)
            self.assertEqual(json.loads(proc.stdout)["matched"], rc == 0)
            for secret in ["SOUTH", "NORTH", "proof.txt", "Ari", "export-B", self.receipt["sha256"]]:
                self.assertNotIn(secret, proc.stdout + proc.stderr)

    def test_invalid_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "receipt.json")
            for data in ["[]", '{"event":"a","event":"b"}', json.dumps(dict(self.receipt, extra="x")),
                         json.dumps(dict(self.receipt, sha256="x"*64)), json.dumps(dict(self.receipt, event=" x"))]:
                path.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify_copy.load_receipt(path)

    def test_digest_streams_multiple_chunks(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = bytes(range(256)) * 8193
            path = Path(temp, "large.bin")
            path.write_bytes(raw)
            self.assertEqual(verify_copy.digest(path), hashlib.sha256(raw).hexdigest())

    def test_many_attempts_keep_scan_output_linear(self):
        self.events.extend(dict(self.events[-1], id="again-%d" % k) for k in range(4000))
        result = trace_refs.scan(self.bundle)
        self.assertEqual(len(result["reused_files"]), 1)
        self.assertEqual(len(result["reused_files"][0]), 4002)
        self.assertEqual(len(result["review_rows"]), 4005)
        self.assertNotIn("proof.txt", json.dumps(result))
