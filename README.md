# Agent Handoff Check

[中文说明](README.zh-CN.md)

**Two records say the proof arrived. Who actually saw the receipt?**

The print dashboard cites a handoff note. The note cites the dashboard. Every ID resolves. The release still depends on a receipt nobody has produced.

[Swap one row in the live example](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/receipt.html) · [Download the offline kit](https://github.com/shizhen-yi/agent-handoff-check/releases/tag/handoff-review-v2)

## Both files are named proof.txt. Which one goes to print?

[Try the four cases](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/copies.html) · [Inspect the record](examples/copies/B/receipt.json) · [Use your own file](docs/copies.md)

The editor wants B. Both files are 19 bytes. A says NORTH and B says SOUTH. Watch what happens when the file and the receipt agree with each other but belong to the wrong export.

```sh
python3 verify_copy.py examples/copies/handoff.json --row 1 --receipt examples/copies/B/receipt.json --copy examples/copies/A/proof.txt --json
```

Run this in the repository or unpacked kit. Expect `different_bytes` and exit 1. Change only `A/proof.txt` to `B/proof.txt` for exit 0. Save the record independently at export time. A match covers one local file. Check authorization and delivery separately.

The [updated Skill](skills/my-team/SKILL.md) asks for both export rows. In [eight new examples](eval/copies/README.md), both versions got all eight actions right. The earlier answers missed two citations and one decision row. The revised answers included all three in this run.

## Check a whole handoff

From the repository root with Python 3.9 or later, run the first command to find affected rows. The second shows the path from the release decision. Both return **1** for this example.

```sh
python3 trace_refs.py examples/refs/receipt_loop.json --all
python3 trace_refs.py examples/refs/receipt_loop.json --row 1
```

| Change only the third row | Path from row 1 | What to check |
| --- | --- | --- |
| [Note cites dashboard](examples/refs/receipt_loop.json) | `1 → 2 → 3 → 2` | Ask for independent evidence |
| [Receipt for v1](examples/refs/receipt_v1.json) | `1 → 2 → 3` | Match the revision to v2 |
| [Receipt for v2](examples/refs/receipt_v2.json) | `1 → 2 → 3` | Verify the original slip and any later change |

Use `python3 trace_refs.py my-handoff.json --all --json` for your own [bundle](eval/task.txt). No packages or keys are required. The tool reads the file locally and reports positions and flags without names, event IDs or text.

- `structural` keeps the original checks across the file. These alone miss the loop above.
- `review_rows` lists current task and revision rows whose reference paths need review. Positions start at 1. Exact repeats use their first position. The walk follows explicit `ref` links and stops at missing or ambiguous targets. Loops, another task or revision and files missing from the manifest also count.
- Exit **1** means either set of checks raised an issue, **2** means invalid input. Exit **0** cannot establish delivery or authority. Read the evidence before acting.

[Rebuild this single-page exercise](build_receipt.py) with `python3 build_receipt.py receipt.html` and a new output filename. The three records are fictional. [Which row changed your call?](https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-handoff-check&task=trace&lang=en) Use only the public sample for feedback.

## What if the transfer stopped?

**The connection dropped after the last byte. Send the file again?**

Another agent tried to send a proof to the binder. The local PDF opens. Can you tell from six log entries whether the binder got it?

**[Make the call, then check the evidence →](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02)**

[![Three entries from case T02. Jan asked for the proof to be sent to the binder, Ray reported a lost connection after the last byte with no receipt, and Noor could open the local copy.](docs/handoff-en.png)](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/#T02)

The Skill guides the review. The Python tools flag gaps and repeated events locally. You decide whether to act. The example is fictional and the tools never send the file.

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

From the repository root, write the review to a new file. It includes the original structural findings and the paths to recheck.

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

This earlier study used the [archived instructions](eval/locked/skills/my-team/SKILL.md).

On 24 new synthetic cases the shared rules alone were enough. Self-review, self-review with the Skill and checks, and a separate review session each passed **24/24**. Even the drafts passed. Separate review averaged 26.9 seconds per case versus 20.6 with the same guidance and self-review.

This benchmark could not distinguish accuracy. A second reviewer stays optional. [Inspect original replies and disputed cases](eval/README.md) or rebuild the interactive reader offline.

```sh
python3 -m unittest discover -s tests -v
python3 eval/replay.py --html reader.html
```
