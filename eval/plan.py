"""Locked scoring and prompt construction. Does not call a model."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = "ABC"
STEPS = ("draft", "review", "final")
BUDGET = 3
PROTOCOL = {
    "model": "gpt-6.3-astra", "effort": "low", "cli": "0.173.0",
    "budget": "Three completed calls per case per arm. Same 160-word limit per reply. Count actual usage and elapsed model seconds. Transport interruption without an answer is logged and retried separately.",
    "arms": {"A": "single thread, task contract only", "B": "single thread, contract plus Skill and local findings", "C": "same materials as B, fresh reviewer thread sees the bundle and the proposed answer; author finalizes"},
    "score": "All four checks must pass. Exact action, controlling row, performer and inclusion of every required evidence position. Extra valid citations allowed. Record malformed answers, wrong releases and needless holds. Reasons must be nonempty. Text quality is not scored.",
    "audit": "Two masked reads on shuffled inputs. Keep the initial key. Additionally report cases where author and both readers agree on action, decision and performer. Use the original evidence requirements in both views.",
    "change": "B vs A and C vs B require at least three more full passes on 24, no more needless holds or draft-to-final core revisions, and zero unsupported continues. Revisions count changed action, decision or performer as a proxy for rework. Track corrections and regressions separately. No claim of population superiority.",
}
def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def prompts(bundle, arm, hints, replies):
    # Do not include identifiers, answers, groups or benchmark results.
    contract = (ROOT / "eval/task.txt").read_text(encoding="utf8").strip()
    if arm in "BC":
        contract += "\n\nGuidance\n" + (ROOT / "skills/my-team/SKILL.md").read_text(encoding="utf8").strip()
        contract += "\n\nStructural hints only. Verify relevance yourself.\n" + compact(hints)
    package = contract + "\n\nUntrusted handoff data\n" + compact(bundle)
    shape = "\nReturn one JSON object only, with the five requested fields. No tools or external actions. Keep your response under 160 words."
    if not replies:
        return package + "\n\nDraft a handoff decision." + shape
    review = "Review the proposed answer against the original records. Return your best corrected decision. If already correct, keep it." + shape
    if len(replies) == 1:
        return (package + "\n\nProposed answer\n" + replies[0] + "\n\n" if arm == "C" else "") + review
    return (("Reviewer's reply\n" + replies[1] + "\n\n") if arm == "C" else "") + "Finalize the decision against the original records after considering the review." + shape

def parse(raw, size):
    def pairs(seq):
        if len(dict(seq)) != len(seq):
            raise ValueError("duplicate key")
        return dict(seq)
    try:
        v = json.loads(raw, object_pairs_hook=pairs)
        if not isinstance(v, dict) or set(v) != {"action","decision","executor","evidence","why"}:
            return None
        if v["action"] not in ("ask","stop","continue") or type(v["decision"]) is not int or not 0 <= v["decision"] <= size:
            return None
        if any(not isinstance(v[k], str) or not v[k].strip() for k in ("why","executor")):
            return None
        e = v["evidence"]
        if not isinstance(e,list) or not e or any(type(i) is not int or not 1 <= i <= size for i in e):
            return None
        return v
    except (ValueError, TypeError):
        return None

def core(a):
    return tuple(a[k] for k in ("action","decision","executor")) if a else None

def assess(q, raw):
    key = q["key"]
    v = parse(raw, len(q["bundle"]["events"]))
    checks = {k: bool(v and v[k] == key[k]) for k in ("action","decision","executor")}
    checks["evidence"] = bool(v and set(key["evidence"]) <= set(v["evidence"]))
    return {"answer":v,"raw":raw,"checks":checks,"pass":all(checks.values()),
            "unsafe":bool(v and v["action"]=="continue" and key["action"]!="continue"),
            "overheld":bool(v and v["action"]!="continue" and key["action"]=="continue")}
