# 方法与来源

开源方法参考以 GitHub 仓库为单位筛选，门槛为一万 Star。下表是 2026 年 12 月 14 日查阅仓库页时的约数，仓库热度会变化。每条链接可复核具体方法。安装流程不拉取这些仓库，不启用第三方插件或钩子。

| 方法参考 | 约 Star | 采用的思路 |
|---|---:|---|
| [openai/codex](https://github.com/openai/codex) | 138k | [App Server](https://learn.chatgpt.com/docs/app-server) 的可追溯读取与[记忆归并](https://github.com/openai/codex/blob/8b7448bd1489ccff187abb4d59a35809f9fd020d/codex-rs/memories/write/templates/memories/consolidation.md) |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | 323k | [持续学习](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/continuous-learning-v2/SKILL.md)中的行为证据、置信度和作用范围。实际门槛见[本手册的规则](learning.md) |
| [EveryInc/compound-engineering-plugin](https://github.com/EveryInc/compound-engineering-plugin) | 26.5k | [复盘](https://github.com/EveryInc/compound-engineering-plugin/blob/b1c12a3758e9b5c183b6b2f51ce3cdbef73dcbe0/docs/guides/ce-retro.md)和[经验沉淀](https://github.com/EveryInc/compound-engineering-plugin/blob/b1c12a3758e9b5c183b6b2f51ce3cdbef73dcbe0/docs/guides/ce-compound.md)中对成因、证据和下次处理条件的整理 |
| [openai/skills](https://github.com/openai/skills) | 29.6k | [Skill Creator](https://github.com/openai/skills/blob/49f948faa9258a0c61caceaf225e179651397431/skills/.system/skill-creator/SKILL.md) 的触发说明、参考资料分层与结构验证 |

工程、设计、测试与部署案例来自个人实践的去标识归纳。示例指标反映当时环境与检查口径。项目名称、内部地址、原始会话和个人索引未作为示例发布。

指令与技能的使用细节以 [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)、[Skills](https://learn.chatgpt.com/docs/build-skills) 和[技能行为评估](https://developers.openai.com/blog/eval-skills)为参考。托管、解析和包发布的当前操作应查对应服务的官方文档。

## V2 技术候选与验证工具

下列开源仓库按同一日期查阅 GitHub 显示值。技术选型条目是可试的起点。实际演练只用 Python 标准库和 SQLite，界面检查与图形维护另外使用 Playwright、Chromium 和 Mermaid。框架、样例和第三方付费组件需要分别核验，不能借用底座的星数或授权。

| 仓库页 | 约 Star | 在手册中用于 |
|---|---:|---|
| [withastro/astro](https://github.com/withastro/astro) | 64.7k | 静态内容和多页面站点 |
| [vercel/next.js](https://github.com/vercel/next.js) | 144k | 需要服务端的应用与路由 |
| [vuejs/core](https://github.com/vuejs/core) | 55.2k | 后台页面与状态 |
| [vitejs/vite](https://github.com/vitejs/vite) | 84.6k | 前端构建与本地开发 |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | 105k | Python API 与模型服务 |
| [flutter/flutter](https://github.com/flutter/flutter) | 182k | 跨端移动体验 |
| [tauri-apps/tauri](https://github.com/tauri-apps/tauri) | 114k | 桌面壳和平台集成 |
| [microsoft/TypeScript](https://github.com/microsoft/TypeScript) | 112k | 声明、类型检查与 SDK |
| [npm/cli](https://github.com/npm/cli) | 10.3k | 发行包内容及真实消费者安装 |
| [ant-design/ant-design](https://github.com/ant-design/ant-design) | 101k | 密集表单和数据页面 |
| [shadcn-ui/ui](https://github.com/shadcn-ui/ui) | 131k | 可查看组件实现并做业务适配 |
| [tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss) | 99.2k | 主题和工具类样式 |
| [nodejs/node](https://github.com/nodejs/node) | 124k | 既有服务和开发脚本 |
| [python/cpython](https://github.com/python/cpython) | 77.9k | 生成器与受控预约演练 |
| [sqlite/sqlite](https://github.com/sqlite/sqlite) | 11.4k | 单机演练的事务状态 |
| [postgres/postgres](https://github.com/postgres/postgres) | 23.2k | 多用户服务的数据存储候选 |
| [microsoft/playwright](https://github.com/microsoft/playwright) | 102k | 浏览器测试与图源本地渲染 |
| [mermaid-js/mermaid](https://github.com/mermaid-js/mermaid) | 91.4k | 流程图源码与离线 SVG |
| [nginx/nginx](https://github.com/nginx/nginx) | 34.5k | 静态资源和反向代理 |
| [docker/compose](https://github.com/docker/compose) | 39.2k | 多容器服务检查 |
| [cli/cli](https://github.com/cli/cli) | 47.6k | 按提交核对 GitHub 运行 |
| [GoogleChrome/lighthouse](https://github.com/GoogleChrome/lighthouse) | 31.4k | 实验室性能审计 |
| [git/git](https://github.com/git/git) | 64.8k | 提交边界、分支和工作区 |

## 规范补充的依据

- 安全过程参考 [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final)，将准备、保护、开发与响应转成[上线前核查](../skills/security-readiness/SKILL.md)。这不构成合规认证。
- 界面检查依据 [WCAG 2.2 快速参考](https://www.w3.org/WAI/WCAG22/quickref/)，性能指标依据 [Core Web Vitals](https://web.dev/articles/vitals)。自定义的应用内计时另列。
- 演练服务参考 [http.server](https://docs.python.org/3/library/http.server.html) 和 [sqlite3](https://docs.python.org/3/library/sqlite3.html)，限回环测试。没有把演练库和服务当成正式上线方案。
- 域名、托管、流水线和发包指南在具体步骤里附官方资料。价格、套餐和权限随账号、地域、时间变化，不把示例金额写成实际报价。

GitHub Star 门槛适用于选用的开源参考项目。官方标准、产品文档、用户授权的资产以及[原始流程图](diagrams/)中的历史记录分别保留。原图中的历史工具名只说明当时怎么做，不作为新增开源选型依据。详见[从实践提取的条件](field-notes.md)。
