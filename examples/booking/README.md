# 澄土工坊 · 一条能跑通的预约流程

这是虚构工作室的**本机演练**。用户要在手机或电脑上选一个时段，确认、刷新、取消。两个独立访客同时提交最后一个名额时，只允许一人成功。示例使用真实 HTTP、SQLite、浏览器和可独立解压的交付包。没有真实报名、支付、邮件、域名或数据采集。

![预约页桌面截图](../../docs/evidence/booking-desktop.png)

[查看手机布局](../../docs/evidence/booking-mobile.png) · [320 像素窄屏](../../docs/evidence/booking-narrow.png) · [查看确认结果](../../docs/evidence/booking-confirmed.png) · [八条实测记录](../../docs/evidence/booking.csv) · [回退及负载报告](../../docs/evidence/rehearsal.json)

## 两分钟亲自验证

在手册仓库根目录，用 Python 3.11 或更高版本执行。无需安装依赖。

```sh
python -B examples/booking/server.py
```

1. 在同一台机器打开终端输出的 `http://127.0.0.1:端口`。不要把地址改成其他主机名。首次载入显示四个时段，余位为 1、4、0、3。
2. 用 Tab 定位选项、空格勾选周六上午，再用 Tab、回车提交。刷新，仍应看到原预约。
3. 用另一个独立浏览器会话打开同一地址。它看不到首位访客的预约，周六上午已满。同一浏览器的普通新标签会共享会话。
4. 第一位访客取消，另一会话刷新后该时段恢复 1 位。Ctrl+C 正常停止，默认临时库清理。可用 `--db ../studio-demo.sqlite3` 指定单独的演练库保存数据。持久库和浏览器会话有不同寿命，丢失 Cookie 无法找回原单。

已获得六文件 ZIP 时，请先解压到新目录，在该目录执行 `python -B server.py`。通过 [生成器](../../docs/delivery.md) 创建项目时用 `python -B studio/server.py`。

## 从需求到代码

| 承诺 | 如何实现 | 反例和证据 |
|---|---|---|
| R01 能选有余位时段 | [页面](public/index.html)、[布局](public/style.css)、[交互](public/app.js)使用原生单选和焦点控制 | A01 满额不可选，A08 键盘与窄屏可操作 |
| R02 重试不多占，最后一位不超卖 | [数据层](store.py)在同一写事务查原键、已有单与余位 | A03 同键换参拒绝，A04 并发仅一次成功 |
| R03 刷新能找回本人结果 | [传输层](server.py)按当前会话读取，写完再次读取权威状态 | A02 刷新与限单，A05 另一会话不见原单，A07 丢响应后查询 |
| R04 可安全撤回和重约 | 只取消本人指定预约号，旧记录与请求键保留 | A06 旧取消和旧提交不影响重约 |

[需求定义](../../templates/project/docs/product/PRD.md) · [首版边界](../../templates/project/docs/product/MVP.md) · [设计稿说明](../../templates/project/docs/design/CORE_PAGE.md) · [接口与数据](../../templates/project/docs/architecture/CONTRACTS.md) · [验收断言](../../templates/project/docs/product/ACCEPTANCE.md)

## 重跑自动检查

```sh
python -B -m unittest discover -s tests -p "test_booking.py" -v
python -B scripts/rehearse.py --report ../studio-check.json --archive ../studio.zip
python -B scripts/coverage_table.py docs/evidence/booking.csv --complete
```

第二行只写到尚不存在的输出路径，不带参数时只打印结果。第三行检查已保存的验收表，不会重跑浏览器。安装好[可选浏览器依赖](../../docs/verification.md)后用 `node scripts/test-browser.cjs` 单独复测界面。

## 已观察到的结果

2026 年 12 月 14 日在 Windows、Python 3.13.16、SQLite 3.50.4 环境执行。原始构建与重复构建的六文件 ZIP 摘要一致，值见[演练报告](../../docs/evidence/rehearsal.json)。所有结果均来自合成数据。

- **HTTP 回归**　[实测结果](../../docs/evidence/http-tests.txt)来自[测试源码](../../tests/test_booking.py)，调用独立解压的服务。负向对照在一次性副本使库存约束失效，捕获“预期 409、实际 200”和负余位。未改变原版。
- **浏览器**　[实测记录](../../docs/evidence/browser.json)来自[浏览器脚本](../../scripts/test-browser.cjs)，在 1280、820、390、320 四个视口检查溢出，以键盘完成预约并刷新。另一次先让服务真实写入，再阻断响应和第一次读取，恢复后只查询，原单仍在。全满列表用受控响应单独验证。手机布局和窄屏分别保留 390 与 320 像素截图。
- **竞争与小规模读取**　12 人争一位，1 人成功，11 人明确约满。取消后恢复 1 位。1、8、16、1 个工作线程分别读 4、32、64、4 次，错误 0。16 线程的样本 P95 为 17.65 ms。样本短、同机且没有外部依赖，无法据此推断公网容量。
- **故障与恢复**　故障候选 `studio-1-fault` 能接受一笔新预约，静态样式却返回 404。检查发现错误后从原始归档恢复 `studio-1`，保留候选期的新单，重放与取消均符合预期。故障候选没有发布。
- **接续检查**　从全新项目开始，预览核对有 19 项待验证。只把本机 A04 的竞争结果登记进生成项目，缺口变为 18 项。其他证据保存在手册中，没有自动冒充新项目已验收。

## 各阶段交到哪里

01–02 使用假设和明确的演练需求，未开展真实访谈。03–08 选择标准库、完成交互和架构并做同一执行者复核。09–11 完成本机用例、会话隔离与独立打包。12–13 只在临时目录演练替换和回退。14–15 用[合成指标](../../templates/project/docs/operations/METRICS.md)与[下一版条件](../../templates/project/docs/product/ROADMAP.md)说明决策，未采集真实运营数据。16 由需求号、版本、报告和未验证项接续。

**公开运营前还缺什么**　具体日期与关场规则、跨设备身份和找回、管理和删除、生产服务与持久存储、传输保护、容量和灾备、预算、正式域名、实际用户验证。示例按浏览器会话限单，不能识别同一个人。[Python 的 http.server 说明](https://docs.python.org/3/library/http.server.html)也明确提醒其不适用于生产。请勿把演练进程或 SQLite 文件暴露到公网。
