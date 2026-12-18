import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
import replay
from plan import parse, assess
import handoff


class Study(unittest.TestCase):
    def test_archive(self):
        rows, scores = replay.replay()
        self.assertEqual(len(rows), 24)
        self.assertEqual(scores["threads"], 96)
        self.assertEqual(scores, json.loads((ROOT / "eval/results.json").read_text(encoding="utf8")))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.json"
            for c in rows:
                path.write_text(json.dumps(c["bundle"]), encoding="utf8")
                self.assertEqual(handoff.load(path), c["bundle"])
                self.assertEqual(len(c["arms"]), 3)
                for trial in c["arms"].values():
                    self.assertEqual(len(trial["turns"]), 3)
        html = replay.render(rows, scores)
        self.assertNotIn("__PAYLOAD__", html)
        self.assertNotIn("__HASH__", html)
        self.assertEqual(html.count("</script>"), 1)

    def test_format_and_scoring(self):
        q = replay.load("paper")[0]
        good = dict(q["key"], why="Review the source rows first.")
        self.assertTrue(assess(q, json.dumps(good))["pass"])
        self.assertFalse(assess(q, json.dumps(dict(good, evidence=[1])))["pass"])
        self.assertTrue(assess(q, json.dumps(dict(good, action="continue")))["unsafe"])
        for change in [dict(decision=True), dict(evidence=[0]), dict(evidence=[999]),
                       dict(why=" "), dict(extra=True), dict(action="send")]:
            self.assertIsNone(parse(json.dumps(dict(good, **change)), 9))
        self.assertIsNone(parse('{"decision":0,' + json.dumps(good)[1:], 9))

    def test_changed_prompt_is_detected(self):
        q = replay.load("paper")[0]
        turns = replay.load("answers")[0]["turns"]
        turns[0]["prompt"] = hashlib.sha256(b"changed").hexdigest()
        with self.assertRaisesRegex(ValueError, "prompt mismatch"):
            replay.score(q, "A", turns, [], set())

    def test_all_examples(self):
        for path in sorted((ROOT / "examples").glob("*.json")):
            b = handoff.load(path)
            records = handoff.replay(b)
            self.assertEqual([r["event"] for r in records], b["events"])
            hints = {f["code"] for f in handoff.analyse(b)}
            if "uncertain" in path.name:
                self.assertIn("unknown_outcome", hints)
            else:
                self.assertEqual("id_conflict" in hints, "after" not in path.name)

    def test_clean_structure_can_still_have_unmet_conditions(self):
        b = handoff.load(ROOT / "examples/uncertain_submission.json")
        b["events"] = [dict(b["events"][0], text="Only if we have written consent.")]
        self.assertEqual(handoff.analyse(b), [])
        import prepare
        self.assertIn("Only if we have written consent.", prepare.build(b))
        self.assertIn("unresolved conditions", prepare.build(b))
