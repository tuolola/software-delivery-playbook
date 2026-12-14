# 只提需求时怎样落地

[16 阶段](stages.md) · [安装到已有项目](installation.md) · [实际样例](../examples/booking/README.md) · [验证方式](verification.md)

**日常使用只需描述目标。** 第一次为一个新项目准备本地规则、技能和任务入口后，在该目录打开新的 Codex 会话。下次直接说目标和交付到哪里。命令行用于创建初始文件和核对结果，使用者不需要逐条背诵。

> 做一个工作室预约页，周末每场限制人数，重复点不能多占。手机和电脑都能操作。先给本机能用的版本，别公开发布。

本轮先确定谁能预约和如何确认结果，先做核心页面与保存、刷新、取消，再补超卖、丢回执、双会话和窄屏。交付预览与限制。用户若只说“先分析”，所有创建、写报告和运行有副作用的操作都应停止。若用户明确“部署到已绑定的生产站点”，核实实际目标、自动触发、可用回退点和业务路径后执行本轮授权。

## 1　建立全新目录

以下命令从手册根运行，要求 Python 3.11+。目标目录必须尚不存在，父目录已存在。默认预览，加 `--apply` 才会创建。现有项目请用[安装器](installation.md)，不会被生成器覆盖。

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

## 3　用真实证据登记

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
python -B scripts/coverage_table.py templates/verification/checklist.csv
python -B scripts/coverage_table.py docs/evidence/booking.csv --complete
```

检查发现缺口时退出码为 1。格式和路径错误也会非零退出。CSV 按动作、入口、需求三个维度分别汇总。每个动作编号唯一，通过与失败都需版本、实际结果和证据定位。缺证、跳过和失败不能当通过。CSV 只汇总声明，收据另行核对本地报告摘要。结果齐全也不构成发布授权或独立审查。

## 5　中断后只做缺的事

从 [TASKS](../templates/project/docs/context/TASKS.md) 找到上次未验动作，先核对当前版本、远端状态、已发生的写入和实际回执，再运行只读 `check`。已推送的提交不再推一次，已经创建的订单先查原单。回退后同时标出恢复的版本和仍未交付的候选。若客户端选择技能不稳定，在开头加 `$product-delivery`，或按[安装排查](installation.md)检查发现和规则冲突。
