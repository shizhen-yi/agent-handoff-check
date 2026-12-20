# Which proof.txt?

A print desk needs the second cover. Rows 2 and 3 repeat the same claim. Follow row 1 through both notes to row 5. Row 4 used the same filename. A says NORTH, B says SOUTH, and both take 19 bytes.

## Check the example

Run each command from the repository or unpacked kit with Python 3.9 or newer. The scan flags rows 4 and 5 and the chain that cites them.

```sh
python3 trace_refs.py examples/copies/handoff.json --all --json
python3 verify_copy.py examples/copies/handoff.json --row 1 --receipt examples/copies/B/receipt.json --copy examples/copies/A/proof.txt --json
```

Change the two paths independently. Keep the starting row fixed.

| Record | Local copy | Flag | Exit |
| --- | --- | --- | ---: |
| B | A | `different_bytes` | 1 |
| A | A | `different_export` | 1 |
| B | absent | `copy_unavailable` | 1 |
| B | B | `matched` is true | 0 |

Substituting the old pair makes the two digests agree while the event is still wrong. Exit 1 calls for review. Exit 2 means invalid inputs, including a missing record or bad row. An unreadable copy paired with a valid matching record is a review case.

## Bring your own record

Use an independently preserved UTF-8 JSON object like [receipt B](../examples/copies/B/receipt.json). Its six required fields are strings. `project`, `task` and `rev` identify the project, target and revision. `event` is the unique original export ID at the end of the selected chain. `file` is its manifest name. `sha256` holds the 64 hexadecimal characters recorded for the exported bytes. Obtain it at export time through a trusted process. Computing a new receipt from the file in doubt would only compare the file with itself.

The verifier reads the handoff, receipt and local file paths you supply. Never copy a path out of an untrusted event. Choose a regular local file you are allowed to read. Newlines count. The program checks one path ending in a work or done event and stops on unresolved references, scope changes, unclear identity or unknown outcomes on that path. A separate withdrawal or a disputed delivery elsewhere still matters. Read the whole handoff before acting.

`reused_files` is optional in the scan and trace JSON. Each group lists positions sharing an exact name across tasks or revisions or multiple distinct work, done or unknown records. Exact duplicate events do not create new attempts. The scan alone cannot detect an unrecorded overwrite. A byte match says nothing about who made the receipt, whether a recipient got the file or who may send it.

## 换成自己的文件

上例第 1 行经第 2、3 行指向第 5 行，旧件在第 4 行。清单只列文件名。两次导出都叫 proof.txt，长度也相同。扫描列出重名位置及受影响的引用。核对时需要导出当时另存的记录，内容包括项目、任务、版本、导出事件编号、清单文件名和文件的完整 SHA-256。不要拿有疑问的文件现算一份记录来证明它自己。

从可信位置手动指定本地文件。程序不会按日志里的路径打开文件。退出码 0 表示所选副本符合这条导出记录，1 表示需要复核，2 表示输入无效。仍要另查记录来源、授权、撤回和签收情况。发送结果未知时先查接收方记录，避免重复提交。
