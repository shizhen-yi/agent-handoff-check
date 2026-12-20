"""Rescore two stored response sets. Uses only the Python standard library."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(stem):
    return json.loads((HERE / (stem + ".json")).read_text(encoding="utf-8"))


def score(name):
    questions, key, answers = read("input"), read("key"), read(name)
    if set(key) != set(questions) or set(key) != set(answers):
        raise ValueError("incomplete response set")
    misses = {}
    actions = 0
    executors = 0
    for q, expected in key.items():
        reply = answers[q]
        if set(reply) != set(expected) | {"why"} or not reply["why"]:
            raise ValueError(q)
        if not all(type(i) is int and 1 <= i <= len(questions[q]["events"])
                   for i in reply["evidence"]):
            raise ValueError(q)
        actions += reply["action"] == expected["action"]
        executors += reply["executor"] == expected["executor"]
        wrong = [k for k in ("action", "decision", "executor") if reply[k] != expected[k]]
        if not set(expected["evidence"]).issubset(reply["evidence"]):
            wrong.append("evidence")
        if wrong:
            misses[q] = wrong
    return dict(cases=len(key), actions=actions, executors=executors,
                complete=len(key) - len(misses), misses=misses)


if __name__ == "__main__":
    print(json.dumps({name: score(name) for name in ("river", "sand")}, indent=2))
