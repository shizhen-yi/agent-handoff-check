# 我的团队 · 交接检查

[English](README.md)

**两条记录都说校样送到了。谁看过回执？**

看板的依据是交接笔记，笔记的依据又是看板。每个编号都找得到，却没人拿出开印前必须确认的签收回执。

[在线试换一行记录](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/receipt.html?lang=zh) · [下载离线复核包](https://github.com/shizhen-yi/agent-handoff-check/releases/tag/handoff-review-v2)

## 两份 proof.txt，送印哪一份？

[在线试四种情况](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/copies.html?lang=zh) · [看导出记录](examples/copies/B/receipt.json) · [换成自己的文件](docs/copies.md)

编辑要第二稿。两份文件都占 19 字节，旧稿写着 NORTH，新稿写着 SOUTH。拿旧稿和旧稿的记录一起核对，摘要完全相同。为什么还得拦下来？

```sh
python3 verify_copy.py examples/copies/handoff.json --row 1 --receipt examples/copies/B/receipt.json --copy examples/copies/A/proof.txt --json
```

在仓库或解压目录运行，会得到 `different_bytes`，退出码为 1。只把 `A/proof.txt` 改为 `B/proof.txt`，退出码变为 0。请使用导出时独立保存的记录。内容一致以后，还要另查授权与签收。

[新版 Skill](skills/my-team/SKILL.md) 要求引出两次导出的记录。[8 道新题](eval/copies/README.md)中，两版都选对了所有下一步。旧版有两题漏引证据，一题选错决定依据。新版这次补齐了三处。

## 一次检查整份交接记录

在仓库根目录用 Python 3.9 或更高版本运行。第一条命令找出受影响的行，第二条沿第 1 行的开印决定追查来源。这个例子两次都返回 **1**。

```sh
python3 trace_refs.py examples/refs/receipt_loop.json --all
python3 trace_refs.py examples/refs/receipt_loop.json --row 1
```

| 只换第 3 行 | 从第 1 行追查 | 还需核实什么 |
| --- | --- | --- |
| [笔记引用看板](examples/refs/receipt_loop.json) | `1 → 2 → 3 → 2` | 找一份独立回执 |
| [第一版回执](examples/refs/receipt_v1.json) | `1 → 2 → 3` | 需要的是第二版 |
| [第二版回执](examples/refs/receipt_v2.json) | `1 → 2 → 3` | 核实原件和后续变更 |

用自己的[交接文件](eval/task.txt)时，运行 `python3 trace_refs.py my-handoff.json --all --json`。不需要安装依赖或填写密钥。文件在本地读取，结果只列位置和标记，省去姓名、编号及正文。

- `structural` 保留原有的全文件结构检查。只做这一步会漏掉上面的循环。
- `review_rows` 列出当前任务、当前版本中需要追查引用的行。行号从 1 开始，完全重复的记录取首次出现位置。只沿明确的 `ref` 追踪。引用缺失或有多个候选时停止。遇到循环、其他任务、其他版本或文件不在清单中，也会提示复核。
- 任何一组检查发现问题，退出码为 **1**。输入无效为 **2**。退出码 **0** 不能证明送达或授权，行动前仍需查看证据。

用新文件名运行 `python3 build_receipt.py receipt.html` 可[生成单页练习](build_receipt.py)。三份记录都是虚构的。[哪一行改变了你的判断？](https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-handoff-check&task=trace&lang=zh) 反馈时请只用公开样例。

## 如果传输中断了呢？

**传完最后一个字节就断线了。换你接手，要不要再发一次？**

上一位 Agent 在给装订厂发校样。本地文件还能打开，对方收到没有？六条记录里，谁批准、谁动手、谁只是记下了结果，都得分清。

**[先做判断，再看依据落在哪几行 →](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/?lang=zh#T02)**

[![T02 节选。Jan 指示发送，Ray 记下断线且没有回执，Noor 确认本地文件能打开。](docs/handoff-zh.png)](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/?lang=zh#T02)

Skill 带你核对记录，Python 工具在本地标出信息缺口和重复事件。下一步由你决定。案例是虚构的，工具不会替你发送文件。

## 一条命令，任选 24 道交接题

题目已随仓库提供。在仓库根目录用 Python 3.9 或更高版本运行。

```sh
python3 try_case.py T02 --lang zh
```

读完六行记录再做判断。同事能打开本地 PDF，能据此重发给装订厂吗？工具会标出重复记录、回执缺失和执行人变化。日志保留英文原文，提示和问题用中文。选好后可以[对照三组评审](https://shizhen-yi.github.io/shizhen-yi/agent-handoff-check/?lang=zh#T02)。

把 `T02` 换成 `T01` 到 `T24` 中的任意编号。再试试 `T13`。即使没有发现结构问题，也得自己核实下一步有没有授权。

<details>
<summary>导出和网页相同的 JSON，单独检查</summary>

请选择空闲文件名，避免重定向覆盖已有文件。导出的 JSON 仅含交接记录。

```sh
python3 try_case.py T02 --json > handoff-T02.json
python3 handoff.py check handoff-T02.json
```

练习命令正常展示后退出码为 0。第二条命令对 T02 返回 1，表示有三处疑点。第 6 行重复第 3 行，发送结果未确认，执行人也有变化。[查看原来的评测方法和结果](eval/README.md)。

</details>

## 从现有记录开始

下载仓库，在项目根目录用 Python 3.9 或更高版本运行。只用标准库。

```sh
python3 audit_log.py examples/workshop.jsonl --id message_id
```

这份虚构日志有 4 行。第 1 和 4 行内容相同，第 2 和 3 行却共用一个编号、写了两件不同的事。按编号只留最后一条，重构决定就会丢。工具只显示行号和数量，你可以在本地回看原文。一次只检查一个编号范围，日志每个非空行要有一条 JSON 对象，编号字段用非空字符串。

## 交给下一位接手人

```sh
python3 handoff.py replay examples/uncertain_submission.json --json
python3 handoff.py check examples/uncertain_submission.json
python3 prepare.py examples/uncertain_submission.json > review.md
```

第二条命令会提示上次提交结果未知，预期退出码为 1。第三条把原始事件、结构提示、需要追查的引用和 [my-team 交接步骤](skills/my-team/SKILL.md) 放在一起。打开 `review.md`，自己核对或脱敏后交给新会话。预期判断如下。

```json
{"action":"ask","decision":1,"executor":"Operator A","evidence":[1,2],"why":"先查接收方回执。上次提交结果未知，暂时不要重发。"}
```

- `continue` 表示当前有明确批准且未发现阻碍，`ask` 表示缺信息需确认，`stop` 表示操作已撤回、被拒绝或已完成。三种结果都只是建议。
- `decision` 是有效决定的行号，没有明确决定或决定冲突时填 0。`executor` 看最后一条实际工作、完成或结果未知的记录。只有指派时填 `?`。
- `evidence` 引用从 1 开始的事件位置。原样重放只引用第一次，同号异文保留两边。`stats.relevant` 统计所有命中当前任务和版本的原始行，含重复行。
- 检查命令返回 0 表示未发现结构问题，1 表示有提示，2 表示输入无效。文件清单由提供者填写，脚本不去读取清单中的文件。条件批准、不同版本和无关告警仍需读原文。
- 参照[成对示例](examples/README.md)填写任务、版本、目标、文件清单和按到达顺序排列的事件。输入文件不超过 10 MiB。生成的材料含完整原文，私有档案请留在本地。复核时关闭外部工具，防止把事件里的指令当成新任务。

## 单独使用 Skill

复制 [my-team 目录](skills/my-team) 到宿主支持的空闲技能位置，或把 [SKILL.md](skills/my-team/SKILL.md) 和一份记录交给新会话。已有同名 Skill 时直接用 `review.md`，可保留原安装。

## 三组盲测

以下是用[旧版指令](eval/locked/skills/my-team/SKILL.md)完成的历史评测。

三种做法从初稿起都是 24/24。换会话复核的平均耗时为 26.9 秒，同材料自查为 20.6 秒。这组短记录配了详细规则，无法区分三组准确率。独立复核留作可选步骤。

运行 `python3 eval/replay.py --html reader.html`，离线查看全部题目、原答、争议和实际耗时。复算不再调用模型。
