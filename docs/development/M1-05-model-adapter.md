# M1.5 — Model-to-AST Adapter

工程：`D:\Projects\dp_discovery_lab`。日期：2026-12-13（Asia/Shanghai）。
阶段状态：独立、只读、保守适配器完成；完整 Scarf 输入支持部分映射和逐项报告，并非全模型自动翻译完成。

## 阶段计划与完成任务

1. 已核对真实 `core/dp_schema.py` 的 ModelSpec、Component、TimeStructure、Assumption、Constraint、Equation，以及 `make_scarf_example()`。
2. 已读取 `storage/database.py` 的 SQLite schema、`storage/repository.py` 的读取、保存、版本列表和 bundle 导出接口，以及 app.py 的调用方式、core/validator.py 的完整性检查。
3. 已读取 M1 AST、symbols registry、expression.py、validator、DSL/JSON parser、printer、Scarf 示例、SymPy adapter 与研发索引。functions/operators/provenance 三模块为空，本阶段保持原状。
4. 已新增独立 ModelToASTAdapter、结果封装、原始字段快照、逐字段报告与显式依赖来源；不修改 M0、数据库/schema 或既有 M1 API。
5. 已用真实 M0 Scarf factory 和临时 SQLite 的真实 repository 执行集成测试；已运行完整回归、入口与文档示例检查。
6. 已记录实测与限制，更新研发索引并独占备份原索引。

## 实际接口与设计依据

- M0 `ModelSpec.model_id` 是稳定模型标识；project_id、model_version_id 不在 ModelSpec 内。直接 adapt 必须显式提供后两者，不能从模型名称猜测。
- `list_model_versions(project_id)` 返回 model_version_id、model_id、revision、change_summary、validation_status、created_at；`load_model_version(version_id)` 只返回解析后的模型字典。
- `load_latest_model(project_id)` 只返回 JSON，并按项目 revision 排序，不能提供可靠的版本封装。本适配器不调用它，也不自行挑选“最新”版本。
- `load_version` 通过前两个现有公开读取 API 核对版本属于指定项目、payload 的 model_id 与列表一致，保留完整版本行。不新增 SQL、迁移或保存接口。
- M1 `EquationRecord` 只有 model_version_id，缺 project_id/model_id/source_field；因此这些信息存于 ModelAdapterResult 和逐记录 sources。调用方必须保留封装。
- M1 `ExpressionRecord` 已真实存在，包含完整项目/模型/版本、原始文本和假设依赖，直接复用。
- M1 Expr 不包含独立 Relation；约束的关系映射到 EquationRecord，不伪装为数值 ExpressionRecord。

## 文件逐项说明

| 路径（相对工程根目录） | 作用 |
|---|---|
| `math_representation/model_adapter.py` | 新增 ModelToASTAdapter、ModelAdapterResult、FieldReport；M0 校验、组件注册、DSL 映射、显式解释和来源、版本读取 |
| `tests/test_model_adapter.py` | 新增 13 个 unittest 方法，真实 Scarf factory、临时 SQLite repository、异常和来源追踪测试 |
| `docs/development/M1-05-model-adapter.md` | 本阶段计划、接口证据、字段映射、用法、实测结果、限制和交接 |
| `docs/development/README.md` | 增加 M1.5 阶段行和验收说明，保留既有历史结果 |
| `docs/development/m1-05-originals/README.md.original` | 更新前索引的逐字节备份，独占创建 |

持久化新文件使用 CreateNew / 独占创建；发生路径冲突即报错。既有索引先备份，再按明确锚点定向更新。
无新增依赖；复用工程已有 Pydantic。没有网络、LLM、SymPy 导入或新配置项；未安装依赖、清空环境或改动其他工程。

## 映射与报告政策

| M0 字段 | M1 行为 |
|---|---|
| states/actions/disturbances | SymbolSpec role 分别为 state/decision/random；name 保留原 symbol，description/domain 原样保留；domain 未解释时报告 partial |
| 非 DSL 组件符号，如 `D_{t+1}` | 注册独立 ID `m0_disturbances_0`，仅对完整原子进行同时、边界匹配替换；不去掉下标、不把不同时点合并 |
| transition_equation/feasible_action_set | 尝试已有 DSL 关系解析；集合构造和未声明的后继状态明确 unsupported |
| stage_cost/terminal_cost/initial_condition | 尝试 DSL 关系，其后尝试表达式；未知函数、自然语言和 LaTeX 结构明确 unsupported |
| constraints[].expression | 用已有 parser/validator 生成关系 EquationRecord，保留 constraint_id、完整约束元数据 |
| equations[].latex | 仅接受同时符合现有 DSL 的文本；raw_latex 原样保留，保留 equation_id、role/status/derivation_notes；不声称实现通用 LaTeX parser |
| assumptions | AssumptionSpec predicate=`m0_text`，subject_id=model_id；statement 放 description，category/source/original_status/note 放 parameters，逐条报告 partial |
| 假设 status | user_confirmed→assumed、derived→derived、proposed/unknown→pending；只保留声明状态，不解释或证明谓词 |
| objective/time_structure/information_structure | 完整保留在 source_model，明确 partial：无 M1 语义翻译；不从自然语言推断独立同分布或时间条件 |
| schema_version/model_id/name/问题描述/问题类别/open_questions/source_notes | 保留 source_model 并报告 preserved；未知 schema_version 明确拒绝 |
| 未知字段/非法 M0 类型 | M0 校验失败，返回 unsupported 和字段错误，source_model 仍保留输入 |
| 缺字段/缺稳定 ID/重复组件或假设 | 报告 partial/unsupported；拒绝使用校验过程生成的缺失模型、方程、约束、假设 ID；不生成虚假来源 |

结果包含 schema_version=`1.0`、带 UTC 时区的 created_at、上下文 ID、registry、equations、expressions、source_model、source_version、sources、reports。
report 有 source_field、status、reason、record_ids；status 为 mapped/preserved/partial/unsupported。整体没有有效映射时 unsupported，有部分语义未处理时 partial。
原始 JSON 整体快照保留所有未解释字段。成功记录另存来源字段、上下文、原项目记录、输入 DSL、解释方式和 assumption_ids。

### 显式声明、解释与假设依赖

构造器可传补充 SymbolTable、aliases（原子→已注册符号 ID）、formula_bindings（来源字段→DSL）和 assumption_dependencies（来源字段→假设 ID 列表）。
路径如 `stage_cost`、`constraints[0].expression`、`equations[0].latex`，拼错的路径会抛 ValueError，未知依赖报告 unsupported，未知 alias target 抛 ValueError。
formula_bindings 的内容是调用方解释，不证明与原公式等价；对应报告始终 partial，sources.interpretation=`caller_dsl`，原始公式保留。
调用配置和补充 registry 一并快照；输入模型与调用方 registry 均不被修改。
M0 没有公式到假设的依赖边，因此不自动把所有假设贴到每条公式；只保留显式提供且能找到的 ID。未提供依赖时 assumption_ids 为空，不表示公式无任何数学前提。
自然语言的凸性、iid、正性不被提升为机器推理结论，m0_text 不应供后续证明器当成已解析谓词。

## 功能用法与 PowerShell 示例

以下使用真实 M0 Scarf factory；demo-project/demo-version 是内存演示标签，不冒充数据库中的真实标识。
实际库读取使用已知真实项目/版本调用 `ModelToASTAdapter().load_version(project_id, model_version_id)`；只查询现有库，不初始化。

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
$env:PYTHONDONTWRITEBYTECODE = '1'
@'
from core.dp_schema import make_scarf_example
from math_representation.model_adapter import ModelToASTAdapter
from math_representation.symbols import SymbolTable, SymbolSpec, FunctionSpec

model = make_scarf_example()
result = ModelToASTAdapter().adapt(model, project_id="demo-project", model_version_id="demo-version")
print(result.status, len(result.registry.symbols), len(result.registry.assumptions),
      len(result.equations), len(result.expressions))
registry = SymbolTable(
    symbols=[SymbolSpec(symbol_id=s, name=s, role="parameter", domain="") for s in ("K", "c", "next_x")],
    functions=[FunctionSpec(function_id="L", name="L", argument_symbol_ids=["y_t"])])
adapter = ModelToASTAdapter(
    registry, aliases={"x_{t+1}": "next_x"},
    formula_bindings={"stage_cost": "K*indicator(y_t>x_t)+c*(y_t-x_t)+L(y_t)"},
    assumption_dependencies={"stage_cost": [model.assumptions[-1].assumption_id]})
enriched = adapter.adapt(model, project_id="demo-project", model_version_id="demo-version")
print(enriched.status, len(enriched.equations), len(enriched.expressions))
print(enriched.expressions[0].raw_text == model.stage_cost)
print(enriched.sources["expression:stage_cost"]["interpretation"])
'@ | .\.venv\Scripts\python.exe -
```

本次实际输出：`partial 3 5 1 0`、`partial 2 1`、`True`、`caller_dsl`。
next_x 的参数角色是本例调用方的显式声明；应用中应根据已核对的时间/状态语义声明 role/domain，适配器不会自行推断后继状态。
读取 reports 检查所有未支持字段；序列化用 `result.model_dump_json()`，恢复用 `ModelAdapterResult.model_validate_json(text)`。
如需写文件，请采用 `Path(...).open('x', encoding='utf-8')` 独占创建，保存整个封装。

## 测试命令与本次实际结果

环境：Windows PowerShell，工程既有 `.venv`，Python 3.12.9、pytest 9.2.0；2026-12-13 执行。

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider
.\.venv\Scripts\python.exe -m math_representation.model_adapter
.\.venv\Scripts\python.exe -m math_representation.parser
.\.venv\Scripts\python.exe -m math_representation.sympy_adapter
.\.venv\Scripts\python.exe -m streamlit --version
.\.venv\Scripts\streamlit.exe --version
```

| 检查 | 本次观察 |
|---|---|
| 首轮 unittest | 59 tests，0.882s，1 error；临时目录访问限制导致 SQLite fixture 无法打开，非断言失败 |
| 使用有临时目录访问权限的环境重跑 | 59 tests，1.408s，OK |
| 增加缺失嵌套 ID / schema 防护后的最终 unittest | **60 tests，1.318s，OK，退出码 0** |
| 最终完整 pytest | **76 passed，118 subtests passed，2.06s，退出码 0** |
| Model adapter、Parser、SymPy 模块入口 | 分别核对退出码均为 0；adapter 只打印 API 提示，不声称实现转换 CLI |
| Streamlit 模块与控制台入口 | 两者均输出 1.68.0，退出码 0；没有启动会初始化真实数据库的 UI |
| 上述内存使用示例 | 输出与本报告记录一致，退出码 0 |

unittest 不收集既有 16 个 pytest 函数，全项目验收以完整 pytest 为准。新增 13 个 unittest 方法全部执行，无跳过。
所有测试离线；SQLite 测试以 patch DB_PATH 指向独立 TemporaryDirectory，调用真实 init_db/create_project/save_model_version/list_model_versions/load_model_version。
覆盖完整 Scarf、显式补充声明、缺字段、未知表达式、未知 schema、缺 ID、重复组件、自然语言假设、不支持约束、原始 LaTeX/状态/来源、JSON 往返、两版 revision 和项目归属。
读取前后临时库字节相同；错误项目、缺失版本、版本/payload model_id 不一致明确拒绝。未打开或修改实际 data/dp_lab.sqlite3。

## 限制与交接

完整 Scarf M0 模板缺少可供 DSL 直接使用的 K/c/L/V 声明，含带花括号时点、自然语言、集合构造和 Bellman LaTeX；默认结果是 partial，只有原有非负订货约束直接映射。
特别是原公式 `min` 涉及最小值达到性，而已有 M1 只有 Infimum；不把 min 自动替换为 inf，也不导入 Scarf 示例 AST 冒充原公式映射。
不自动识别自然语言数学、LaTeX、可行集合、时序、信息约束、分布或函数性质；domain 仅为原始文本，不转成已验证约束。
补充 registry 是受信任的调用方声明；adapter 不负责证明其 role/domain/函数签名。M0 本身不能表达依赖图，调用方需显式提供依赖。
没有 M0 UI 接入、生产数据库验收、模型保存或 UI 操作验收；没有改动 schema、既有 AST、parser/printer/validator/SymPy API。
后续先在 UI 展示 reports 和完整原始来源，保存 ModelAdapterResult 全封装；再单独设计结构化参数/函数/时间/集合及 Min 节点或达到性证据。
对 partial/unsupported 不应直接启动自动推理。M1.4 SymPy 仍按其原有白名单拒绝特殊算子；本阶段没有扩大其能力。
