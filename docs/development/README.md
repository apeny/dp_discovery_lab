# DP Discovery Lab 研发进度

本索引于 2026-12-12（Asia/Shanghai）首次创建，工程根目录为 `D:\Projects\dp_discovery_lab`。
代码、阶段报告与测试证据分开追溯；测试命令均在该工程根目录及既有 `.venv` 下执行。

| 阶段 | 阶段状态 | 验收状态与来源 | 文档 |
|---|---|---|---|
| M0 Model Builder | 保留原有实现 | 本阶段没有执行 UI/数据库验收 | 工程根目录 README.md |
| M1.0 AST 基础 | 已有实现 | 历史聊天记录用户提供 4/4、0.17 秒；本阶段未复现该历史快照 | 原专用阶段文档未找到 |
| M1.1 JSON 与校验 | 已有实现 | 历史聊天用户提供 9/9、0.31 秒；本阶段旧回归套件包含相关测试 | 原专用阶段文档未找到 |
| M1.2 LaTeX Printer | 已完成 | 用户提供全项目 16/16、0.22 秒；Work 改动前复核 16/16、0.24 秒 | [M1-02-latex-printer.md](M1-02-latex-printer.md) |
| M1.3 Mathematical DSL Parser | 已完成 | 用户提供历史最终 pytest：42 项及 60 子测试通过、0.28 秒；当时报告记载 unittest 26/26、0.021 秒 | [M1-03-math-dsl-parser.md](M1-03-math-dsl-parser.md) |
| M1.4 SymPy Adapter | 保守代数适配已完成 | 本次实测 unittest 47 项、0.528 秒；完整 pytest 63 项及 112 子测试通过、1.22 秒 | [M1-04-sympy-adapter.md](M1-04-sympy-adapter.md) |
| M1.5 Model-to-AST Adapter | 保守只读适配完成；完整 Scarf 返回 partial | 本次实测 unittest 60 项、1.318 秒；完整 pytest 76 项及 118 子测试通过、2.06 秒 | [M1-05-model-adapter.md](M1-05-model-adapter.md) |
| M2.1 最小数学变换 | 一至三阶前向差分、Scarf CLI 与实验 JSON 已完成 | 本次实测 unittest 70 项通过、2.489 秒，完整 pytest 86 项及 134 个子测试通过、3.72 秒 | [M2-01-minimal-transformation-demo.md](M2-01-minimal-transformation-demo.md) |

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

M1.4 新增独立 `SympyAdapter` 和 21 个 unittest 方法，支持精确代数双向转换、化简、展开、因式分解及一至三阶代数求导。
特殊算子（包括 Scarf 期望）明确拒绝；等价只在受限代数差精确化简为零时返回 equal，其余 unknown/unsupported。
完整注册表、定义域和假设元数据与来源链随结果保留；不推断凸性或随机恒等式。SymPy 1.14.0 为延迟加载的可选依赖，见 `requirements-sympy.txt`。
本次改动前复核为 42 项及 60 子测试通过、0.31 秒；用户提供 M1.3 的 0.28 秒与本次测量分别登记。
M0、数据库/schema 与既有 M1 API 未由本阶段修改；用户自行清空的 functions/operators/provenance 三模块保留原状。
阶段报告含显式映射、PowerShell 示例、首次失败与修复、限制和交接；本索引更新前备份见 `m1-04-originals/README.md.original`。

M1.5 依据真实 M0 ModelSpec、版本列表及版本读取接口，新增独立 ModelToASTAdapter。
复用现有 SymbolTable、EquationRecord、ExpressionRecord 和 AssumptionSpec；保留完整原始字段、项目/模型/版本、原始公式/LaTeX、来源字段与显式假设依赖。
完整 Scarf factory 及真实 repository 临时 SQLite 集成测试覆盖缺字段、未知表达式、两版本来源和不支持项。
未解释的自然语言假设、定义域、集合与 LaTeX 明确报告 partial/unsupported；不把 Bellman min 自动改为 inf。
M0、数据库/schema、既有 M1 API 未修改，未接入 UI。最终模块/控制台入口与文档示例均实际执行；首轮临时目录权限失败及后续通过结果见阶段报告。
索引更新前备份为 `m1-05-originals/README.md.original`；测试结果为 2026-12-13 本次实测，不代替此前历史证据。

M2.1 复用 M1 Scarf 辅助方程 E02，实现 AST 平移与一至三阶有限前向差分。每阶保存算子式、展开式、来源、版本和适用条件。
CLI 的完整输出记录在 [Scarf 差分实验 JSON](../../experiments/m2-01-scarf-forward-differences.json)。展开保留各平移点的独立期望。
本阶段验收于 2026-12-13 执行，复现命令和测试覆盖见阶段报告。索引原文见 [本次备份](m2-01-originals/README.md.original)。
