# Agent Handoff Check

[中文说明](README.zh-CN.md)

**The connection dropped after the last byte. Send the file again?**

Another agent tried to send a proof to the binder. The local PDF opens. Can you tell from six log entries whether the binder got it?

**[Make the call, then check the evidence →](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02)**

[![Three entries from case T02. Jan asked for the proof to be sent to the binder, Ray reported a lost connection after the last byte with no receipt, and Noor could open the local copy.](docs/handoff-en.png)](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02)

The Skill guides the review. The Python tools flag gaps and repeated events locally. You decide whether to act. The example is fictional and the tools never send the file.

## Did anyone actually see the receipt?

A release needs confirmation from the binder. The dashboard points to the handoff note. The note points back to the dashboard. Every ID exists. [Read the three rows](examples/refs/receipt_loop.json).

From the repository root, run this optional check with Python 3.9 or later.

```sh
python3 trace_refs.py examples/refs/receipt_loop.json --row 1
```

The path is `1 -> 2 -> 3 -> 2`. Exit code **1** asks for review. Check the binder’s own receipt for this revision before releasing anything. The loop alone says nothing about delivery.

Use `--row` for the one-based event position in your bundle. Add `--json` for positions and flags without names, IDs or text. The trace follows only explicit `ref` links. Exact replays point to the first occurrence. A missing or ambiguous reference stops the walk. A loop, another task or revision, or a file absent from the manifest also triggers review. Exit **0** means this path ended without those flags. Check conditions and authority separately. Exit **2** means invalid input.

This is a separate diagnostic. The original checker, Skill and 24-case comparison remain unchanged.

## Try any of the 24 cases locally

From the repository root, run one command with Python 3.9 or later. The sample data is already here.

```sh
python3 try_case.py T02
```

Read the six rows. Is opening a local PDF enough evidence to retry the transfer? The reader marks repeated entries, missing confirmation and changes in who did the work. It leaves the decision to you. [Compare your call with three reviews](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02).

Swap `T02` for any ID from `T01` to `T24`. Try `T13` next. A log can pass every structural check without proving the next step is authorized. Use `--lang zh` for Chinese notes. The original events stay in English.

<details>
<summary>Export the original JSON and check it separately</summary>

Choose a fresh filename so the shell won't overwrite an existing file. The JSON contains only the handoff, with the same fields as the browser download.

```sh
python3 try_case.py T02 --json > handoff-T02.json
python3 handoff.py check handoff-T02.json
```

The reader exits 0 after displaying a case. The separate checker exits 1 for T02 because it found three items to review. Row 6 repeats row 3, the receipt is missing and the recorded performers differ. [Study method and results](eval/README.md).

</details>

## Start a fresh handoff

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
