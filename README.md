# 软件交付手册 · Software Delivery Playbook

**只要说清楚想做什么。** 在能读仓库、编辑文件和运行测试的 AI 里打开自己的项目文件夹。第一次做产品，选一个空文件夹即可。复制下面这段，把最后一句换成你的想法。

```text
请先读取 https://github.com/tuolola/software-delivery-playbook/blob/main/START_HERE.md 并按里面的规范执行到本版完成。帮我做一个画室预约页，满员不能再约，先让我在电脑和手机上试用。
```

按这套流程，AI 先查项目，问清会改变结果的业务问题，然后实现、实测、修复并给你试用步骤。已有明确答案时直接做。只想听建议就说“先只说不改”。下次在同一个项目说“继续上一版，先核对已完成的工作”。购买、公开和生产变更按本轮授权执行。

**打不开链接时**，从 [GitHub 下载完整 ZIP](https://github.com/tuolola/software-delivery-playbook/archive/refs/heads/main.zip)，解压后把手册文件夹交给 AI，指定从 [START_HERE.md](START_HERE.md) 开始。普通聊天窗口只能完成它有权限做的部分。手册不会在会话关闭后自行运行。

**给 AI**　收到仓库链接和产品需求时，从 [START_HERE.md](START_HERE.md) 开始，使用用户自己的目标和产品目录。画室预约只是示例。

[AI 统一入口](START_HERE.md) · [如何引导需求](workflows/discovery.md) · [怎样持续执行](workflows/execution.md) · [如何自验](workflows/verification.md) · [失败后怎么修](workflows/recovery.md) · [断点接续](workflows/handoff.md)

## 想了解细节

V3 涵盖 [16 个阶段](docs/stages.md)、[15 个 Codex Skills](#skills) 和 [8 张流程图](#map)。只想交给 AI 执行，读完上面就够了。

| 现在要做什么 | 直接从这里开始 |
|---|---|
| 只有一个 idea | [判断值不值得做](skills/idea-validation/SKILL.md) → [定首版与验收](skills/product-specification/SKILL.md) → [选技术栈](skills/open-source-fit/references/stack-profiles.md) |
| 想把这套做法固定到项目 | [新建项目、记录证据、断点接续](docs/delivery.md) · [接入已有项目](docs/installation.md) |
| 想先看完整例子 | [一句话到可试用的完整例子](docs/evidence/guided-review.md) · [可运行的预约应用](examples/booking/README.md) · [八条实测记录](docs/evidence/booking.csv) · [并发、故障与回退](docs/evidence/rehearsal.json) |
| 要从本地预览做到正式上线 | [16 阶段执行表](docs/stages.md) · [发布分流](#flow-4) · [恢复手册](skills/release-and-verify/references/rollback.md) |
| 想看个人经验如何变成规范 | [真实场景与反例](docs/field-notes.md) · [检索和二次蒸馏](tools/insights/README.md) · [万 Star 参考与标准](docs/sources.md) |

[快速使用](#start) · [目录结构](#structure) · [选择技能](#skills) · [流程图](#map) · [演练示例](docs/examples.md) · [核验与维护](docs/verification.md)

<a id="map"></a>

| 流程图 | 回答的问题 |
|---|---|
| [01　从需求到上线](#flow-1) | 现在从哪一步开始，做到哪里算交付？ |
| [02　技术选型与工程开发](#flow-2) | 如何选技术栈、设计稿和 Block，怎样拆模块、写注释？ |
| [03　测试与验收](#flow-3) | 哪些变化需要回归、性能、压力、恢复或真实模型评测？ |
| [04　打包、部署与上线](#flow-4) | 如何选域名、服务器、Netlify，如何验证真正可用？ |
| [05　升级与迭代](#flow-5) | 旧代码何时清理，如何保护存量用户、迁移和回退？ |
| [06　知识蒸馏](#flow-6) | 如何从会话证据提炼个人规范、项目决策与技能？ |
| [07　Vibe Coding 从想法到上线](#flow-7) | 如何按 16 个阶段决定下一步，在预览、交付、待发布和上线之间判断？ |
| [08　AI 如何接手与验收](#flow-8) | 如何从一句话开始，主动查阅、补问、实施、修复和接续？ |

下载完整目录后，在浏览器打开 [docs/atlas/index.html](docs/atlas/index.html) 可离线缩放、拖动，按数字 1–8 切图。GitHub 页面可直接阅读下方八张流程图。

<a id="start"></a>

## 快速使用 · 可选的本地工具

**先跑一个完整例子。** 下载仓库后在根目录使用 Python 3.11 或更新版本。第一条启动本地预约应用，按提示打开地址，Ctrl+C 停止。第二条在独立临时目录验证打包、12 人争一位、故障检测和保留新数据的回退。只用标准库，不需要 Codex 登录。

```sh
python -B examples/booking/server.py
python -B scripts/rehearse.py
```

![陶艺预约应用桌面预览](docs/evidence/booking-desktop.png)

[手机布局](docs/evidence/booking-mobile.png) · [预约成功](docs/evidence/booking-confirmed.png) · [浏览器实测](docs/evidence/browser.json) · [HTTP 回归](docs/evidence/http-tests.txt)

**开始自己的新项目。** 在一个尚不存在的目录创建项目级规则、技能和文档起点。八类技术方向按目标选用，另有可直接运行的 `booking` 演练。默认预览，添加 `--apply` 才创建文件。通用项目类型不自动安装框架。详见[执行与接续](docs/delivery.md)。

```sh
python -B scripts/delivery.py new ../my-site --profile site --idea "让访客找到适合自己的课程"
python -B scripts/delivery.py new ../my-site --profile site --idea "让访客找到适合自己的课程" --apply
```

**接入已有项目。** 将示例路径换成自己的项目根目录。第一条只预览，第二条才写入。

```sh
python scripts/install.py --project ../my-project
python scripts/install.py --project ../my-project --apply
```

已有 `AGENTS.md` 时可以加 `--skills-only`，保留项目规则。跨项目安装省略 `--project ../my-project`。已有同名文件且内容不同时，脚本会在写入前停下。[安装、升级与撤回](docs/installation.md)

在目标项目打开新会话，直接描述业务需求和交付范围。

> 给工作室做个预约官网，先交桌面和手机都能用的预览。访客选择时段后能查到预约结果，重复提交不能占两个名额。

总流程会引导助手先确认主路径，按需读选型、设计和验收要求，交付到预览。实际隐式选择取决于客户端和模型，可用 `$product-delivery` 明确指定。[查看触发与授权示例](docs/examples.md) · [核对技能发现与盲测](docs/verification.md)

> **使用边界**　只读任务只查证。付费、真实交易、外部发送、生产数据变更和发布按当次授权执行。安装不会启动历史扫描、安装本地模型或改动 `config.toml`。

<a id="structure"></a>

## 目录结构

```text
software-delivery-playbook/
├── README.md                        新手入口与八张流程图
├── START_HERE.md                    给 AI 的统一入口
├── AGENTS.md                        区分使用手册和维护手册
├── workflows/                       需求、执行、验收、恢复与接续
├── global/
│   └── AGENTS.md                    个人开发规范与技能选择
├── skills/                          1 个总流程和 14 个专项技能
│   └── product-delivery/            以总流程为例
│       ├── SKILL.md                 适用范围、动作和交付标准
│       ├── agents/openai.yaml       显示名、调用提示和匹配设置
│       └── references/              按需读取的操作指南
├── templates/
│   ├── project/                     需求、设计、架构、协作与运营
│   ├── monorepo/                    多项目根目录导航
│   ├── verification/                入口清单、验收和发布记录
│   └── learning/                    候选经验
├── docs/
│   ├── diagrams/                    Mermaid 原件与 SVG
│   ├── atlas/                       离线看图页
│   └── evidence/                    回归、演练数据与界面截图
├── examples/booking/                可独立运行的预约应用
├── tools/insights/                  可选的本地检索和增量蒸馏
├── scripts/                         初始化、验收、演练、安装与绘图
├── tests/                           隔离测试和技能行为样例
└── .github/workflows/               持续集成检查
```

<details>
<summary>展开完整文件树，含全部技能与参考资料</summary>

<!-- begin:tree -->
```text
software-delivery-playbook/
├── .github/
│   └── workflows/
│       └── check.yml
├── docs/
│   ├── atlas/
│   │   ├── index.html
│   │   ├── viewer.css
│   │   └── viewer.js
│   ├── diagrams/
│   │   ├── 01-lifecycle.mmd
│   │   ├── 01-lifecycle.svg
│   │   ├── 02-engineering.mmd
│   │   ├── 02-engineering.svg
│   │   ├── 03-verification.mmd
│   │   ├── 03-verification.svg
│   │   ├── 04-release.mmd
│   │   ├── 04-release.svg
│   │   ├── 05-iteration.mmd
│   │   ├── 05-iteration.svg
│   │   ├── 06-learning.mmd
│   │   ├── 06-learning.svg
│   │   ├── 07-vibe-delivery.mmd
│   │   ├── 07-vibe-delivery.svg
│   │   ├── 08-guided-delivery.mmd
│   │   └── 08-guided-delivery.svg
│   ├── evidence/
│   │   ├── booking-confirmed.png
│   │   ├── booking-desktop.png
│   │   ├── booking-mobile.png
│   │   ├── booking-narrow.png
│   │   ├── booking.csv
│   │   ├── browser.json
│   │   ├── guided-review.md
│   │   ├── guided.json
│   │   ├── http-tests.txt
│   │   ├── preview.json
│   │   ├── rehearsal.json
│   │   └── routing.json
│   ├── delivery.md
│   ├── examples.md
│   ├── field-notes.md
│   ├── installation.md
│   ├── learning.md
│   ├── sources.md
│   ├── stages.md
│   └── verification.md
├── examples/
│   └── booking/
│       ├── public/
│       │   ├── app.js
│       │   ├── index.html
│       │   └── style.css
│       ├── README.md
│       ├── server.py
│       ├── store.py
│       └── VERSION
├── global/
│   └── AGENTS.md
├── scripts/
│   ├── check.py
│   ├── check_discovery.py
│   ├── check_examples.py
│   ├── checkpoints.py
│   ├── coverage_table.py
│   ├── delivery.py
│   ├── eval_routing.py
│   ├── guidance.py
│   ├── install.py
│   ├── profiles.py
│   ├── rehearse.py
│   ├── rehearse_guided.py
│   ├── render-diagrams.cjs
│   ├── studio_lab.py
│   ├── test-browser.cjs
│   ├── unittest_report.py
│   └── verification.py
├── skills/
│   ├── branch-integration-check/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── codex-daily-report/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── diagnose-with-evidence/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── git-publish-checked/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── idea-validation/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── economics.md
│   │   │   └── experiment.md
│   │   └── SKILL.md
│   ├── interface-change-review/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── design-paths.md
│   │   │   └── design-system.md
│   │   └── SKILL.md
│   ├── open-source-fit/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── decision.md
│   │   │   └── stack-profiles.md
│   │   └── SKILL.md
│   ├── package-delivery/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── parity-audit/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── SKILL.md
│   ├── product-delivery/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── architecture.md
│   │   │   ├── change-impact.md
│   │   │   ├── commercial-readiness.md
│   │   │   ├── delivery-checklist.md
│   │   │   ├── documentation.md
│   │   │   ├── engineering-standards.md
│   │   │   ├── execution-loop.md
│   │   │   ├── independent-review.md
│   │   │   ├── product-planning.md
│   │   │   └── project-bootstrap.md
│   │   └── SKILL.md
│   ├── product-operations/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── experiments.md
│   │   │   └── metrics.md
│   │   └── SKILL.md
│   ├── product-specification/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── acceptance.md
│   │   │   └── traceability.md
│   │   └── SKILL.md
│   ├── quality-verification/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── ai-evaluation.md
│   │   │   ├── browser-e2e.md
│   │   │   ├── contract-testing.md
│   │   │   ├── lighthouse-performance.md
│   │   │   ├── load-stress.md
│   │   │   ├── network-recovery.md
│   │   │   ├── production-smoke.md
│   │   │   ├── prototype-coverage.md
│   │   │   ├── test-effectiveness.md
│   │   │   ├── unit-integration.md
│   │   │   └── visual-regression.md
│   │   └── SKILL.md
│   ├── release-and-verify/
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   ├── references/
│   │   │   ├── database-migration.md
│   │   │   ├── docker-service.md
│   │   │   ├── domain-dns.md
│   │   │   ├── github-actions.md
│   │   │   ├── hosting-selection.md
│   │   │   ├── netlify.md
│   │   │   ├── nginx-static.md
│   │   │   ├── npm-release.md
│   │   │   ├── production-verification.md
│   │   │   ├── rollback.md
│   │   │   ├── seo-launch.md
│   │   │   └── vps-purchase.md
│   │   └── SKILL.md
│   └── security-readiness/
│       ├── agents/
│       │   └── openai.yaml
│       ├── references/
│       │   ├── data-boundaries.md
│       │   └── distribution.md
│       └── SKILL.md
├── templates/
│   ├── learning/
│   │   └── candidate.md
│   ├── monorepo/
│   │   ├── AGENTS.md
│   │   └── PROJECT_INDEX.md
│   ├── project/
│   │   ├── docs/
│   │   │   ├── architecture/
│   │   │   │   └── CONTRACTS.md
│   │   │   ├── context/
│   │   │   │   ├── history/
│   │   │   │   │   └── README.md
│   │   │   │   ├── DECISIONS.md
│   │   │   │   ├── MAP.md
│   │   │   │   ├── NOW.md
│   │   │   │   ├── RISKS.md
│   │   │   │   ├── RUNBOOK.md
│   │   │   │   └── TASKS.md
│   │   │   ├── design/
│   │   │   │   └── CORE_PAGE.md
│   │   │   ├── operations/
│   │   │   │   ├── METRICS.md
│   │   │   │   └── SAFETY.md
│   │   │   └── product/
│   │   │       ├── ACCEPTANCE.md
│   │   │       ├── FEATURES.md
│   │   │       ├── MVP.md
│   │   │       ├── PRD.md
│   │   │       ├── ROADMAP.md
│   │   │       ├── USER_FLOWS.md
│   │   │       ├── USER_STORIES.md
│   │   │       └── VALIDATION.md
│   │   ├── AGENTS.md
│   │   ├── PROJECT_INDEX.md
│   │   └── README.md
│   └── verification/
│       ├── checklist.csv
│       ├── release.md
│       └── report.md
├── tests/
│   ├── routing.csv
│   ├── test_booking.py
│   ├── test_coverage_table.py
│   ├── test_delivery.py
│   ├── test_guidance.py
│   ├── test_install.py
│   └── test_privacy.py
├── tools/
│   └── insights/
│       ├── astra.py
│       ├── audit.py
│       ├── common.py
│       ├── curate.py
│       ├── distill.py
│       ├── history.py
│       ├── insights.py
│       ├── lookup.py
│       ├── notes.py
│       ├── patterns.py
│       ├── practices.py
│       ├── README.md
│       ├── rollout.mjs
│       ├── signals.py
│       ├── test_insights.py
│       ├── test_practices.py
│       └── workflows.py
├── workflows/
│   ├── discovery.md
│   ├── execution.md
│   ├── handoff.md
│   ├── recovery.md
│   └── verification.md
├── .gitattributes
├── .gitignore
├── AGENTS.md
├── README.md
└── START_HERE.md
```
<!-- end:tree -->

</details>

[全局规范](global/AGENTS.md)保存跨项目的习惯。[单项目入口](templates/project/AGENTS.md)和[多项目入口](templates/monorepo/AGENTS.md)约定当前项目规则。用[项目索引](templates/project/PROJECT_INDEX.md)定位当前状态、模块图、运行手册、决策、风险与历史。已有等价文档时沿用原文件。

<a id="skills"></a>

## 用一句话选择流程

| 需求示例 | 技能 | 验收重点 |
|---|---|---|
| 只有一个想法，值得投入吗 | [idea-validation](skills/idea-validation/SKILL.md) | 真实问题、试验、成本与停止条件 |
| 把想法写成首版 PRD 和验收标准 | [product-specification](skills/product-specification/SKILL.md) | 需求、边界、流程和可执行反例 |
| 从零做一个应用，或继续完成上线 | [product-delivery](skills/product-delivery/SKILL.md) | 明确起点和交付终点，按风险补齐阶段 |
| 这个框架或开源方案合适吗 | [open-source-fit](skills/open-source-fit/SKILL.md) | 真实源码、版本、许可、成本和试验 |
| 按这个原型或 Block 实现 | [interface-change-review](skills/interface-change-review/SKILL.md) | 来源、交互、动效、截图与双端 |
| 以新协议为准同步客户端 | [parity-audit](skills/parity-audit/SKILL.md) | 基准方向与下游行为 |
| 运行久了很卡，先只查 | [diagnose-with-evidence](skills/diagnose-with-evidence/SKILL.md) | 复现、证据、同类问题与修改边界 |
| 按真实场景做上线前回归 | [quality-verification](skills/quality-verification/SKILL.md) | 功能、性能、稳定性和测试有效性 |
| 把功能分支合进开发分支 | [branch-integration-check](skills/branch-integration-check/SKILL.md) | 来源、接收方、冲突及保留项 |
| 提交推送并确认本次 CI | [git-publish-checked](skills/git-publish-checked/SKILL.md) | 文件筛选、远端 SHA 与实际运行 |
| 检查上线前的数据、权限和第三方依赖 | [security-readiness](skills/security-readiness/SKILL.md) | 角色隔离、隐私、分发、费用与恢复 |
| 给我一份能装的正式包 | [package-delivery](skills/package-delivery/SKILL.md) | 真实归档、签名和独立使用 |
| 发布并检查用户能否访问 | [release-and-verify](skills/release-and-verify/SKILL.md) | 实际版本、业务验收和恢复 |
| 上线后用户在哪步放弃了，下一版怎么做 | [product-operations](skills/product-operations/SKILL.md) | 版本、分母、成本、留存、可撤回实验 |
| 按这周完成的工作写周报 | [codex-daily-report](skills/codex-daily-report/SKILL.md) | 日期、去重、证据与草稿边界 |

## 八张工作流全图

前六张保留原始图源。[第七张](#flow-7)展示 16 阶段和交付终点，[第八张](#flow-8)演示 AI 如何主动推进。旧版编号与新版对照见[阶段表](docs/stages.md)。

<a id="flow-1"></a>

### 01　从 0 到 1 的完整工作流

从用户任务和版本边界出发，经过技术规划、设计、工程初始化、功能开发、审查、测试、交付准备、基础设施、发布、运营和迭代。**先确定这次要交到哪里**。只要预览就停在预览，故障修复从取证开始。

[十六阶段执行表](docs/stages.md) · [总流程技能](skills/product-delivery/SKILL.md) · [产品规划](skills/product-delivery/references/product-planning.md) · [架构与契约](skills/product-delivery/references/architecture.md) · [交付核对表](skills/product-delivery/references/delivery-checklist.md)

![从 0 到 1 的完整工作流](docs/diagrams/01-lifecycle.svg)

<a id="flow-2"></a>

### 02　技术选型与工程开发

现有能力能解决问题时优先复用。需要新方案时比较源码、维护、授权、部署环境与退出成本。页面负责组合，事务和状态各有归属，公开接口说明单位、异常和取消语义。

[选型记录](skills/open-source-fit/references/decision.md) · [设计稿与 Block](skills/interface-change-review/references/design-paths.md) · [目录与工程起步](skills/product-delivery/references/project-bootstrap.md) · [模块化与中文 JSDoc](skills/product-delivery/references/engineering-standards.md)

![技术选型与工程开发](docs/diagrams/02-engineering.svg)

<a id="flow-3"></a>

### 03　测试、性能与回归验收

按影响选专项，关键项失败或缺证就回到复现、修复、定向和相关全量回归。以下数字来自不同项目的历史记录，用来说明实验方法。新任务应重新确认样本、环境与阈值。

| 历史场景 | 当时观察 | 可复用的验收方法 |
|---|---|---|
| 官网复刻 | 1,022 个入口确认 1,020 个，1,133 个动作确认 1,131 个 | [入口和动作分开计数](skills/quality-verification/references/prototype-coverage.md)，保留未确认项 |
| 浏览器与视觉 | 45/45 条主要使用模拟后端的 E2E，另有 42 张生产基线图 | [浏览器链路](skills/quality-verification/references/browser-e2e.md)和[视觉回归](skills/quality-verification/references/visual-regression.md)各自留证 |
| 流式渲染 | 30,000 条模拟事件，20 路调用，点击处理到下一帧的 P95 要求低于 200 ms | [首屏、交互和持续运行](skills/quality-verification/references/lighthouse-performance.md) |
| 实时语音 | 8、32、64 路分档，模拟上游下完成 768 轮，第 65 路受限 | [负载、压力与恢复](skills/quality-verification/references/load-stress.md)，单独说明真实服务边界 |
| 跨端与支付 | 两端共用 18 组场景，支付另测超时、503、重试与回调 | [契约矩阵](skills/quality-verification/references/contract-testing.md)和[账目断言](skills/quality-verification/references/unit-integration.md) |
| 模型质量 | 626 个真实模型文本话轮，严格通过率 81.6%，该轮未通过 | [关键失败判定](skills/quality-verification/references/ai-evaluation.md)，区分文本与语音全链路 |
| 测试有效性 | 停用计费接入后 1,190 项 API 测试仍通过 | [验证测试能否发现损坏](skills/quality-verification/references/test-effectiveness.md) |

[验收指南](skills/quality-verification/SKILL.md) · [逐入口 CSV](templates/verification/checklist.csv) · [验收报告模板](templates/verification/report.md)

![测试、性能与回归验收](docs/diagrams/03-verification.svg)

<a id="flow-4"></a>

### 04　打包、部署与正式上线

提交、推送、合并、部署、发包和公告分别判断。推送前先查分支和托管联动。上线后从用户入口核对实际版本、下载、安装与关键业务。

| 交付对象 | 对应路径 |
|---|---|
| 企业官网 | [托管选择](skills/release-and-verify/references/hosting-selection.md) · [GitHub + Netlify](skills/release-and-verify/references/netlify.md) · [Nginx 与 OSS](skills/release-and-verify/references/nginx-static.md) |
| 自有域名与服务 | [域名购买、DNS 与 HTTPS](skills/release-and-verify/references/domain-dns.md) · [服务器采购](skills/release-and-verify/references/vps-purchase.md) · [Node 与容器](skills/release-and-verify/references/docker-service.md) |
| 含存量数据的系统 | [备份与迁移](skills/release-and-verify/references/database-migration.md) · [线上验收](skills/release-and-verify/references/production-verification.md) · [恢复](skills/release-and-verify/references/rollback.md) |
| SDK 与应用 | [商用准备](skills/product-delivery/references/commercial-readiness.md) · [独立安装](skills/package-delivery/SKILL.md) · [npm、Release 与安装包](skills/release-and-verify/references/npm-release.md) |

[流水线核验](skills/release-and-verify/references/github-actions.md) · [发布记录模板](templates/verification/release.md)

![打包、部署与正式上线](docs/diagrams/04-release.svg)

<a id="flow-5"></a>

### 05　上线后的升级迭代

先查权威来源、存量用户和持久数据，再迁移调用方。确认无引用后清理过期别名、旧分支和失效文件。线上异常时先恢复可用版本，复核真实业务与新写入。

[变更影响矩阵](skills/product-delivery/references/change-impact.md) · [搜索与运营](skills/release-and-verify/references/seo-launch.md) · [当前状态模板](templates/project/docs/context/NOW.md) · [决策记录](templates/project/docs/context/DECISIONS.md)

![上线后的升级迭代](docs/diagrams/05-iteration.svg)

<a id="flow-6"></a>

### 06　个人知识与增量蒸馏

把长期偏好放入个人规范，重复步骤放入 Skills，当前事实放回项目，失败证据转成复盘与回归。独立会话、不同项目、跨度和反例共同决定一条经验能否复用。

[可选检索工具](tools/insights/README.md)支持主会话与归档核对、压缩记录、去重、全文检索、工作流排行和断点续跑。个人索引与笔记留在仓库外。模型归纳需显式允许，会发送过滤后的摘录并可能消耗额度。

[蒸馏方法](docs/learning.md) · [候选经验模板](templates/learning/candidate.md) · [方法与来源](docs/sources.md)

![个人知识与增量蒸馏](docs/diagrams/06-learning.svg)

<a id="flow-7"></a>

### 07　Vibe Coding 从想法到真实上线

从一次可证伪的需求开始。将需求、代码、测试、交付包和实际运行版本连起来，遇到失败回到可复现的输入。16 贯穿全程，记录最新决定、版本和不能重复的操作。只有实际达到的交付终点可以写进结果。

[新建与接续](docs/delivery.md) · [首个核心页](templates/project/docs/design/CORE_PAGE.md) · [任务表](templates/project/docs/context/TASKS.md) · [审查](skills/product-delivery/references/independent-review.md) · [运营](skills/product-operations/SKILL.md)

![从一个想法到正式上线的 16 阶段](docs/diagrams/07-vibe-delivery.svg)

<a id="flow-8"></a>

### 08　AI 如何从一句需求接手、执行和验收

先核对目标项目，再决定从哪里开始。已有订单或部署回执时先查结果。测试失败要修复并重跑，有一项受阻时继续其他任务。最后按实测结果说明现在能用到哪一步。

[统一入口](START_HERE.md) · [自动化验收与人工复核](docs/delivery.md) · [新项目与老项目实测](docs/verification.md) · [本机预览逐项复核](docs/evidence/guided-review.md)

![AI 主动阅读、引导需求、持续执行、自我验收和断点接续](docs/diagrams/08-guided-delivery.svg)

---

[安装说明](docs/installation.md) · [行为样例](tests/routing.csv) · [本地检查](docs/verification.md)
