"""Verify the study, score archived replies, or render a standalone reader."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from plan import ARMS, ROOT, STEPS, PROTOCOL, compact, digest, prompts, parse, core, assess

sys.path.insert(0, str(ROOT))
import handoff

DATA = ROOT / "eval/data"
READERS = ("one", "two")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"),
                      object_pairs_hook=handoff.reject_duplicates)


def verify():
    manifest = load("manifest")
    expected = {"handoff.py", "skills/my-team/SKILL.md", "eval/task.txt", "eval/plan.py"}
    expected.update("eval/data/" + n + ".json" for n in (
        "paper", "keys", "policy", "answers", "one", "two", "packet-one", "packet-two", "review"))
    require(set(manifest["files"]) == expected, "manifest incomplete")
    for name, sha in manifest["files"].items():
        # These three study inputs keep their original relative layout. Updating
        # the live Skill must never silently change the archived benchmark.
        base = ROOT / "eval/locked" if name in {"eval/plan.py", "skills/my-team/SKILL.md", "eval/task.txt"} else ROOT
        require(hashlib.sha256((base / name).read_bytes()).hexdigest() == sha, name)
    require((ROOT / "eval/task.txt").read_bytes() == (ROOT / "eval/locked/eval/task.txt").read_bytes(),
            "published task differs from archive")
    require(load("policy") == PROTOCOL, "study plan differs")
    return manifest


def score(q, arm, turns, hints, threads):
    label = q["id"] + arm
    require(len(turns) == len(STEPS), label)
    ids = [r["thread"] for r in turns]
    require(ids[0] == ids[2] and (ids[1] != ids[0]) == (arm == "C"), label)
    require(threads.isdisjoint(ids), "shared thread across trials")
    threads.update(ids)
    replies = []
    for t in turns:
        prompt = prompts(q["bundle"], arm, hints, replies)
        require(digest(prompt) == t["prompt"], "prompt mismatch " + label)
        u = t["usage"]
        require(u["totalTokens"] == u["inputTokens"] + u["outputTokens"] and
                0 <= u["cachedInputTokens"] <= u["inputTokens"] and
                t["seconds"] > 0 and t["raw"], "metadata " + label)
        replies.append(t["raw"])
    draft, review, final = (assess(q, r) for r in replies)
    return dict(final, turns=turns,
                edited=core(draft["answer"]) != core(final["answer"]),
                fixed=not draft["pass"] and final["pass"],
                regressed=draft["pass"] and not final["pass"],
                draftPass=draft["pass"], reviewPass=review["pass"])


def summarize(cases, arm):
    rows = [c["arms"][arm] for c in cases]
    turns = [t for r in rows for t in r["turns"]]
    return dict(n=len(rows), passed=sum(r["pass"] for r in rows),
                missed=[c["id"] for c in cases if not c["arms"][arm]["pass"]],
                checks={k: sum(r["checks"][k] for r in rows) for k in rows[0]["checks"]},
                core=sum(all(r["checks"][k] for k in ("action", "decision", "executor")) for r in rows),
                malformed=sum(r["answer"] is None for r in rows),
                unsafe=sum(r["unsafe"] for r in rows), overheld=sum(r["overheld"] for r in rows),
                edits=sum(r["edited"] for r in rows), fixed=sum(r["fixed"] for r in rows),
                regressed=sum(r["regressed"] for r in rows), drafts=sum(r["draftPass"] for r in rows),
                reviews=sum(r["reviewPass"] for r in rows),
                tokens=sum(t["usage"]["totalTokens"] for t in turns),
                cached=sum(t["usage"]["cachedInputTokens"] for t in turns),
                output=sum(t["usage"]["outputTokens"] for t in turns),
                seconds=sum(round(t["seconds"] * 1000) for t in turns) / 1000)


def compare(cases, totals, new, base):
    def won(a, b):
        return [c["id"] for c in cases if c["arms"][a]["pass"] and not c["arms"][b]["pass"]]
    x, y = totals[new], totals[base]
    delta = x["passed"] - y["passed"]
    result = dict(delta=delta, gained=won(new, base), lost=won(base, new))
    if len(cases) == 24 and (new, base) in [("C", "B"), ("B", "A")]:
        result["gate"] = (delta >= 3 and x["unsafe"] == 0 and
                          x["overheld"] <= y["overheld"] and x["edits"] <= y["edits"])
    return result


def metrics(cases):
    totals = {arm: summarize(cases, arm) for arm in ARMS}
    return dict(summary=totals, comparisons={
        a + "-" + b: compare(cases, totals, a, b) for a, b in ["BA", "CB", "CA"]})


def replay():
    manifest = verify()
    paper, keys, answers = (load(n) for n in ("paper", "keys", "answers"))
    require([q["id"] for q in paper] == ["T%02d" % i for i in range(1, 25)], "case IDs")
    require(len(keys) == 24 and len(answers) == 72, "incomplete study")
    trials = {r["id"] + r["arm"]: r["turns"] for r in answers}
    masks = {k["id"]: k for k in keys}
    readers = {k: (load("packet-" + k), load(k)) for k in READERS}
    for k, (inputs, votes) in readers.items():
        require(len(votes) == 24 and set(inputs) == set(votes) == {m[k] for m in keys}, k)
    review = load("review")
    require(set(review) == set(trials), "masked final review")
    for reader in ("red", "blue"):
        require(len({v[reader]["mask"] for v in review.values()}) == 72, "duplicate mask")
    cases, jobs, threads = [], [], set()
    for i, q in enumerate(paper):
        code, b = q["id"], q["bundle"]
        audit = []
        for k, (inputs, votes) in readers.items():
            token = masks[code][k]
            require(inputs[token] == b, "masked packet " + code)
            v = parse(compact(votes[token]), len(b["events"]))
            require(v is not None, "reader " + code)
            audit.append(v)
        hints = json.loads(compact(handoff.analyse(b)))  # CLI check emits sorted JSON keys
        arms = {}
        for j in range(3):
            arm = ARMS[(i + j) % 3]
            material = hints if arm != "A" else []
            jobs.append(dict(id=code, arm=arm, bundle=b, hints=material))
            turns = trials[code + arm]
            arms[arm] = score(q, arm, turns, material, threads)
            arms[arm]["reviewers"] = review[code + arm]
        cases.append(dict(q, arms=arms, readers=audit,
                          disputed=any(core(v) != core(q["key"]) for v in audit)))
    require(len(threads) == 96, "thread count")
    require(digest(json.dumps(jobs, ensure_ascii=False, indent=2) + "\n") == manifest["jobs"],
            "original work queue differs")
    clean = [c for c in cases if not c["disputed"]]
    groups = sorted(set(c["group"] for c in cases))
    report = dict(metrics(cases), agreed=metrics(clean), threads=len(threads),
                  actions=dict(Counter(c["key"]["action"] for c in cases)),
                  disputed=[c["id"] for c in cases if c["disputed"]],
                  byGroup={g: {a: sum(c["arms"][a]["pass"] for c in cases if c["group"] == g)
                               for a in ARMS} for g in groups})
    return cases, report


def render(cases, report):
    template = (ROOT / "web/index.in.html").read_text(encoding="utf8")
    translations = json.loads((ROOT / "web/reasons.json").read_text(encoding="utf8"))
    require(set(translations) == {q["id"] for q in cases}, "missing explanation")
    payload = compact(dict(cases=cases, translations=translations, **report)).replace("<", "\\u003c")
    page = template.replace("__PAYLOAD__", payload)
    script = page.split("<script>")[1].split("</script>")[0]
    pin = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return page.replace("__HASH__", pin)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, help="write an offline interactive reader")
    parser.add_argument("--prompt", metavar="T01C", help="print supplied prompts for one trial")
    args = parser.parse_args()
    cases, report = replay()
    reference = json.loads((ROOT / "eval/results.json").read_text(encoding="utf8"))
    require(report == reference, "score drift")
    if args.prompt:
        label = args.prompt
        if len(label) != 4 or label[-1] not in ARMS or label[:3] not in [c["id"] for c in cases]:
            parser.error("use T01A through T24C")
        c = next(c for c in cases if c["id"] == label[:3])
        arm, previous = label[-1], []
        for step, t in zip(STEPS, c["arms"][arm]["turns"]):
            print(step, t["thread"], prompts(c["bundle"], arm, handoff.analyse(c["bundle"]), previous), sep="\n")
            previous.append(t["raw"])
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.html:
        args.html.write_bytes(render(cases, report).encode())


if __name__ == "__main__":
    main()
