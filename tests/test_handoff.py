import json
import subprocess
import sys
import unittest
from pathlib import Path

APP = Path(__file__).parents[1] / "handoff.py"

def run(tmp_path, command, bundle):
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle), encoding="utf-8")
    return subprocess.run([sys.executable, str(APP), command, str(path), "--json"], text=True, capture_output=True)

def base(events):
    return {"project":"Tide", "target":"poster", "revision":"v2", "goal":"Release the new poster", "files":["poster.svg"], "events":events}

def ev(i, typ="proposal", **kw):
    x = {"id":i, "task":"poster", "rev":"v2", "type":typ, "by":"Dara", "text":"record"}
    x.update(kw)
    return x

class HandoffTests(unittest.TestCase):
  def test_replay_lossless_and_exact_repeat(self):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
      r = run(Path(d), "replay", base([ev("m1"), ev("m1")]))
    assert r.returncode == 0
    got = json.loads(r.stdout)["events"]
    assert got[0]["event"] == got[1]["event"]
    assert got[1]["exact_duplicate"] is True and got[1]["duplicate_of"] == 1

  def test_check_flags_id_conflict_and_missing_approval(self):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
      r = run(Path(d), "check", base([ev("m1", text="a"), ev("m1", text="b")]))
    assert r.returncode == 1
    codes = {x["code"] for x in json.loads(r.stdout)["findings"]}
    assert {"id_conflict", "missing_approval"} <= codes

  def test_invalid_input_exit_two(self):
    import tempfile
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    path = Path(tmp.name) / "bad.json"
    path.write_text("[]", encoding="utf-8")
    r = subprocess.run([sys.executable, str(APP), "check", str(path), "--json"], text=True, capture_output=True)
    assert r.returncode == 2

  def test_duplicate_ref_and_work_are_not_false_positive(self):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
      e = ev("m1", "approve")
      r = run(Path(d), "check", base([e, dict(e), ev("w", "work", ref="m1")]))
      codes = {x["code"] for x in json.loads(r.stdout)["findings"]}
      self.assertNotIn("ambiguous_ref", codes)
      self.assertNotIn("repeated_execution", codes)

  def test_done_without_approval_and_stale_approval(self):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
      r = run(Path(d), "check", base([ev("old", "approve", rev="v1"), ev("done", "done")]))
      codes = {x["code"] for x in json.loads(r.stdout)["findings"]}
      self.assertIn("stale_approval", codes)
      self.assertIn("execution_without_approval", codes)

if __name__ == "__main__":
  unittest.main()
