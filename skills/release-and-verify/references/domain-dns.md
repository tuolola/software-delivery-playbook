# 从购买域名到 HTTPS

1. **购买前**　确认目标注册人、品牌拼写、后缀、在用名称和预算。在 NameSilo 或用户指定的注册商搜索可注册状态，核对首年、续费、转入转出、隐私选项、税费和到期恢复费用。保留候选与年化成本，不在报告粘贴个人联系资料。
2. **下单**　仅在获准的账号、域名、年限和总价内购买。核对自动续费、默认附加服务、联系邮箱验证与到期提醒。付款或身份验证由具备授权的人完成。现有域名通常只需管理解析，先判断是否真的需要转移注册商。
3. **识别权威 DNS**　查当前 NS 与区域记录。若权威服务另有其人，在实际托管区处操作。变更前导出既有记录，保护邮件、验证、子域与 DNSSEC 设置。迁移 NS 时先建齐新区域，核对 DNSSEC 委派状态。
4. **绑定**　先把域名添加到目标站点，按控制台当前指引设置子域 CNAME。根域使用托管方和 DNS 服务双方支持的记录类型。检查旧 A、AAAA、CNAME 冲突，禁止照抄其他项目地址。
5. **切换**　记录旧值、TTL、生效时间和恢复步骤。核对权威响应和多个递归解析结果，检查根域、www、证书覆盖、HTTPS 跳转、路径与查询参数。保留回退窗口，观察无误后恢复正常 TTL。

[NameSilo DNS 管理](https://www.namesilo.com/support/v2/articles/domain-manager/dns-manager) · [Netlify 外部 DNS 指引](https://docs.netlify.com/manage/domains/configure-domains/configure-external-dns/)
