---
name: release-and-verify
description: 用于比较托管方式、规划或配置域名、DNS、服务器与 Netlify，发布站点、服务、SDK 或应用，核验实际线上版本、回滚与收尾。仅做本地构建、只提交代码或只问 Git 状态时不触发发布。
---

# 发布与验收

先确定用户要的是选型说明、采购准备、环境配置、预览、生产发布还是恢复。只读任务只核对现状和步骤。确认目标账户、项目、环境、分支、版本、费用与用户已授权的操作。缺少生产权限时先完成本地准备和可行的预检。

## 先看实际触发路径

查项目运行手册、脚本、托管集成、发布分支与标签、环境变量名和发布记录。推送前确认是否自动部署、自动发包或运行数据迁移。若只授权推送且目标会引发未授权的其他动作，保留本地提交并明确副作用。已授权并自动触发的步骤只跟踪一次。

## 按交付物选择

| 场景 | 读取材料 | 复验对象 |
|---|---|---|
| 托管方式尚未确定 | [选择托管](references/hosting-selection.md) | 运行需求、续费、运维与迁出 |
| 域名或服务器 | [注册与解析](references/domain-dns.md)、[服务器采购](references/vps-purchase.md) | 所有权、权威解析、证书、资源和账单 |
| Git 驱动的静态站 | [Netlify](references/netlify.md) | 网站构建、发布目录、预览与生产 URL |
| 自管静态站与对象存储 | [Nginx 静态交付](references/nginx-static.md) | 资源、回退、缓存、深链接、旧版保留 |
| 后端、Node 服务或镜像 | [服务发布](references/docker-service.md) | 运行版本、健康、业务访问和日志 |
| 有存量数据 | [迁移](references/database-migration.md) | 备份可恢复、版本兼容、账实一致 |
| 依赖流水线 | [GitHub Actions](references/github-actions.md) | 事件、最终提交、实际执行与产物 |
| 包、Release 或应用 | [版本分发](references/npm-release.md) | 最终渠道下载、安装、签名、首次启动 |
| 上线与异常 | [线上验收](references/production-verification.md)、[恢复](references/rollback.md) | 原始任务、恢复目标和观察窗口 |
| 面向公众推广 | [搜索与运营](references/seo-launch.md) | 收录条件、反馈入口与使用成本 |

## 交付顺序

1. 用 `quality-verification` 核对关键用例，用 `package-delivery` 核实实际产物。记录上个可用版本、配置和恢复可行性。
2. 先在预览或预发验证。明确生产变更窗口、停止条件、是否影响真实数据与资金。必要时用 `git-publish-checked` 处理已授权的提交推送。
3. 按批准路径发布一次。比较目标提交、构建标识、发布任务、正在服务的版本。产物与环境一一对应。
4. 在目标入口重走原始用户任务。异常时冻结扩散、保留证据并按授权恢复。回滚后验证旧版和写入一致性。
5. 报告每个目标的阶段、可访问入口、版本、结果、观察时长、失败和未验证项。监控、公告和清理范围以本次任务为准。
