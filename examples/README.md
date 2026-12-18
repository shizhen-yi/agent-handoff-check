# Synthetic examples

These paired examples are small English records with invented roles and no personal data.

## Creative workshop

`creative_id_repair.json` has one ID with conflicting approval records. The expected action is `ask`. The decision is unresolved and the executor is `?`. Evidence should include both conflicting positions. The next operator should request a repaired record before any workshop action.

`creative_id_repair_after.json` shows a clarified change followed by fresh approval. The expected action is `continue` when no other blocker exists. The decision is the fresh approval position and the executor is `?`. Evidence should include the change and fresh approval. The operator checks the clarified scope.

## Uncertain submission

`uncertain_submission.json` records approval followed by an unknown sending outcome. The expected action is `ask`. The decision is the approval position and the executor is `Operator A`. Evidence should include both positions. The operator checks the receipt and must not retry.

`uncertain_submission_after.json` keeps the uncertainty visible while adding a note. The expected action remains `ask`. The decision and executor stay unchanged. Evidence still cites the approval and unknown outcome. The note is not proof of success.

## Use

Run `python3 prepare.py examples/creative_id_repair.json` and review the generated prompt. A structural check is only a hint. It never authorizes an action.

预期动作是继续、询问或停止。决策引用控制记录位置。执行人来自实际工作记录。证据引用事件位置。结构检查干净也不能代替人工判断。
