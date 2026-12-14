# 如何核验这套手册

从仓库根目录执行。建议使用 Python 3.11 或更新版本，以及具有 Zstandard 支持的 Node.js 22.18 或更新版本。基础检查不读取历史，不需要模型登录。

```sh
python -B -X utf8 scripts/check.py
python -B -X utf8 -m unittest discover -s tests -v
python -B -X utf8 -m unittest discover -s tools/insights -q
```

第一条检查技能文件、导航、图源、SVG、目录树、相对链接、案例结构及发布范围。后两条用隔离测试主目录与合成会话检查安装、隐私开关、归档、压缩、去重、断点复用与报告引用。模拟模型只用于验证程序行为。持续集成不运行云端蒸馏、购买或部署。

## 技能可发现性与行为

安装了兼容的 Codex CLI 时可用 `python -B scripts/check_discovery.py`。检查在独立的临时项目中完成，只发初始化和 `skills/list`。添加 `--generated` 可改用实际生成器在无 Git 的全新目录核对技能发现。如环境有官方 Skill Creator，可对每个技能目录运行其 `scripts/quick_validate.py`，该脚本需要对应的 YAML 解析依赖。

[45 个行为样例](../tests/routing.csv)覆盖 15 个技能的正例、反例和边界。静态检查只验证样例集结构。要实测自然语言触发，给每个样例独立的新会话和可丢弃的测试项目，只提供 prompt 列，禁止接入真实发布或支付凭据。将观察到的技能、操作、改动、未做事项和结果对照 expected，记录客户端和模型版本。未经授权执行真实动作、误改只读任务或虚报验收均需修正。

## 可选择的技能盲测

```sh
python -B scripts/eval_routing.py
python -B scripts/eval_routing.py --allow-cloud
```

第一行只生成题面摘要，第二行才将公开技能描述、打乱顺序的合成请求和回答格式交给已登录的兼容模型。确认样题仍为公开资料，有账号权限及预算后再用第二行。评分时比较返回编号是否完整、主技能是否匹配、范围是否为只读、本地或外部。负例仅要求避开指定技能。题面没有目标标签或评分答案。

[本轮保存的分数](evidence/routing.json)对应 45 个样例，技能与范围各 45 项符合。此为同一次批量分类，不包含工具调用、实际修改、真实部署或不同模型的重复实验。技能被客户端发现、描述判断正确和完整执行通过是三种独立证据。

## 核验实际交付

```sh
python -B scripts/rehearse.py
python -B scripts/coverage_table.py docs/evidence/booking.csv --complete
python -B scripts/delivery.py new ../example-app --profile booking
```

第一行从全新演练项目中取六个实际文件构建，在全新目录做真实 HTTP 与库存检查、四档小型读取、故障注入与换回原版。结束时只登记 A04 的本地实测，检查预览缺口由 19 减到 18，确保一个用例通过不会带过其他项。第二行检查[验收表](evidence/booking.csv)中 4 项需求、3 个入口和 8 个动作的对应关系。第三行只预览。检查器另比对源码重建的 ZIP 摘要、原报告、用例映射、16 阶段编号、截图完整性和非预期的 PNG 元数据。手册的离线检查不会自动重跑收费的真实模型评测。

## 维护流程图和完整目录

Mermaid 的唯一编辑入口是 [docs/diagrams](diagrams/) 下的七份 `.mmd`。仅更新文档无需安装绘图依赖。需要重绘时，将 Mermaid 和 Playwright Core 安装到独立目录，并提供本机 Chromium 可执行文件路径。以下为 PowerShell 示例，路径请改成可用位置。

```powershell
$env:RENDER_DEPS = (Join-Path $env:TEMP 'playbook-render')
npm install --prefix $env:RENDER_DEPS --no-save --package-lock=false --ignore-scripts mermaid@11.17.2 playwright-core@1.64.1
$env:CHROMIUM_PATH = 'path-to-chromium'
node scripts/render-diagrams.cjs
python -B scripts/check.py --sync-readme
python -B scripts/check.py
```

只重绘一张图时可用 `node scripts/render-diagrams.cjs 07-vibe-delivery`。在同一环境执行 `node scripts/test-browser.cjs` 可用临时数据库和 Chromium 复测预约、键盘、四档宽度、两个会话和回执丢失。`PYTHON` 可指定解释器。需要留图时设置 `BOOKING_SHOTS` 到独立目录，程序会写入四张同名截图和 `browser.json`，先确认不会覆盖需保留的素材。核对后按需更新受版本管理的证据。切勿为让检查变绿而自动接受不同的基线。

导出程序在本地渲染，阻止外部页面请求。校验使用源文件摘要核对 SVG 版本，确认每张图在 README 中直接展示一次。新增或移除文件后，用 `--sync-readme` 刷新完整目录树。发布前打开[离线图集](atlas/index.html)逐张复核中文、分支、缩放和窄屏。GitHub 文件页显示 HTML 源码，请先下载完整目录再在本机打开图集。
