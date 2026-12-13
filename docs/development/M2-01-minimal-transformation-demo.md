# M2.1 有限前向差分与 Scarf 演示

2026-12-13（Asia/Shanghai），工程 `D:\Projects\dp_discovery_lab`。

## 完成范围

核对了 M0 的 ModelSpec 与版本读写接口，并复用了 M1 的 Difference、ExpressionRecord、SymbolTable、DSL/JSON、校验器、LaTeX 打印器和 Scarf 辅助方程 E02。变更由新增 M2 模块、测试、实验记录及研发文档组成，现有 M0/M1 API 与 SQLite schema 保持兼容。CLI 直接读取 M1 示例，数据库文件的 SHA-256 在本阶段前后相同。

## 算子、平移与展开

对固定正步长 \(h\)，令 \(f_j=f(y+jh)\)。展开使用精确整数二项式系数，算子式和展开式均为现有 M1 AST。

| 阶数 | 算子式 | 展开式 |
|---|---|---|
| 1 | \(\Delta_h f(y)\) | \(f_1-f_0\) |
| 2 | \(\Delta_h^2 f(y)\) | \(f_2-2f_1+f_0\) |
| 3 | \(\Delta_h^3 f(y)\) | \(f_3-3f_2+3f_1-f_0\) |

Scarf 演示把 E02 的右端 \(cy+L(y)+\alpha\mathbb E_{D\sim\mu_D}[V_{n-1}(y-D)]\) 代入各 \(f_j\)。二阶和三阶的展开也保留各个完整平移项，便于核对系数和来源。展开属于差分算子展开，普通代数化简和展开仍可独立使用 M1.4 的 SymPy API。

平移只替换指定变量的自由出现位置，支持标量运算、注册函数实参、指示函数的关系及期望被积式。期望内的随机变量属于绑定量。若引入的自由符号会被该绑定捕获，或输入包含嵌套差分、求导、积分或下确界等未支持的算子，抛出 `TransformationError`。输出 AST 使用新的节点标识。

每阶展开保留 \(k+1\) 个独立期望及其 \(D,\mu_D\) 标识。记录逐阶列出适用条件。

- \(G_n\) 的各个采样点在原定义域中且取值有限。
- 注册参数作为步长时，\(h\) 有限、为正，并在所有平移中固定。
- \(\mu_D\) 对平移的变量 \(y\) 固定，且每个平移点的被积式在该测度下可积。

这些条件随结果保存，供调用方核对。M1 的 A03、A05、A06 作为原方程已声明的假设随来源保存。生成表达式不需要合并期望，也不产生凸性或 K-convex 性质的证明。

## 接口与实验记录

| 接口 | 用法 |
|---|---|
| `shift_expression(expression, variable_id, offset, registry)` | 对现有 AST 做一次自由变量替换 |
| `ForwardDifference(variable_id, step, order).apply(expression, registry)` | 步长支持正的有限数值或与差分变量不同的注册参数，返回双形式 AST 和必要条件 |
| `expand_difference(difference, registry)` | 直接展开 M1 的 Difference AST，包含由 DSL 的 `diff(...)` 产生的节点 |
| `run_experiment(source, registry, transformations, source_reference=...)` | 对同一 M1 ExpressionRecord 运行一个或多个变换，收集结果和来源 |
| `save_experiment(experiment, destination)` | 独占创建 UTF-8 JSON，目标文件已存在时抛出 FileExistsError |

`Transformation.apply(expression, registry) -> TransformationResult` 是扩展接口。后续微分、积分或 Fourier 变换可复用实验记录和保存接口，并根据其数学语义提供对应表示和适用条件。

实验记录版本为 `1.0`，含 UTC 时间、实验 ID、来源引用、原方程与原表达式、符号表快照及结果列表。每阶保存阶数、变量、步长、AST、LaTeX 和必要条件。来源链从原表达式指向算子式，再指向展开式，三者保留项目、模型、版本及假设 ID。可用 `MathExperiment.model_validate_json(...)` 重新读取。

演示版本标识 `scarf-ast-fixture-v1` 对应 M1 示例 E02。针对已保存的研究模型运行时，传入携带实际项目、模型、版本标识和假设依赖的 ExpressionRecord。

## PowerShell 复现

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m math_representation.transformation_demo
$singleOrderPath = Join-Path $PWD ("scarf-order-2-{0}.json" -f [guid]::NewGuid())
.\.venv\Scripts\python.exe -m math_representation.transformation_demo --order 2 --output $singleOrderPath
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider
```

CLI 默认显示一至三阶，并以唯一文件名保存 JSON。`--order` 可限定一阶、二阶或三阶，`--output` 可指定新文件路径。本次实际保存的三阶内完整实验见 [m2-01-scarf-forward-differences.json](../../experiments/m2-01-scarf-forward-differences.json)。

## 实际测试

环境为 Windows PowerShell、现有 `.venv`、Python 3.12.9、pytest 9.2.0。运行时间为各测试工具报告的结果。

| 检查 | 实测结果 |
|---|---|
| 改动前完整 pytest | 76 项及 118 个子测试通过，2.65 秒 |
| M2 单独 unittest | 10 项通过，0.489 秒 |
| 最终完整 unittest | 70 项通过，2.489 秒 |
| 最终完整 pytest | **86 项及 134 个子测试通过，3.72 秒** |
| CLI | 打印 3 组算子式、展开式和适用条件，生成实验 JSON，退出码 0 |
| 单阶 CLI 与 JSON 回读 | `--order 2` 输出一组结果。完整实验回读得到 1、2、3 阶及 2、3、4 个独立期望 |
| 现有 Streamlit 模块与控制台入口 | 两条 `--version` 命令均成功，版本 1.68.0 |

测试用三次多项式和两点离散需求逐阶核对精确结果，另覆盖绑定变量、符号捕获、步长和阶数拒绝、原 AST 保留、现有 validator 校验、模型版本与来源追踪、JSON 往返及文件碰撞。CLI 测试通过子进程执行真实模块入口。

## 文件

| 路径（相对工程根目录） | 内容 |
|---|---|
| `math_representation/transformations.py` | 平移、前向差分、展开与变换接口 |
| `math_representation/experiments.py` | 实验记录、来源链、显示形式与独占保存 |
| `math_representation/transformation_demo.py` | Scarf CLI |
| `tests/test_transformations.py` | 10 项新增自动化测试 |
| `experiments/m2-01-scarf-forward-differences.json` | 本次 CLI 生成的实验记录 |
| `docs/development/M2-01-minimal-transformation-demo.md` | 阶段说明和验收记录 |
| `docs/development/README.md` | 新增 M2.1 阶段及实测记录 |
| `docs/development/m2-01-originals/README.md.original` | 研发索引更新前的逐字节备份 |
