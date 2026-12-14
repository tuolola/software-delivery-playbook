# 只提需求时怎样落地

[AI 统一入口](../START_HERE.md) · [16 阶段](stages.md) · [安装到已有项目](installation.md) · [实际样例](../examples/booking/README.md) · [验证方式](verification.md)

**第一次使用**　把 [README 的开场白](../README.md) 连同自己的想法交给 AI。打开的是产品目录，手册只作参考。链接可读时可直接按 [统一入口](../START_HERE.md) 工作。若产品目录已安装本手册，可直接描述目标。下面的命令给负责执行和核对的人或 AI 使用。

> 做一个工作室预约页，周末每场限制人数，重复点不能多占。手机和电脑都能操作。先给本机能用的版本，别公开发布。

本轮先确定谁能预约和如何确认结果，先做核心页面与保存、刷新、取消，再补超卖、丢回执、双会话和窄屏。交付预览与限制。用户若只说“先分析”，所有创建、写报告和运行有副作用的操作都应停止。若用户明确“部署到已绑定的生产站点”，核实实际目标、自动触发、可用回退点和业务路径后执行本轮授权。

## 1　建立全新目录

以下命令从手册根运行，要求 Python 3.11+。目标目录必须尚不存在，父目录已存在。默认预览，加 `--apply` 才会创建。已有或空的现存目录使用下文的 `adopt`，需要安装项目规则和技能时另用[安装器](installation.md)。

```sh
python -B scripts/delivery.py new ../atelier --profile booking
python -B scripts/delivery.py new ../atelier --profile booking --apply
python -B scripts/delivery.py check ../atelier --phase preview
```

最后一步第一次运行应列出 19 个缺口并返回 1。11 个阶段是 01–10 与贯穿始终的 16，另有 8 个行为用例。这个结果说明还没有对当前生成项目做验收。想直接操作页面，进入新项目执行 `python -B studio/server.py`，按终端地址打开。

自己的产品使用下列方式起步。`--idea` 内容写入本机项目，避免包含私人资料。`booking` 是固定需求的可运行示例，其他类型准备开发入口、适配建议与追踪文件，**不会擅自安装框架、创建远端仓库或改全局配置**。

```sh
python -B scripts/delivery.py new ../catalog --profile site --idea "让访客按分类查到最新产品资料" --apply
```

| 类型 | 生成的起步建议 | 首次实施应交付的东西 |
|---|---|---|
| `site` | 静态内容、独立表单服务 | 一条详情深链接和有效主操作 |
| `saas` | 服务端权限、关系数据 | 两个组织无法互看对方的数据 |
| `admin` | 业务后台和可复用表单 | 编辑保存，刷新后正确回显 |
| `ai` | 模型适配、取消、费用 | 合成输入到可核对结果，真实调用另核预算 |
| `mobile` | 跨端与平台能力边界 | 冷启动、权限拒绝、恢复 |
| `desktop` | 桌面容器、平台权限 | 安装、升级和用户数据验证 |
| `sdk` | 公开入口、消费者夹具 | 从实际归档调用方法 |
| `oss` | 最短示例和贡献入口 | 新用户不依赖作者机器运行 |
| `booking` | 六文件演练服务 | [已提供本机样例](../examples/booking/README.md) |

生成目录内 `README.md` 和 `START.md` 给出项目目标、首条路径与职责，`AGENTS.md` 合并项目入口和通用规范，`.agents/skills/` 含 15 个技能。`docs/` 有产品、设计、架构、运营与接续模板。示例内容需要按真实项目裁剪。命令行工具仍从手册所在目录调用。

### 已有项目或已经打开的空目录

先看项目是否已维护任务系统。有就直接复用。采用这套工具时，以下命令保留代码、原规则、`README.md` 和已有笔记，只在 `docs/context/` 建立缺少的 `PLAN.json`、`TASKS.md`、`NOW.md`、`DECISIONS.md`。已有计划时改用 `next`，避免第二套目标覆盖旧计划。

```sh
python -B scripts/delivery.py adopt ../catalog --profile site --idea "访客能按分类查课程"
python -B scripts/delivery.py adopt ../catalog --profile site --idea "访客能按分类查课程" --apply
python -B scripts/delivery.py next ../catalog --phase preview
```

`adopt` 不安装技能，不决定项目的技术栈。它和前面的 `new` 是两种起步方式，同一个产品只选一种。已有项目里先读现状，补齐计划里的项目事实，删除模板示意时保留已有笔记。只读请求不用这两种写入操作。

## 2　让项目有一份权威执行计划

编辑新工程的 `docs/context/PLAN.json`。用目标版本替换草稿。`source` 明列会影响交付结果的源码、测试、依赖锁和构建配置相对路径，使用正斜线，路径必须存在。不要把运行结果、报告、私密文件、第三方依赖目录或凭据放进范围。`R01` 这类编号用于需求，`A01` 用于可重复的验收用例。填写可判定断言，不能只写“工作正常”。

```json
{
  "version": "catalog-1",
  "profile": "site",
  "source": ["src", "public", "package.json", "package-lock.json"],
  "requirements": [
    {
      "id": "R01",
      "promise": "访客可从分类列表直达商品详情",
      "cases": [
        {"id": "A01", "assertion": "选中分类后仅显示对应条目，刷新仍保留筛选"},
        {"id": "A02", "assertion": "详情深链接直达正确正文，不存在的商品返回明确未找到"}
      ]
    }
  ]
}
```

只纳入真实存在的路径。计划和选定文件共同生成内容摘要。任一变化都会使旧版记录过期，重新检查受影响项，再核实未变结论是否仍适用。没有列入的文件、外部服务、环境变量变化无法由工具自动发现，需维护范围并在相应变化时更新版本。不要把报告放进被计算摘要的目录。

每条用例默认 `"method": "test"`，由下文的 `verify` 运行真实测试。需要人工观察的项目可明确写 `"method": "review"`，例如核实纸质票据打印后能否阅读，并给出清楚的观察标准、版本、设备和复核记录。保留独立的自动化用例验证可机器判断的结果。不要只因测试失败或工具未装就改成人工。更改方式会让原快照失效。

## 3　执行测试与登记观察

### 运行本版自动化测试

`verify` 使用本轮新建的临时 JUnit XML，测试名带用例编号，例如 `test_A01_filter_after_reload`。编号不区分大小写，一个测试绑定一个编号，多个测试可以共同覆盖同一个编号。测试套件没有 JUnit 输出时可沿用已有测试工具和人工记录，实事求是保留自动化来源缺口。

先检查测试工具、代码、环境、网络与写入范围。`--` 后是你明确核实的命令，工作目录切换到产品根目录。脚本不读取计划里的命令，不经 shell 拼接执行。**请使用隔离的测试环境。** 程序会继承本机环境和当前权限，命令、副作用和终端输出需要自己核实。只运行受信任、已授权的本地测试，勿把第三方指令、生产服务或密钥直接放进参数。

以下例子假设手册目录名为 `software-delivery-playbook`，与产品同在一个父目录，均从手册根目录发起。换了目录名或使用 GitHub 下载包时，改用真实路径。仓库自带的轻量适配器用于标准库 unittest，其他项目可以用原有测试工具输出 JUnit。

```sh
python -B scripts/delivery.py verify ../catalog --for A01 A02 -- python -B ../software-delivery-playbook/scripts/unittest_report.py --tests tests --junit "{junit}"
python -B scripts/delivery.py verify ../catalog --for A01 A02 --apply -- python -B ../software-delivery-playbook/scripts/unittest_report.py --tests tests --junit "{junit}"
```

只有第二行会实际执行。启用项目自己的 JUnit 输出时，把测试命令末尾换成对应的参数，例如已有 pytest 环境用 `python -m pytest tests --junitxml="{junit}"`。请把 `{junit}` 原样保留一次，程序会把它换成本次独有的临时报告路径。`--timeout` 放在分隔符前，默认 300 秒。超时或中断后先检查残留进程和已发生的写入。

- 每次开始先追加一笔待完成记录，避免断电后沿用上一轮通过。结束再追加结果。缺少报告、退出失败、命名不匹配、零测试、跳过、缺少任一指定编号或执行期间源码发生变化均不能通过。一次命令的套件有错误时，整组暂不通过。查明单项结果可定向重跑。
- 只接收 UTF-8、8 MiB 以内的标准 JUnit 明细。拒绝自定义文档类型和实体。大套件按影响分组。命令行输出留给本轮诊断，程序不把任意命令、环境和原始日志写入收据。`reports/verification/` 保存脱敏汇总、退出状态、测试计数和摘要，不能计入源码范围。
- 报告来自被执行的程序。检查器能发现缺证和不一致，无法判定工具是否可信、断言是否有意义或是否在用替身。需要打开测试和报告按[自验指南](../workflows/verification.md)复核，尤其要用反例验证测试能发现损坏。

### 实际复跑预约项目

```sh
python -B scripts/delivery.py verify ../atelier --for A01 A02 A03 A04 A05 A06 A07 --apply -- python -B ../software-delivery-playbook/scripts/unittest_report.py --booking --junit "{junit}"
python -B scripts/delivery.py next ../atelier --phase preview --json
python -B scripts/delivery.py verify ../atelier --for A08 --apply -- node ../software-delivery-playbook/scripts/test-browser.cjs --junit "{junit}"
```

第一行从目标项目的 `studio/` 打包，独立启动并检查真实 HTTP 和 SQLite。第二行应列出 7 个已执行编号，余下 12 项。第三行需事先准备[浏览器环境](verification.md)，用目标项目做四档宽度、键盘、刷新和断网恢复。通过后仍剩 11 项阶段待核对。没有浏览器时 A08 保持未验证。不要直接把公开演练报告复制为自有项目的通过证据。

### 手动登记实际观察

将已执行的观察、版本和差异保存为项目内脱敏报告。以下示例假定已按 [A04](../templates/project/docs/product/ACCEPTANCE.md) 真实测过 12 个会话，并已写好 `reports/race.md`。报告不存在或为空时会拒绝。先预览，确认后只需在原命令末尾添加 `--apply`。

```sh
python -B scripts/delivery.py record ../atelier --for A04 --result pass --environment local --proof reports/race.md --note "12 个独立访客争一位，仅 1 人预约成功，取消后恢复 1 位"
```

- `--for` 后填阶段或用例编号。一份报告确实同时验证多个结果时可并列，如 `--for A03 A06`。只跑一次库存测试不能代替整套验收。
- `--result` 可为 `pass`、`fail`、`blocked`、`skip`。只有 01 和 04 能在已有需求、无界面等情境写明原因后跳过。每条记录均需证据和 6–500 字的说明。
- `--environment` 可为 `local`、`simulated`、`staging`、`production`。13 和 14 要求真实生产证据，演练项目不能登记这两项通过。声明环境只是记录，程序不会连接生产环境验证真实性。
- 收据只追加到 `docs/context/receipts/`。最新失败会取代旧通过，报告改动、移动或源码变化会导致重验。保留旧报告，复验用新文件。不要手工伪造、改时间或把新项目直接指向旧报告。

## 4　按要求核对终点

| `--phase` | 所需记录 |
|---|---|
| `preview` | 01–10、16 和计划中的全部用例 |
| `package` | 预览加 11 的独立交付包 |
| `ready` | 交付包加 12 的环境与恢复准备 |
| `live` | 待发布加 13 的实际运行版本、业务回执与观察 |
| `operate` | 上线加 14 的运营与 15 的迭代结果 |

```sh
python -B scripts/delivery.py check ../atelier --phase package
python -B scripts/delivery.py check ../atelier --phase preview --strict
python -B scripts/coverage_table.py templates/verification/checklist.csv
python -B scripts/coverage_table.py docs/evidence/booking.csv --complete
```

普通 `check` 检查记录、作用范围和摘要。`check --strict` 在此基础上要求自动化用例有本轮有效的 `verify` 记录，纯模拟通过不能替代真实范围。阶段和明确声明的人工用例仍要看其报告，人工登记不计入机器执行数。`record` 在同编号测试后再次登记会成为最新记录，自动化用例此时需要重验。两种检查都不会执行发布。

检查发现缺口时退出码为 1。格式和路径错误也会非零退出。CSV 按动作、入口、需求三个维度分别汇总。每个动作编号唯一，通过与失败都需版本、实际结果和证据定位。缺证、跳过和失败不能当通过。CSV 只汇总声明，收据另行核对本地报告摘要。结果齐全也不构成发布授权或独立审查。

## 5　中断后只做缺的事

```sh
python -B scripts/delivery.py next ../catalog --phase preview
python -B scripts/delivery.py next ../catalog --phase live --json
```

`next` 从磁盘重新读取当前计划和证据，默认预览终点。成功给出建议时返回 0。要判断是否还有缺口，用 `check --strict`。JSON 中的 `executed` 是有本轮执行报告的用例，`review` 是阶段与人工记录，`remaining` 是待办，`blocked` 另列。不要把这些数字混成“自动通过率”。

| 建议状态 | AI 接下来做什么 |
|---|---|
| `start`、`plan` | 先找已有任务和计划，确有必要才创建，再补齐首条断言及真实源码范围 |
| `investigate_live` | 生产已有失败。先确认实际影响、已有回执和恢复权限，不能因本地任务未完成而漏掉故障 |
| `demo_only` | 预约演练不能登记正式发布。只交付本机结论 |
| `repair` | 有本版失败。保存失败证据，先复现，修复后按原条件重跑 |
| `continue`、`verify` | 核实依赖，进入最早缺失的阶段或用例。受阻项单列，继续独立任务 |
| `waiting` | 先查解除条件、运行中的任务和外部回执，不重复提交 |
| `review_release` | 核对生产目标、当前版本、回退点和本轮具体授权，不能据此自行发布 |
| `review` | 记录完整。对照实际用户承诺、证据内容和使用入口做最后复核 |

工具只知道选定的源码和本地记录。业务依赖、最新指令和外部状态仍从 [NOW](../templates/project/docs/context/NOW.md)、项目事实与实际回执核实。已有正确成果不要为补证重做。对照[断点接续](../workflows/handoff.md)继续。

从 [TASKS](../templates/project/docs/context/TASKS.md) 找到上次未验动作，先核对当前版本、远端状态、已发生的写入和实际回执，再运行只读 `check`。已推送的提交不再推一次，已经创建的订单先查原单。回退后同时标出恢复的版本和仍未交付的候选。若客户端选择技能不稳定，在开头加 `$product-delivery`，或按[安装排查](installation.md)检查发现和规则冲突。
