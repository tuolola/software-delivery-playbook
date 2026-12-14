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
