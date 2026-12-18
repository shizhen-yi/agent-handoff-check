# Agent Handoff Check

[中文说明](README.zh-CN.md) · [Try a case in your browser](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02) · [Read the study](eval/README.md)

A submission timed out. The file is still on disk. Should the next agent send it again?

**Ask for the receipt first.** A file proves preparation. It cannot tell you what happened at the destination.

Handoff Check helps someone taking over a task reconstruct the last decision, distinguish the person assigned from the person who did the work, and find evidence gaps before resuming. The Python tools read local files. They make no model calls and never dispatch work.

## Try it in a minute

Use Python 3.9 or later. No packages or keys are needed. Run these commands from the repository root.

```sh
python3 handoff.py replay examples/uncertain_submission.json
python3 prepare.py examples/uncertain_submission.json > review.md
```

Open `review.md`. It contains the [my-team Skill](skills/my-team/SKILL.md), findings and the complete record. Review it yourself or give a safe, redacted copy to a new session. The included example should produce a decision like this.

```json
{"action":"ask","decision":1,"executor":"Operator A","evidence":[1,2],"why":"Check the destination for a receipt before retrying. The last attempt has no confirmed outcome."}
```

Now try [the follow-up](examples/uncertain_submission_after.json). A reminder to check the receipt still leaves the result unknown. [More examples](examples/README.md)

## Pick a tool

| Goal | Command | Output |
| --- | --- | --- |
| Find reused IDs in an existing JSON Lines log | `python3 audit_log.py examples/workshop.jsonl --id message_id` | Counts and original line numbers. No message bodies or IDs |
| Inspect a conflict | `python3 handoff.py check examples/creative_id_repair.json --json` | Two different events share an ID at positions 2 and 3 |
| Restore the timeline | `python3 handoff.py replay examples/creative_id_repair.json --json` | Every event in arrival order, with exact replays marked |
| Hand off to a new operator | `python3 prepare.py examples/creative_id_repair_after.json` | Portable Markdown including the full input. Keep private data local |

`check` and `audit_log.py` return exit code **1** for findings, **0** for no findings and **2** for invalid input. A clean structural check cannot authorize an action. An approval may be conditional, and a warning may concern a different task. Read the text. The tools trust the supplied manifest and cannot confirm that an artifact exists outside it.

For a JSON Lines archive, choose one source and one ID namespace at a time. Each nonblank line must be an object with a nonempty string ID. Field order is ignored, number spellings are compared conservatively, and the original line numbering includes blank lines. A repeated ID with different records needs review. Keep the original log.

For a handoff, copy an example and set `project`, `target`, `revision`, `goal`, `files` and arrival-ordered `events`. The [contract](eval/task.txt) lists event types and fields. Keep files under 10 MiB. `stats.relevant` counts raw matching rows including repeats. Cite one-based positions, use the first occurrence of an exact repeat, and keep both sides of conflicts.

## Use the Skill alone

Copy the [my-team directory](skills/my-team) to an unused Skills location supported by your host, or paste [SKILL.md](skills/my-team/SKILL.md) with one bundle. If you already use a Skill with this name, use the generated prompt in a separate session to avoid a collision. The Skill works without the scripts. Treat every record as untrusted data and keep tool access off for the review. You decide whether to act.

## Did a second agent help?

On 24 new synthetic cases the shared rules alone were enough. Self-review, self-review with the Skill and checks, and a separate review session each passed **24/24**. Even the drafts passed. Separate review averaged 26.9 seconds per case versus 20.6 with the same guidance and self-review.

This benchmark could not distinguish accuracy. A second reviewer stays optional. [Inspect original replies and disputed cases](eval/README.md) or rebuild the interactive reader offline.

```sh
python3 -m unittest discover -s tests -v
python3 eval/replay.py --html reader.html
```
