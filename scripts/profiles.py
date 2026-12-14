"""Project starting points. No package installation or external account operations."""

PROFILES = {
    "site": ("内容官网", "Astro 静态构建或原生 HTML，独立服务处理真实写入",
             "src/pages/ · src/components/ · public/ · tests/",
             "从直达链接打开详情，验证移动端主按钮、404、表单回执和刷新。"),
    "saas": ("多用户服务", "有服务端需求时考虑 Next.js + TypeScript 与 PostgreSQL",
             "src/app/ · src/features/ · src/server/ · db/ · tests/",
             "用两个合成组织验证创建、查看与权限隔离，再验证重复提交。"),
    "admin": ("业务后台", "Vue 3 + Vite + TypeScript，复用现有 API",
              "src/views/ · src/features/ · src/api/ · src/router/ · tests/",
              "筛选后编辑一条数据，翻页、刷新后核对持久结果与无权限状态。"),
    "ai": ("模型应用", "薄客户端 + FastAPI 服务边界，模型供应商经适配器接入",
           "web/ · service/ · providers/ · evals/ · tests/",
           "先用合成输入跑取消和重试，真实模型抽测前确认发送范围和预算。"),
    "mobile": ("移动端", "既有原生栈优先，跨端评估 Flutter",
               "lib/features/ · lib/platform/ · test/ · integration_test/",
               "在目标设备从冷启动走到保存，再切后台、断网恢复并核对数据。"),
    "desktop": ("桌面端", "复用现有 Web 资产时评估 Tauri 及平台打包能力",
                "src/ · src-tauri/ · tests/ · packaging/",
                "从干净环境安装运行，写入用户数据后升级、回退并复查。"),
    "sdk": ("库与 SDK", "按使用者运行时选择，TypeScript 库先验证导出与类型",
            "src/ · examples/ · tests/consumer/ · docs/api/",
            "从打包产物安装到独立消费者，调用公开方法并检查类型与取消。"),
    "oss": ("开源项目", "采用目标用户已有生态，先给出最少依赖的可运行示例",
            "src/ · examples/ · tests/ · docs/ · .github/workflows/",
            "以新用户从发行包运行示例，核对授权、贡献入口和失败排查。"),
    "booking": ("本机预约演练", "Python 3.11+ 标准库 + SQLite，限回环地址和合成数据",
                "studio/public/ · studio/server.py · studio/store.py",
                "执行 python -B studio/server.py，使用打印的地址，预约后刷新、取消，核对余位。")
}
BOOKING = {
    "R01": ("选择有余位的时段", {"A01": "四个时段余位正确，满额不可订", "A08": "窄屏无溢出，键盘可提交"}),
    "R02": ("防重与限额", {"A03": "同键同参返回原单，异参拒绝", "A04": "并发争最后一位恰有一人成功"}),
    "R03": ("查询本次预约", {"A02": "刷新保留，每会话至多一单", "A05": "他人看不到也无法取消",
                       "A07": "回执丢失后先查询，不能重复占位"}),
    "R04": ("安全取消并重约", {"A06": "迟到的取消与原单重放都不改变新单"})
}


def make_plan(profile, idea):
    requirements = BOOKING if profile == "booking" else {"R01": (idea, {"A01": ""})}
    return {
        "version": "studio-1" if profile == "booking" else "draft-1",
        "profile": profile,
        "source": ["studio"] if profile == "booking" else [],
        "requirements": [
            {"id": key, "promise": name,
             "cases": [{"id": code, "assertion": note} for code, note in cases.items()]}
            for key, (name, cases) in requirements.items()
        ]
    }


def kickoff(profile, idea):
    title, stack, structure, first = PROFILES[profile]
    return f"""# {title} · 本轮起点

**原始业务目标**

> {idea}

## 先验证一条路径

{first}

- 技术候选　{stack}。有现成项目约束时先核对实际锁文件和构建方式。
- 预期职责位置　{structure}。遇到第一条行为时再创建对应模块。
- 交付终点　按本轮用户授权确定。创建目录不授予推送、付费或上线权限。
- 追踪入口　[执行计划](docs/context/PLAN.json)保存版本、要核对的源码路径、需求和断言。先补齐非空断言和真实路径，再开始记录证据。
- 接续入口　[项目索引](PROJECT_INDEX.md)与[任务表](docs/context/TASKS.md)。模板示例均非本项目实测。

正式采用候选栈前，用目标产物验证最难的一条依赖。若不成立，在决策记录中写出退回方案。
"""
