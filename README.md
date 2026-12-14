# 软件交付手册 · Software Delivery Playbook

**从一句想法，到用户真正能完成任务。** 这套手册把产品验证、设计、开发、测试、发布、恢复和运营拆成 [16 个阶段](docs/stages.md)、[15 个 Codex Skills](#skills) 和 [7 张流程图](#map)。你可以只读手册，也可以在一个项目里让 Codex 按需使用这些规则。

| 现在要做什么 | 直接从这里开始 |
|---|---|
| 只有一个 idea | [判断值不值得做](skills/idea-validation/SKILL.md) → [定首版与验收](skills/product-specification/SKILL.md) → [选技术栈](skills/open-source-fit/references/stack-profiles.md) |
| 想给 Codex 一句话就开始 | [新建项目、记录证据、断点接续](docs/delivery.md) · [接入已有项目](docs/installation.md) |
| 想先看完整例子 | [可运行的预约应用](examples/booking/README.md) · [八条实测记录](docs/evidence/booking.csv) · [并发、故障与回退](docs/evidence/rehearsal.json) |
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

下载完整目录后，在浏览器打开 [docs/atlas/index.html](docs/atlas/index.html) 可离线缩放、拖动，按数字 1–7 切图。GitHub 页面可直接阅读下方七张 SVG 或展开原生 Mermaid 图。

<a id="start"></a>

## 快速使用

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
├── README.md                        使用入口与七张流程图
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
│   │   └── 07-vibe-delivery.svg
│   ├── evidence/
│   │   ├── booking-confirmed.png
│   │   ├── booking-desktop.png
│   │   ├── booking-mobile.png
│   │   ├── booking-narrow.png
│   │   ├── booking.csv
│   │   ├── browser.json
│   │   ├── http-tests.txt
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
│   ├── install.py
│   ├── profiles.py
│   ├── rehearse.py
│   ├── render-diagrams.cjs
│   ├── studio_lab.py
│   └── test-browser.cjs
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
├── .gitattributes
├── .gitignore
└── README.md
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

## 七张工作流全图

前六张保留原始图源。新增的[第七张](#flow-7)展示当前 16 阶段和交付终点。旧版编号与新版对照见[阶段表](docs/stages.md)。

<a id="flow-1"></a>

### 01　从 0 到 1 的完整工作流

从用户任务和版本边界出发，经过技术规划、设计、工程初始化、功能开发、审查、测试、交付准备、基础设施、发布、运营和迭代。**先确定这次要交到哪里**。只要预览就停在预览，故障修复从取证开始。

[十六阶段执行表](docs/stages.md) · [总流程技能](skills/product-delivery/SKILL.md) · [产品规划](skills/product-delivery/references/product-planning.md) · [架构与契约](skills/product-delivery/references/architecture.md) · [交付核对表](skills/product-delivery/references/delivery-checklist.md)

[放大查看 SVG](docs/diagrams/01-lifecycle.svg) · [编辑 Mermaid](docs/diagrams/01-lifecycle.mmd) · [回到导航](#map)

![从 0 到 1 的完整工作流](docs/diagrams/01-lifecycle.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:01-lifecycle -->
```mermaid
flowchart TB
    START([💡 产品想法 / 新需求])

    subgraph S1["第一阶段 · 产品与技术规划"]
        direction TB
        A["01 产品规划<br/>用户痛点 · 竞品调研 · 差异化<br/>商业模式 · 成本核算 · 版本划分"]
        B["02 技术规划<br/>技术栈选型 · 开源项目调研<br/>系统架构 · 数据库 · 接口契约"]
        C{"03 产品设计"}
        C1["参考网站<br/>模板及 Block"]
        C2["交互原型<br/>逐入口复刻"]
        C3["AI 概念图<br/>视觉及动效设计"]
        C4["确认设计方案<br/>组件选型 · 素材 · 交互状态"]
        A --> B --> C
        C --> C1 & C2 & C3
        C1 & C2 & C3 --> C4
    end

    subgraph S2["第二阶段 · 工程建设与开发"]
        direction TB
        D["04 工程初始化<br/>Git 仓库 · 标准目录结构<br/>开发环境 · 项目文档 · AI 规则"]
        E["05 功能开发<br/>模块化 · JSDoc · 公共能力复用<br/>接口对齐 · 多端同步 · 国际化"]
        F["06 代码质量审查<br/>冗余清理 · 依赖治理 · 旧逻辑清理<br/>职责拆分 · 同类问题排查"]
        D --> E --> F
    end

    subgraph S3["第三阶段 · 测试与验收"]
        direction TB
        G["07 测试验收"]
        G1["功能测试<br/>单元 · 集成 · E2E<br/>真实业务链路"]
        G2["性能测试<br/>Lighthouse · 负载<br/>压力 · 稳定性"]
        G3["专项测试<br/>视觉回归 · 弱网<br/>AI 评测 · 多端"]
        G4{"验收是否通过？"}
        FIX["定位根因<br/>修复同类问题<br/>补充回归用例"]
        G --> G1 & G2 & G3
        G1 & G2 & G3 --> G4
        G4 -->|未通过| FIX
    end

    subgraph S4["第四阶段 · 交付与上线"]
        direction TB
        H["08 交付准备<br/>Git 文件筛选 · 商用授权 · 隐私<br/>文档 · 正式打包 · 独立安装"]
        I["09 基础设施<br/>域名 · 服务器 · OSS<br/>DNS · HTTPS · 数据迁移"]
        J["10 正式发布<br/>Git 推送 · CI/CD · 版本管理<br/>部署 · 公网验证 · 业务验收"]
        J1{"线上验收通过？"}
        R["回滚至已验证版本<br/>保留日志及失败证据"]
        H --> I --> J --> J1
        J1 -->|失败| R
    end

    subgraph S5["第五阶段 · 运营与持续迭代"]
        direction TB
        K["11 产品运营<br/>SEO · 宣传 · 公告 · 用户反馈<br/>开源推广 · 成本复核"]
        L["12 持续迭代<br/>运行监控 · 故障排查 · 旧产物清理<br/>文档同步 · 日报周报 · 经验蒸馏"]
        M{"下一轮工作"}
        K --> L --> M
    end

    START --> A
    C4 --> D
    F --> G
    FIX --> E
    G4 -->|通过| H
    J1 -->|通过| K
    R --> FIX
    M -->|新需求| A
    M -->|技术升级| B
    M -->|修复问题| E

    classDef start fill:#17365d,color:#fff,stroke:#17365d
    classDef plan fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef dev fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef test fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef deploy fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef operation fill:#e1f5fa,stroke:#42a5be,color:#155a6c
    classDef error fill:#ffe5e5,stroke:#df6060,color:#972727
    class START start
    class A,B,C,C1,C2,C3,C4 plan
    class D,E,F dev
    class G,G1,G2,G3,G4 test
    class H,I,J,J1 deploy
    class K,L,M operation
    class FIX,R error
```
<!-- end:01-lifecycle -->

</details>

<a id="flow-2"></a>

### 02　技术选型与工程开发

现有能力能解决问题时优先复用。需要新方案时比较源码、维护、授权、部署环境与退出成本。页面负责组合，事务和状态各有归属，公开接口说明单位、异常和取消语义。

[选型记录](skills/open-source-fit/references/decision.md) · [设计稿与 Block](skills/interface-change-review/references/design-paths.md) · [目录与工程起步](skills/product-delivery/references/project-bootstrap.md) · [模块化与中文 JSDoc](skills/product-delivery/references/engineering-standards.md)

[放大查看 SVG](docs/diagrams/02-engineering.svg) · [编辑 Mermaid](docs/diagrams/02-engineering.mmd) · [回到导航](#map)

![技术选型与工程开发](docs/diagrams/02-engineering.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:02-engineering -->
```mermaid
flowchart TB
    A([收到开发需求]) --> B[读取项目规则和现有架构]
    B --> C{已有成熟实现？}

    C -->|有| D[评估现有能力<br/>优先复用和优化]
    C -->|没有| E[调研高 Star 开源项目<br/>官方文档及真实源码]

    E --> F[比较技术方案<br/>功能 / 性能 / 成本 / 维护 / 授权]
    F --> G[关键技术可行性验证]
    G --> H[确定技术栈和架构]
    D --> H

    H --> I[参考同类成熟项目目录结构]
    I --> J[划分模块职责与依赖方向]

    J --> K1[页面及业务模块]
    J --> K2[共享组件与公共逻辑]
    J --> K3[API 与数据契约]
    J --> K4[测试与工程脚本]

    K1 & K2 & K3 & K4 --> L[模块化开发]

    L --> M[统一代码风格<br/>JSDoc · 类型 · 命名 · 异常处理]

    M --> N{代码审查}

    N -->|文件职责过多| O[按职责拆分]
    N -->|重复实现| P[提取统一入口]
    N -->|历史兼容残留| Q[迁移调用方及数据<br/>删除旧实现]
    N -->|过度抽象| R[简化实现]

    O & P & Q & R --> L

    N -->|通过| S[同步文档、示例、测试及调用方]
    S --> T([进入测试验收])

    classDef blue fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef purple fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef yellow fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef green fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef red fill:#ffe5e5,stroke:#df6060,color:#972727
    class A,B,D,E,F,G,H blue
    class I,J,K1,K2,K3,K4,L,M purple
    class C,N yellow
    class O,P,Q,R red
    class S,T green
```
<!-- end:02-engineering -->

</details>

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

[放大查看 SVG](docs/diagrams/03-verification.svg) · [编辑 Mermaid](docs/diagrams/03-verification.mmd) · [回到导航](#map)

![测试、性能与回归验收](docs/diagrams/03-verification.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:03-verification -->
```mermaid
flowchart TB
    A([功能开发完成])

    A --> B["基础工程检查<br/>TypeScript · ESLint · 格式 · 构建"]

    B --> C["自动化测试"]
    C --> C1["单元测试<br/>函数及业务规则"]
    C --> C2["集成与契约测试<br/>API · 数据库 · 字段"]
    C --> C3["浏览器 E2E<br/>Playwright · Chrome"]

    C1 & C2 & C3 --> D["真实业务验收"]

    D --> D1["桌面端及移动端<br/>逐入口点击"]
    D --> D2["真实接口及数据库<br/>完整业务流程"]
    D --> D3["新用户体验<br/>首次进入到完成任务"]

    D1 & D2 & D3 --> E["专项测试"]

    E --> F1["视觉回归<br/>截图对照 · Pixelmatch"]
    E --> F2["前端性能<br/>Lighthouse · Performance"]
    E --> F3["服务端性能<br/>负载 · 压力 · 并发"]
    E --> F4["稳定性<br/>弱网 · 超时 · 断连恢复"]
    E --> F5["AI 专项<br/>真实模型 · 失败样本评测"]

    F1 & F2 & F3 & F4 & F5 --> G["测试有效性审查<br/>关键功能损坏时测试能否发现"]

    G --> H{"存在失败项或关键验证缺口？"}

    H -->|有| I["复现问题并保存证据"]
    I --> J["定位根因并排查同类问题"]
    J --> K["修复并增加回归用例"]
    K --> L["定向回归 → 全量回归"]
    L --> B

    H -->|无| M["生成验收记录<br/>通过 / 失败 / 跳过 / 待核实"]
    M --> N([允许进入交付准备])

    classDef blue fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef purple fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef yellow fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef green fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef red fill:#ffe5e5,stroke:#df6060,color:#972727
    class A,B,C,C1,C2,C3 blue
    class D,D1,D2,D3 purple
    class E,F1,F2,F3,F4,F5,G,H yellow
    class I,J,K,L red
    class M,N green
```
<!-- end:03-verification -->

</details>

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

[放大查看 SVG](docs/diagrams/04-release.svg) · [编辑 Mermaid](docs/diagrams/04-release.mmd) · [回到导航](#map)

![打包、部署与正式上线](docs/diagrams/04-release.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:04-release -->
```mermaid
flowchart TB
    A([测试验收通过])

    A --> B["提交前检查<br/>Git 忽略规则 · 无关文件 · 源码完整性"]
    B --> C["商用授权及隐私检查<br/>第三方依赖 · 素材 · 发布包"]
    C --> D["同步 README、版本号、示例和更新日志"]
    D --> E["清理 Mock、调试入口及临时数据"]
    E --> F["生产构建及独立安装验证"]
    F --> G{"交付类型"}

    G --> H1["企业官网"]
    G --> H2["全栈平台 / 后端服务"]
    G --> H3["SDK / 开源项目"]
    G --> H4["移动端 / 桌面端 / 应用"]

    H1 --> I1["GitHub + Netlify<br/>或静态包 + Nginx"]
    H2 --> I2["云服务器<br/>Docker / Node / 数据库"]
    H3 --> I3["npm 包<br/>Git Tag / GitHub Release"]
    H4 --> I4["APK / 安装包<br/>Host 应用挂载"]

    I1 --> J["域名及资源配置<br/>NameSilo · OSS · DNS · HTTPS"]
    I2 --> J

    J --> K["备份及迁移检查"]
    I3 --> L["版本、依赖及安装验证"]
    I4 --> L

    K & L --> M{"已获得对应发布授权？"}

    M -->|没有| WAIT([保留待发布产物])
    M -->|有| N["执行对应发布流程<br/>Git · CI/CD · 部署 · 发布"]

    N --> O{"流水线及发布成功？"}
    O -->|失败| P["分析日志并修复"]
    P --> F

    O -->|成功| Q["公网与实际产物验收<br/>访问 · 下载 · 安装 · 核心功能"]
    Q --> R{"用户实际可用？"}

    R -->|否| S["回滚并恢复服务"]
    S --> P
    R -->|是| T([正式上线])

    classDef blue fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef purple fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef yellow fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef green fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef red fill:#ffe5e5,stroke:#df6060,color:#972727
    class A,B,C,D,E,F blue
    class H1,H2,H3,H4,I1,I2,I3,I4,J,K,L purple
    class G,M,O,R,WAIT yellow
    class N,Q,T green
    class P,S red
```
<!-- end:04-release -->

</details>

<a id="flow-5"></a>

### 05　上线后的升级迭代

先查权威来源、存量用户和持久数据，再迁移调用方。确认无引用后清理过期别名、旧分支和失效文件。线上异常时先恢复可用版本，复核真实业务与新写入。

[变更影响矩阵](skills/product-delivery/references/change-impact.md) · [搜索与运营](skills/release-and-verify/references/seo-launch.md) · [当前状态模板](templates/project/docs/context/NOW.md) · [决策记录](templates/project/docs/context/DECISIONS.md)

[放大查看 SVG](docs/diagrams/05-iteration.svg) · [编辑 Mermaid](docs/diagrams/05-iteration.mmd) · [回到导航](#map)

![上线后的升级迭代](docs/diagrams/05-iteration.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:05-iteration -->
```mermaid
flowchart TB
    A([产品已上线])

    A --> B1["运营数据<br/>用户反馈 · 访问量 · 成本"]
    A --> B2["运行监控<br/>CPU · 内存 · 错误 · 延迟"]
    A --> B3["版本更新<br/>上游依赖 · 新功能 · 协议"]

    B1 & B2 & B3 --> C["明确本轮目标及影响范围"]
    C --> D["确认权威来源<br/>明确谁对齐谁"]
    D --> E["检查所有调用方及存量用户"]
    E --> F["迁移必要业务数据"]
    F --> G["更新实现及所有消费端"]
    G --> H["清理旧接口、别名、废弃文件<br/>兼容分支及无效测试"]
    H --> I["同步 API 文档、示例及版本"]
    I --> J["全仓库复查"]
    J --> K["回归测试及正式构建"]
    K --> L["确认线上存量客户端可用"]
    L --> M["发布新版本并验收"]

    M --> N{"运行正常？"}
    N -->|异常| O["回滚并复盘"]
    O --> C
    N -->|正常| P["清理确认无引用的旧发布物"]

    P --> Q["更新项目知识库"]
    Q --> R["提炼经验、规范及 Skills"]
    R --> A

    classDef blue fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef purple fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef green fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef yellow fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef red fill:#ffe5e5,stroke:#df6060,color:#972727
    class A,B1,B2,B3,C,D,E blue
    class F,G,H,I,J,K,L purple
    class M,P,Q,R green
    class N yellow
    class O red
```
<!-- end:05-iteration -->

</details>

<a id="flow-6"></a>

### 06　个人知识与增量蒸馏

把长期偏好放入个人规范，重复步骤放入 Skills，当前事实放回项目，失败证据转成复盘与回归。独立会话、不同项目、跨度和反例共同决定一条经验能否复用。

[可选检索工具](tools/insights/README.md)支持主会话与归档核对、压缩记录、去重、全文检索、工作流排行和断点续跑。个人索引与笔记留在仓库外。模型归纳需显式允许，会发送过滤后的摘录并可能消耗额度。

[蒸馏方法](docs/learning.md) · [候选经验模板](templates/learning/candidate.md) · [方法与来源](docs/sources.md)

[放大查看 SVG](docs/diagrams/06-learning.svg) · [编辑 Mermaid](docs/diagrams/06-learning.mmd) · [回到导航](#map)

![个人知识与增量蒸馏](docs/diagrams/06-learning.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:06-learning -->
```mermaid
flowchart TB
    A["Codex 全部历史会话"]
    B["提取需求、操作、用户纠正<br/>失败原因、解决方案及验收结果"]

    A --> B

    B --> C1["个人开发规范<br/>长期稳定偏好"]
    B --> C2["可复用 Skills<br/>具体操作流程"]
    B --> C3["项目知识库<br/>架构、决策及业务背景"]
    B --> C4["历史案例库<br/>测试证据、踩坑及复盘"]

    C1 & C2 & C3 & C4 --> D["从 0 到 1 总工作流"]

    D --> E["新项目开发"]
    D --> F["已有项目迭代"]
    D --> G["故障排查及发布"]

    E & F & G --> H["收集新经验和用户纠正"]
    H --> I["增量蒸馏 · 去重 · 更新置信度"]
    I --> B

    classDef source fill:#17365d,color:#fff,stroke:#17365d
    classDef rules fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef skill fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef core fill:#136b52,color:#fff,stroke:#136b52
    classDef loop fill:#fff3d6,stroke:#d6a23c,color:#81540a
    class A source
    class B,C1,C3 rules
    class C2,C4,E,F,G skill
    class D core
    class H,I loop
```
<!-- end:06-learning -->

</details>

<a id="flow-7"></a>

### 07　Vibe Coding 从想法到真实上线

从一次可证伪的需求开始。将需求、代码、测试、交付包和实际运行版本连起来，遇到失败回到可复现的输入。16 贯穿全程，记录最新决定、版本和不能重复的操作。只有实际达到的交付终点可以写进结果。

[新建与接续](docs/delivery.md) · [首个核心页](templates/project/docs/design/CORE_PAGE.md) · [任务表](templates/project/docs/context/TASKS.md) · [审查](skills/product-delivery/references/independent-review.md) · [运营](skills/product-operations/SKILL.md)

[放大查看 SVG](docs/diagrams/07-vibe-delivery.svg) · [编辑 Mermaid](docs/diagrams/07-vibe-delivery.mmd) · [回到导航](#map)

![从一个想法到正式上线的 16 阶段](docs/diagrams/07-vibe-delivery.svg)

<details>
<summary>展开 GitHub 原生 Mermaid 图</summary>

<!-- begin:07-vibe-delivery -->
```mermaid
flowchart TB
    GOAL(["一句业务需求 · 交付终点与授权"])
    AI["16 全程接续<br/>版本 · 任务 · 证据 · 禁止重复的动作"]
    IDEA["01 验证想法<br/>现有做法 · 最小试验 · 停止条件"]
    SPEC["02 产品定义<br/>首版范围 · 需求编号 · 失败断言"]
    STACK["03 技术选型<br/>复用 · 门槛 · 真实样本"]
    UX["04 交互设计<br/>首个核心页 · 状态 · 组件来源"]
    ARCH["05 系统架构<br/>数据契约 · 权限 · 事务"]
    INIT["06 工程初始化<br/>项目规则 · 目录 · 干净环境启动"]
    DEV["07 功能实现<br/>模块化 · 保存后回读 · 取消"]
    REVIEW["08 审查<br/>基线 · 反例 · 修复与复查"]
    TEST["09 测试验收<br/>回归 · 压力 · 弱网 · 实际回执"]
    SAFE["10 安全隐私<br/>隔离 · 留存 · 依赖与许可"]
    READY{"关键证据<br/>是否齐全"}
    FIX["复现首个失败<br/>修复同类问题 · 重跑"]
    PREVIEW(["预览交付 · 标明模拟范围"])
    PACK["11 打包<br/>版本摘要 · 独立安装"]
    ZIP(["独立交付包"])
    INFRA["12 基础设施<br/>托管 · 域名 · 备份与恢复"]
    WAIT(["待发布 · 保留已验产物"])
    PROD["13 正式发布<br/>提交 · 流水线 · 运行版本"]
    VERIFY{"用户路径<br/>验证通过"}
    RESTORE["停扩散 · 恢复原版<br/>复查期间新写入"]
    LIVE(["上线确认 · 真实入口与结果"])
    OPS["14 运营复盘<br/>成功率 · 成本 · 反馈"]
    ITERATE["15 迭代<br/>决定下一版 · 增加回归"]

    GOAL --> AI --> IDEA --> SPEC --> STACK
    STACK --> UX & ARCH
    UX & ARCH --> INIT --> DEV --> REVIEW
    REVIEW --> TEST & SAFE
    TEST & SAFE --> READY
    READY -->|否| FIX --> DEV
    READY -->|仅预览| PREVIEW
    READY -->|需要产物| PACK
    PACK -->|交付文件| ZIP
    PACK -->|准备上线| INFRA
    INFRA -->|未获发布授权| WAIT
    INFRA -->|目标和授权齐全| PROD --> VERIFY
    VERIFY -->|失败| RESTORE --> FIX
    VERIFY -->|通过| LIVE --> OPS --> ITERATE
    ITERATE -.->|影响范围变化| SPEC

    classDef ink fill:#17365d,color:#fff,stroke:#17365d
    classDef scope fill:#e6efff,stroke:#5685d6,color:#173d77
    classDef work fill:#eee8ff,stroke:#8863d8,color:#472785
    classDef evidence fill:#fff3d6,stroke:#d6a23c,color:#81540a
    classDef result fill:#def6eb,stroke:#37a77b,color:#125d43
    classDef stop fill:#ffe5e5,stroke:#df6060,color:#972727
    class GOAL,AI ink
    class IDEA,SPEC,STACK,UX,ARCH,OPS,ITERATE scope
    class INIT,DEV,REVIEW,PACK,INFRA,PROD work
    class TEST,SAFE,READY,VERIFY,WAIT evidence
    class PREVIEW,ZIP,LIVE result
    class FIX,RESTORE stop
```
<!-- end:07-vibe-delivery -->

</details>

---

[回到导航](#map) · [安装说明](docs/installation.md) · [行为样例](tests/routing.csv) · [本地检查](docs/verification.md)
