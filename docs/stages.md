# 从想法到上线的 16 个阶段

[流程总图](diagrams/07-vibe-delivery.svg) · [总流程技能](../skills/product-delivery/SKILL.md) · [实际演练](../examples/booking/README.md) · [创建项目与核查](delivery.md)

先定本轮交付终点。面对已有项目，读当前成果后直接去最早缺证的环节。只问问题时以可核实的解释收尾。授权实施时连续做到本轮目标。表中每行给出可以打开的做法、一次具体操作和必须留下的证据。

| 阶段与操作手册 | 本阶段做什么 | 怎样判断可以继续 | 失败退到哪里 |
|---|---|---|---|
| 01 [验证想法](../skills/idea-validation/SKILL.md) | 查真实替代方案，观察一次现行流程，设计低成本反证 | [假设表](../templates/project/docs/product/VALIDATION.md)写明来源、试验、界限和不做的条件 | 用户的主要障碍和设想不同就换问题，不直接扩功能 |
| 02 [产品定义](../skills/product-specification/SKILL.md) | 确定角色、首版、不可发生的结果，写 R 编号和 A 用例 | 每个[首版承诺](../templates/project/docs/product/FEATURES.md)能追到一个会失败的断言 | “提交”与“确认”未区分时回到业务语义 |
| 03 [技术选型](../skills/open-source-fit/references/stack-profiles.md) | 用同一份输入和预算试最难的约束 | 候选与退出条件、目标环境实测、依赖和许可记录 | 不满足硬条件就换方案。未知条件保留待验证 |
| 04 [交互设计](../skills/interface-change-review/references/design-system.md) | 先打磨一页，覆盖空、等待、失败、成功、撤回与双端 | [设计变量](../templates/project/docs/design/CORE_PAGE.md)、组件来源、宽窄屏操作和差异 | 点击、键盘或内容溢出未解决时先别铺到所有页面 |
| 05 [系统架构](../skills/product-delivery/references/architecture.md) | 将入口连到接口、事务、持久化与回读 | [数据契约](../templates/project/docs/architecture/CONTRACTS.md)能解释并发、取消、权限、重试 | 出现双写或没有最终依据时先重定状态归属 |
| 06 [工程初始化](../skills/product-delivery/references/project-bootstrap.md) | 核对目录、运行时、锁、构建依赖、环境和忽略规则 | 在干净目录用文档命令启动，能完成一次真实请求 | 依赖作者缓存时修正安装、资源或脚本 |
| 07 [功能实现](../skills/product-delivery/references/engineering-standards.md) | 先连通一条纵向路径，按变化原因拆模块，补中文 JSDoc | 数据保存后重进仍成立，取消、出错和重复事件结果可见 | 页面假成功或串用旧请求时先修领域和状态 |
| 08 [审查](../skills/product-delivery/references/independent-review.md) | 从原需求重读实际补丁，找反例、越界修改和未清理的旧分支 | 注明自审或独立审查，问题附位置、影响、修复和复测 | 不能证明既有失败时在可比基线复测 |
| 09 [测试验收](../skills/quality-verification/SKILL.md) | 对应每个编号跑必测项，按影响补性能、压力、弱网、视觉和真实供应商验证 | [报告](../templates/verification/report.md)有分母、版本、环境、结果和缺证项 | 失败先复现、修同类问题、定向和相关全量回归 |
| 10 [安全隐私](../skills/security-readiness/SKILL.md) | 分角色查访问、留存、日志、外发、收费和依赖分发 | [资产表](../templates/project/docs/operations/SAFETY.md)有允许与禁止行为的验证结果 | 越权、重复收费或敏感资料暴露时停止分发 |
| 11 [打包](../skills/package-delivery/SKILL.md) | 构建正式包，检查清单，从独立目录安装并使用 | 文件、版本、摘要、声明与一条运行记录 | 缺依赖或内嵌旧资源时修复构建顺序并重打 |
| 12 [基础设施](../skills/release-and-verify/references/hosting-selection.md) | 选择域名、DNS、托管或服务器，核对费用、数据与恢复点 | 目标明确，预发演练了部署、存储和恢复 | 备份未验证、预算不清或权限不足时先做本地准备 |
| 13 [正式发布](../skills/release-and-verify/SKILL.md) | 按明确授权切换，核对提交、构建、运行版本、业务和观察窗口 | [发布记录](../templates/verification/release.md)从外部入口证明目标版本能完成原任务 | 停止扩散，按授权[恢复](../skills/release-and-verify/references/rollback.md)，核对期间的新数据 |
| 14 [运营复盘](../skills/product-operations/SKILL.md) | 按版本核对来源、首次完成、留存、成本和反馈 | [指标表](../templates/project/docs/operations/METRICS.md)有去重、分母、窗口和可行动判断 | 分母漂移、样本不足时先修采集或继续观察 |
| 15 [迭代](../skills/product-delivery/references/change-impact.md) | 选一个问题，核对旧消费者与数据，补失败样本再改 | [路线图](../templates/project/docs/product/ROADMAP.md)标出变化、回退、删留依据和指标复查 | 实际效果退化时恢复可用版本，保留失败证据 |
| 16 [接续与交接](../skills/product-delivery/references/execution-loop.md) | 每轮保留范围、版本、最后证据、未决项和不可重做动作 | 下一会话可从[任务表](../templates/project/docs/context/TASKS.md)找到第一项可验证动作 | 发现状态已变，先查真实版本和回执，禁止重复外部写入 |

## 怎样缩短流程

- **全新想法**　先验证 01、02。需求明确且要求做出来时让研究与可逆原型同步推进，记录待证假设。
- **已有产品的小改动**　从影响分析进入。例如只改弹窗焦点，查 04、07、08、09 与 16。无须重写 PRD 或更换技术栈。
- **正式上线**　检查最初授权、目标环境、预发、恢复、成本和用户任务。自动检查绿了仍要验证线上。正式业务数据、收费和不可逆操作只能在对应授权内进行。
- **跨会话继续**　先查 16，再定位最早的缺口。只有进入生产后才用真实数据核验 14。历史规则不能替代当前指令。

## 与原图的关系

[原 12 阶段图](diagrams/01-lifecycle.svg)保留原始表达。V2 将其中的产品规划分为 01、02，技术规划分为 03、05，设计对应 04。原 04–07 对应 06–09，原 08 展开为安全、打包两项。原 09–12 对应 12–15。16 是新增的持续接续工作。两套编号在同一项目中使用时标明图号，执行表和命令行统一用本页的 16 个编号。
