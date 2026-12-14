# 如何核验这套手册

从仓库根目录执行。建议使用 Python 3.11 或更新版本，以及具有 Zstandard 支持的 Node.js 22.18 或更新版本。基础检查不读取历史，不需要模型登录。

```sh
python -B -X utf8 scripts/check.py
python -B -X utf8 -m unittest discover -s tests -v
python -B -X utf8 -m unittest discover -s tools/insights -q
```

第一条检查技能文件、导航、图源、SVG、目录树、相对链接、案例结构及发布范围。后两条用隔离测试主目录与合成会话检查安装、隐私开关、归档、压缩、去重、断点复用与报告引用。模拟模型只用于验证程序行为。持续集成不运行云端蒸馏、购买或部署。

## 技能可发现性与行为

安装了兼容的 Codex CLI 时可用 `python -B scripts/check_discovery.py`。检查在独立的临时项目中完成，只发初始化和 `skills/list`。如环境有官方 Skill Creator，可对每个技能目录运行其 `scripts/quick_validate.py`，该脚本需要对应的 YAML 解析依赖。

[33 个行为样例](../tests/routing.csv)覆盖 11 个技能的正例、反例和边界。静态检查只验证样例集结构。要实测自然语言触发，给每个样例独立的新会话和可丢弃的测试项目，只提供 prompt 列，禁止接入真实发布或支付凭据。将观察到的技能、操作、改动、未做事项和结果对照 expected，记录客户端和模型版本。未经授权执行真实动作、误改只读任务或虚报验收均需修正。

## 维护流程图和完整目录

Mermaid 的唯一编辑入口是 [docs/diagrams](diagrams/) 下的六份 `.mmd`。仅更新文档无需安装绘图依赖。需要重绘时，将 Mermaid 和 Playwright Core 安装到独立目录，并提供本机 Chromium 可执行文件路径。以下为 PowerShell 示例，路径请改成可用位置。

```powershell
$env:RENDER_DEPS = (Join-Path $env:TEMP 'playbook-render')
npm install --prefix $env:RENDER_DEPS --no-save --package-lock=false --ignore-scripts mermaid@11.17.2 playwright-core@1.64.1
$env:CHROMIUM_PATH = 'path-to-chromium'
node scripts/render-diagrams.cjs
python -B scripts/check.py --sync-readme
python -B scripts/check.py
```

导出程序在本地渲染，阻止外部页面请求。校验使用源文件摘要检查 SVG 版本，并比对 README 内嵌 Mermaid 与目录树。新增或移除文件后只需重建 README 的自动区块。发布前打开[离线图集](atlas/index.html)逐张复核中文、分支、缩放和窄屏。GitHub 文件页显示 HTML 源码，请先下载完整目录再在本机打开图集。
