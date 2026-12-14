# GitHub Actions 与托管联动

先读 [GitHub 事件说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)与仓库工作流。沿触发事件、分支、标签、路径过滤、任务条件、环境审批、复用流和实际脚本逐层核对。额外检查托管平台直接连接的仓库。

| 时点 | 核对 |
|---|---|
| 推送前 | 是只跑测试、生成开发包、发正式包还是生产部署。有没有同分支并发取消、费用或迁移 |
| 推送后 | 远端引用与本次 SHA 是否一致，匹配仓库、事件、分支、SHA 和运行编号 |
| PR 或合并 | 区分提交头、测试合并提交和最终合并提交。压缩合并后用新 SHA 查发布 |
| 任务结束 | 逐个核对相关任务。等待审批、跳过、取消和失败分别说明。检查外部托管记录 |
| 交付后 | 运行中的版本是否与此次产物一致，实际入口是否完成核心任务 |

无匹配任务时检查过滤、权限与事件类型。失败优先读首个有意义的错误并脱敏。重试前确认是否已部分写入数据或发布包，避免重复发版。

## 按最终提交查证

```sh
git rev-parse HEAD
git ls-remote --heads origin refs/heads/main
gh run list --commit <完整提交号> --json databaseId,headSha,event,status,conclusion,url
gh run view <运行号> --json headSha,status,conclusion,jobs,url
```

尖括号替换成实际值，分支按目标选择。也可通过已获权限的 GitHub 界面或连接器查询。[工作流过滤条件](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)和[运行历史](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history)分别核对。

若文档改动未匹配 `paths` 或被 `paths-ignore` 排除，记录“未触发”与证据。若匿名访问报错，先核对授权、仓库与事件，不把权限错误当成流水线失败。合并队列或压缩合并时分开保存源提交与接收分支最终提交。矩阵中只要必需平台失败，就不能汇报全部通过。
