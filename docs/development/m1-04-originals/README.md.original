# DP Discovery Lab 研发进度

本索引于 2026-12-12（Asia/Shanghai）首次创建，工程根目录为 `D:\Projects\dp_discovery_lab`。
代码、阶段报告与测试证据分开追溯；测试命令均在该工程根目录及既有 `.venv` 下执行。

| 阶段 | 阶段状态 | 验收状态与来源 | 文档 |
|---|---|---|---|
| M0 Model Builder | 保留原有实现 | 本阶段没有执行 UI/数据库验收 | 工程根目录 README.md |
| M1.0 AST 基础 | 已有实现 | 历史聊天记录用户提供 4/4、0.17 秒；本阶段未复现该历史快照 | 原专用阶段文档未找到 |
| M1.1 JSON 与校验 | 已有实现 | 历史聊天用户提供 9/9、0.31 秒；本阶段旧回归套件包含相关测试 | 原专用阶段文档未找到 |
| M1.2 LaTeX Printer | 已完成 | 用户提供全项目 16/16、0.22 秒；Work 改动前复核 16/16、0.24 秒 | [M1-02-latex-printer.md](M1-02-latex-printer.md) |
| M1.3 Mathematical DSL Parser | 已完成 | Work 实测 unittest 26/26、0.021 秒；pytest 全项目 42 项及 60 子测试通过、0.28 秒 | [M1-03-math-dsl-parser.md](M1-03-math-dsl-parser.md) |
| M1.4 SymPy Adapter | 计划中 | 未测试 | 尚未创建 |

M1.2 用户证据来自聊天“问候交流”（`6b17b269-6bf8-83ee-b1eb-6b565ffbac05`）及本次明确说明。缓存终端片段截断，0.22 秒按用户提供登记，不表示 Work 测得。
历史 M1.2 文档保留当时“待本地验收”的原始内容，此索引补充最新验收事实。
Work 改动前 0.24 秒运行有 1 条 pytest 缓存写入权限警告；完整回归使用 `-p no:cacheprovider` 后通过，无须修改缓存权限。

M1.3 无新增依赖，保留 Pydantic AST、JSON 接口、M0 与数据库/schema；修复三类 Printer 幂底数括号。具体路径、DSL 语法、限制、首次失败与修复、PowerShell 命令和原始文件备份见阶段报告。

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider
```

全项目验收以 pytest 为准：既有 16 项为 pytest 函数，不会由 unittest discover 收集。后续每阶段同步维护任务、实现说明、功能用法及实测证据。
