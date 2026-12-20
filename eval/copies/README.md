# Did the new guidance change the answer?

Two separate AI sessions each read [the same eight fictional handoffs](input.json) and one version of the instructions. They received neither the [prewritten key](key.json) nor the other session's answers. Each returned one batch of structured recommendations without performing any action. Run `python3 eval/copies/replay.py` from the repository root to score those saved answers.

| Instructions and saved answers | Action | Executor | All fields scored correctly |
| --- | ---: | ---: | ---: |
| [Earlier](../locked/skills/my-team/SKILL.md) · [river](river.json) | 8/8 | 8/8 | 5/8 |
| [Revised](../../skills/my-team/SKILL.md) · [sand](sand.json) | 8/8 | 8/8 | 8/8 |

Each answer needs the expected next action, controlling decision row and executor, plus at least the listed evidence rows. Extra valid rows are allowed. The scorer requires a reason but does not grade its prose. GL and NY in river omitted the first export. KC picked the wrong controlling row. In GL, omitting the rough cut hides why the second export needs a separate check. Both sessions still recommended asking before acting.

One response per version, eight related examples, no unguided baseline. The executor is the same across these cases. The difference in citations could reflect sampling or the choice of required evidence. This exercise cannot establish a general accuracy gain, host discovery or a successful real handoff. For the independent earlier three-arm exercise see [the original study](../README.md).
