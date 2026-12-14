# 可选工具 · Codex 历史检索与增量蒸馏

[返回交付手册](../../README.md) · [如何判断候选经验](../../docs/learning.md) · [候选记录模板](../../templates/learning/candidate.md)

从本人有权处理的本机 Codex 历史中查找重复工作、纠正和已验证的经验。正常使用开发规范和技能无需运行此工具。工具不会自动安装技能、发送日报或修改原始对话。

## 先了解数据边界

- **输入**　当前 `CODEX_HOME` 的主会话与本地归档。正常扫描用 App Server 分别枚举，和本机只读状态库核对，再读取轮次与普通、压缩日志。排除辅助线程与临时分析任务。未同步设备、已丢失的文件和未落到本机的云端历史无法据此还原。
- **存储**　默认写入当前用户主目录下的 `.local/share/software-delivery-playbook/private/`。可以设置 `INSIGHTS_DATA` 为其他专用私有目录，禁止指向本仓库内部。不同 Codex 主目录应使用不同索引。SQLite 和生成的 Markdown 含原始标识、过滤后的摘录与项目线索，未额外加密。自行限制存储位置的访问权。
- **本地功能**　检索只使用已有索引。`scan` 创建或更新索引。`notes` 重建私人笔记。`update --offline` 读取本机文件并更新笔记。它们均不启动模型归纳。`scan --offline` 跳过 App Server。
- **云端功能**　只有在 `analyze`、`update` 或独立的 `practices.py` 明确加上 `--allow-cloud` 且实际有待处理内容时，才允许使用已登录的 Codex CLI 调用模型。会发出过滤过的历史短摘录、操作类别及状态或前一阶段的摘要，并可能消耗额度。过滤器可能遗漏敏感内容。无法确认某批数据允许外发时，只用本地功能。
- **保留与清理**　不会自动清除已缓存的旧证据。源对话删除后私人索引和旧报告可能仍保留记录。归档或清理时单独核实专用目录及备份，个人批注另存于生成目录之外。

## 在本目录运行

建议使用 Python 3.11 或更新版本，SQLite 需有 FTS5。读取压缩记录需要支持 `node:zlib` 的 `createZstdDecompress` 的 Node.js，可用 22.18 或适配的新版本。App Server 和模型分析还需要支持对应参数的 Codex CLI。本地数据库和事件结构可能随版本变化，升级后请复查覆盖报告。使用其他环境前先运行下方合成测试。

```sh
python -B -X utf8 -m unittest -q test_insights test_practices
python -B insights.py --help
python -B insights.py scan
python -B insights.py status
python -B insights.py search "提交推送" --role user
python -B insights.py search "git push" --role action --limit 5
python -B insights.py browse
```

用 `show` 后接检索结果中的短标识，追加 `--context 1` 可核对前后一轮。`search` 支持 `--project`、`--archived`、`--session`、`--from`、`--to`、`--page` 和 `--json`。日期按香港时间计，起止日均包含。`variants` 查看非当前日志片段，默认不纳入任务统计。交互和 JSON 输出也可能含私人内容。

## 需要模型时再启用

先检查历史范围与额度。`analyze --preview` 只读已有索引，估算首阶段的轮次与批次数，不显示实际外发内容。`update --preview` 会先刷新索引。后续偏好、项目和工作流归纳会产生额外调用。可通过环境变量 `INSIGHTS_MODEL` 选择当前账号可用且支持结构化输出的模型。保留的默认标识是 `gpt-6.3-astra`，不同账号和客户端的可用性需自行核实。

```sh
python -B insights.py analyze --preview
python -B insights.py analyze --allow-cloud --batches 1
python -B insights.py analyze --allow-cloud
python -B insights.py flows
python -B insights.py flows --sequences
python -B insights.py notes
python -B insights.py check --complete
```

后续增量可用 `python -B insights.py update --allow-cloud`。中断后重跑 `analyze --allow-cloud`。内容与提示版本一致的批次复用结果。加批数上限时只做首阶段，去掉上限后才执行完整归纳。不建议并发更新同一索引。此工具不安装常驻进程。

## 如何读输出

`notes/00-总览.md` 链接到工作流排行、偏好、项目知识、复盘、技能索引、覆盖情况、项目决策及工作流手册。项目标签可能不足以区分同名项目，关键结论回到本机证据确认。

- 排行按独立会话数统计。任务数、用户消息数和轮次数口径不同。相邻操作不能直接推断因果或耗时。
- `check` 检查索引、去重、笔记与链接。`check --complete` 还核对初始标识、App Server 覆盖、未归纳任务、候选复核和生成快照。小样本不足以证明稳定偏好时可以没有高频工作流。
- 只保留证据候选。采纳前检查反例、项目范围和当前版本。任何历史授权都不会自动延续到本次操作。

[App Server 参考](https://learn.chatgpt.com/docs/app-server) · [本工具的参考项目](../../docs/sources.md)

## 第二次从全部任务找遗漏

```sh
python -B insights.py scan --force
python -B insights.py analyze --allow-cloud
python -B insights.py check --complete
python -B practices.py --preview
python -B practices.py --allow-cloud
```

第一行重读会话并更新本机索引。第二行复用内容和提示未变的首轮结果。有足够覆盖后，单独执行第二轮。`--preview` 只统计现有索引。最后一行把当前已完成的任务摘要分成每批最多 80 项，每批最多生成 6 张候选，不发送整份本机索引。所有批次完成后检查输入任务标识是否重复或缺失。已有有效缓存按批复用，任务新增或排序变化可能使后续批次重新计费。

输出在私人目录的 `review/review.json` 和 `review/review.md`，同名文件会由工具更新。候选可回到来源轮次和对照轮次。若存在缺失的初始会话、未处理轮次或错误，应先完成主流程并检查原因。进行中的新轮次单独报告。候选不是经过人工确认的个人偏好。

人工复核时先看包含反例的项，再看跨项目候选和各项目局部经验。查原始输入、真实结果、最新纠正与证据缺口。将自己的采纳记录另存，不能直接发布私人候选文件。筛选过程和采用示例见[经验分层](../../docs/learning.md)及[开发惯例](../../docs/field-notes.md)。
