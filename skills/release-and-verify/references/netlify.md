# GitHub 到 Netlify

1. 判断目标是静态导出还是依赖特定运行时。读仓库配置、锁文件和框架适配器。跑一次干净生产构建，确认真实发布目录含入口与资源。
2. 在获准的团队中连接正确仓库，核对生产分支、基础目录、包目录、构建命令、发布目录和环境上下文。多项目仓库必须验证相对路径的计算基准。分别管理预览与生产的变量。
3. 优先看预览地址，逐个验证首页、深链接直达和刷新、图片字体、404、表单和外部资源。单页应用需要回退时防止把缺失静态文件、函数或 API 错误返回成页面成功。
4. 生产动作获准后按项目路径发布。核对提交、部署记录及实际被提供的版本。绑定域名前先用平台域名验证业务，再配置权威 DNS 和 HTTPS。
5. 从公网重测主域、别名跳转、证书、缓存和一条核心路径。保留上一可用部署标识。必要时核对是否自动重新发布更新，避免恢复后被下一次构建覆盖。

构建设置以[官方构建配置](https://docs.netlify.com/build/configure-builds/overview/)及目标项目为准。域名按[外部 DNS](https://docs.netlify.com/manage/domains/configure-domains/configure-external-dns/)的当前提示配置。

## 最小配置例子

仓库内 `apps/site/package.json` 自带 `build`，从该目录执行 `npm run build` 后得到 `apps/site/dist/index.html`。在仓库根的 `netlify.toml` 可用如下配置。发布目录相对构建基础目录，避免重复写两遍 `apps/site`。根锁文件工作区若要求从根执行，应改用仓库本身的工作区命令和真实输出路径。[文件配置](https://docs.netlify.com/build/configure-builds/file-based-configuration/)

```toml
[build]
  base = "apps/site"
  command = "npm run build"
  publish = "dist"
```

1. 在正确团队选择导入已有 Git 项目，选择 GitHub 组织和仓库。找不到仓库时分别查登录账号、组织成员资格与 GitHub App 允许访问的仓库。不要给所有仓库扩大权限。
2. 核对生产分支和首次部署是否会公开。需预览时核对项目的 [Deploy Previews](https://docs.netlify.com/deploy/deploy-types/deploy-previews/) 是否启用。预览使用合成数据，检查构建日志中的提交、实际发布目录、入口、资源和一个不存在的路径。
3. 平台域名可用后，再按[自有域名流程](domain-dns.md)添加别名并检查 [HTTPS](https://docs.netlify.com/manage/domains/secure-domains-with-https/https-ssl/)。若 HTML 正常但接口返回网页，检查 SPA 回退是否吞掉 API。若图片或模型丢失，核对文件是否真的在发布目录或可访问的存储中。

本机预约演练依赖 Python 进程和 SQLite。只把其 public 目录发到静态托管会缺失 API，必须先替换为适合目标环境的服务。
