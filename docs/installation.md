# 使用与安装

[返回总览](../README.md) · [单项目模板](../templates/project/) · [多项目模板](../templates/monorepo/)

直接阅读和手动复制不需要运行时。以下命令在本仓库根目录执行，安装脚本仅使用 Python 标准库，建议 Python 3.11 或更新版本。可将 `python` 换成环境里的 `python3`。

## 第一次把想法交给 AI

将 [统一入口](../START_HERE.md) 和目标发给 AI。让它读取手册，工作位置选你要做的产品。只有链接时也可以按工作流执行，无需先安装。AI 无法访问链接时可提供解压后的完整目录。单独粘贴一张流程图无法让 AI 读取图中提及的规范。

要在今后的同一项目里直接说需求，用下面的项目级安装。安装器把入口和 `workflows/` 的五份操作指南一起复制到 `.agents/skills/product-delivery/`，不用把整份手册放进产品。安装不复制命令行程序，使用 `next` 等命令时从原手册运行。只复制仓库内的 `skills/product-delivery/` 会缺少统一入口，建议使用安装器。

## 选择安装方式

新目录用[项目生成器](delivery.md)，可以一次创建规则、15 个技能、文档和计划。空的现存目录或已有项目可按需用 `adopt` 创建接续文件，安装规则和技能使用下面的安装器，按需要选择只装技能。仅试预约应用时可直接在手册根运行 `python -B examples/booking/server.py`，不必安装任何规则。

## 先试一个项目

把 `../my-project` 替换成已存在的项目根目录。省略 `--apply` 时只列出计划，遇到不同内容会在写入前停止整批操作。

```sh
python scripts/install.py --project ../my-project
python scripts/install.py --project ../my-project --apply
```

这会将通用规则放到项目根 `AGENTS.md`，将技能放到项目的 `.agents/skills/`。已有项目规则时，保留原文件，改用下方命令。按项目需要手工合并[全局模板](../global/AGENTS.md)里的选择表和项目规则。

```sh
python scripts/install.py --project ../my-project --skills-only --apply
python scripts/install.py --project ../my-project --skill quality-verification --apply
```

`--skill` 可以重复，指定技能时只装所选技能。单独安装总流程不会隐式安装其他技能。需要完整流程时安装整套。项目级内容可能进入项目 Git 变更，提交前检查团队约定。

## 跨项目使用

```sh
python scripts/install.py
python scripts/install.py --apply
```

| 参数 | 作用 |
|---|---|
| 默认或 `--dry-run` | 预览文件和冲突，无写入 |
| `--apply` | 只创建缺少的文件，已有相同文件保持原样 |
| `--skills-only` | 只安装技能，保留规则 |
| `--rules-only` | 只安装规则 |
| `--home PATH` | 在指定的测试主目录演练，忽略已有 CODEX_HOME |
| `--project PATH` | 只针对已有项目，不写入用户级目录 |

用户级规则默认位于 `~/.codex/AGENTS.md`，设置 `CODEX_HOME` 时跟随该目录。用户级技能放到 `~/.agents/skills/`。避免用户级和项目级重复装同名技能。已有 `AGENTS.override.md` 时检查哪一份实际生效。不要在链接或目录联接上安装，改用真实路径。

## 适配已有项目

1. 项目已有入口和文档时直接沿用。模板不随安装自动写入。需要项目结构时从 [templates/project](../templates/project/) 挑选内容，合并到已有说明，避免复制第二份事实。
2. 多项目工作区在根目录使用[路由模板](../templates/monorepo/)。进入具体子项目先读其规则，分开核对仓库、命令和发布副作用。
3. 新建会话，先问“先只查不改，告诉我你将如何验收这个页面”。再试“只调整按钮位置”。检查是否限制作用域。自然语言匹配依赖客户端和模型，必要时明确使用 `$quality-verification` 或直接提供技能文件路径。
4. 可选运行 `python -B scripts/check_discovery.py`。它在临时空白主目录和临时项目调用 App Server 的 `skills/list`，只检查项目级发现，不执行对话，也不证明当前项目内置规则没有冲突。

## 升级与撤回

- 先预览新版本。内容不同的同名文件一律不覆盖，逐项比较差异。保留自定义部分，确认旧入口已不再使用后再手工合并或替换。由版本管理跟踪的项目可在审查过的补丁中处理。
- 需要停用时只移出本次新增且确认未被修改的技能目录。合并过的规则只撤回相应段落。不要删除整个用户技能目录或已有全局文件。打开新会话核对。
- 安装不改 `config.toml`、Git 配置和插件，不创建计划任务，也不会运行[历史检索工具](../tools/insights/README.md)。

官方参考见 [Codex 指令作用域](https://learn.chatgpt.com/docs/agent-configuration/agents-md) 与 [Skills 发现方式](https://learn.chatgpt.com/docs/build-skills)。

## 安装成功却没有按预期选技能

先确认新会话工作目录确实在目标项目中。检查根目录和子目录适用的规则是否相互冲突，实际发现的路径有没有指向另一份同名技能。用 `$product-delivery` 明确点名再试同一个只读请求。显式可用而隐式不稳定时，复查技能描述与触发用例。

已联网或账号能看仓库也不能证明连接器可以读目标资源。用当前会话做一次有权限的最小只读查询，区分工具未加载、账号不符、应用范围不足和资源不存在。不要用扩大所有权限来解决一个仓库的访问问题。
