# M1.4 — SymPy Adapter

- 工程：`D:\Projects\dp_discovery_lab`；日期：2026-12-12（Asia/Shanghai）。
- 状态：保守代数适配器完成，离线回归通过；未接入 M0 UI。
- 证据来源：用户提供的 M1.3 历史结果与本次执行结果分别登记。

## 1. 阶段计划与完成情况

先检查 M1 AST、DSL/JSON Parser、Printer、SymbolTable、Validator、Scarf 示例和研发记录；
新增独立适配器、显式双向白名单、代数操作、一至三阶求导、保守等价判断和来源记录，
最后执行 unittest、pytest、模块及控制台入口检查。本阶段上述工作已完成。

检查时 `functions.py`、`operators.py`、`provenance.py` 含应用初始化代码；随后用户明确告知已清空这些文件，
复核三个文件均为 0 字节。此清空属于用户改动，本阶段未编辑这些文件，适配器也不导入它们。
因此来源记录以新模块结果封装实现，不依赖尚未实现的 ExpressionRecord 或 Provenance 类。

## 2. 文件逐项说明

| 路径（相对工程根目录） | 变更及作用 |
|---|---|
| `math_representation/sympy_adapter.py` | 新增可选依赖加载、双向转换、操作、错误类型、结果封装、来源与元数据 |
| `tests/test_sympy_adapter.py` | 新增 21 个 unittest 方法；覆盖往返、精确数、函数、域、来源、代数、导数、拒绝路径、等价边界 |
| `requirements-sympy.txt` | 新增独立可选依赖清单，固定 SymPy 1.14.0 |
| `docs/development/M1-04-sympy-adapter.md` | 本报告：计划、实现、证据、限制与交接 |
| `docs/development/README.md` | 定向更新阶段状态并区分历史与本次证据 |
| `docs/development/m1-04-originals/README.md.original` | 索引修改前逐字节备份，独占创建 |

新文件使用独占创建，路径存在即报错；既有索引先备份再定向补丁更新。
一次使用整文件写回修改新增源码的脚本被自动审查拒绝（原因：静默覆盖）；该脚本未执行，改用明确的局部补丁完成修复。
原有 AST、DSL/JSON API、Printer、SymbolTable、Validator、基础 requirements.txt、app/core/agent/storage 和数据库/schema 均未由本阶段修改。
Git 最终状态中的三个清空模块是用户修改，不能计入适配器实现。

## 3. 显式支持映射

| M1 AST | SymPy | 反向行为 |
|---|---|---|
| Number | 精确 Integer/Rational | 返回 Number；小数/科学计数经白名单和 Fraction 转精确有理数 |
| SymbolRef | 带有限域假设的 Symbol，以注册 ID 对应 | 必须 ID 和假设一致，禁止凭显示名称接纳陌生符号 |
| Add | Add，构造时 evaluate=False | Add |
| Sub | Add(left, Mul(-1,right)) | 规范化 Add/Mul，不恢复 Sub 语法 |
| Mul | Mul，构造时 evaluate=False | Mul |
| Pow | Pow，构造时 evaluate=False | Pow；后续操作生成非白名单对象时拒绝 |
| Neg | Mul(-1,expression) | 规范化 Mul，不恢复 Neg 语法 |
| 注册 FunctionCall | 带内部前缀的未解释 Function | 只接纳适配器所生成的注册函数对象及正确参数个数 |

函数仅为普通、不透明函数；例如注册 `L` 不会绑定某个 Python 实现。
没有注册函数到 sin/exp/log 的自动识别，也不调用用户代码。
Infinity、Expectation、Infimum、Indicator、Difference、Integral、Derivative、Relation、EquationRecord 均明确拒绝；
拒绝整个输入，不尝试部分化简，也不把期望当成随机变量的普通函数。原输入不被修改。
反向同样拒绝浮点 Float、常数 pi/I、无穷/NaN、矩阵、未知函数、积分及未求值导数等。
反向仅支持受信任的进程内 SymPy 对象；字符串、Python int 和任意不支持对象不会被自动解析。

## 4. API 与来源记录

公开导入位置：`math_representation.sympy_adapter`，没有修改原模块导出。

- `SympyAdapter(registry)`：深拷贝 SymbolTable，不随调用方后续修改而改变。
- `to_sympy(ast_or_result) -> SympyConversion`：`.expression` 为 SymPy 表达式，`.metadata` 为可 JSON 序列化来源。
- `from_sympy(conversion_or_expression) -> AdapterResult`：`.ast` 为已通过既有 Validator 的 AST；`.metadata` 保留上下文。
- `simplify(ast_or_result)`、`expand(ast_or_result)`、`factor(ast_or_result)`：返回 AdapterResult。
- `differentiate(ast_or_result, variable_id, order=1)`：只允许严格整数 1、2、3；未知变量拒绝。
  未解释函数没有已声明可微性，出现函数调用时保守拒绝求导。生成 log 等不支持结果也拒绝。
- `equivalent(left, right) -> EquivalenceResult`：`.status` 为 `equal` / `unknown` / `unsupported`，`.reason` 解释原因。
- `UnsupportedExpression(ValueError)`：输入或运算结果不在白名单内。

metadata 带 `schema_version=1`、完整 registry JSON 快照（包括 domain、分布、assumptions 的状态/参数）、
原始 `source_asts`、每步带 UTC 时区的时间戳、SymPy 版本和 operation。
生成 AST 也记录于每步 provenance 的 output_ast；从裸 SymPy 对象返回时记录 source_sympy 的 srepr 文本，仅作记录，不执行。
传递完整 AdapterResult 可保留连续来源链；只传 `.ast` 会开始新链，丢弃 envelope 则无法保留外部元数据。
裸 SymPy 对象没有原始 AST 来源，不能恢复原 node_id、数字词法、树形或输入文本。
往返验证是语义与注册 ID 保持，不声称逐字或逐节点无损；原 node_id 保存在 source_asts 中。
这些 envelope 是进程内便捷对象，SymPy 对象本身不保证 JSON 可序列化；持久化应保存 AST JSON 与 metadata。

域仅按精确名称映射：real、integer、nonnegative_integer、nonnegative_real、positive_real；
open_unit_interval 仅使用其 positive-real 子集，完整开区间字符串仍保留。
未知 domain 不推断任何 SymPy 假设。注册表中的自由文本谓词、pending/assumed/derived 状态均原样保存但不解释；
不会从中推断凸性、光滑性、独立性、期望交换或其他随机恒等式。

## 5. 等价与定义域政策

只在全部输入可映射、每个幂的指数是严格正整数、且 SymPy 将两者之差精确化简为零时返回 equal。
常数和不含幂的表达式也可证明。绝不使用采样、容差、Python `==` 的结构相等来代替代数证明或 equals() 猜测。
差非零并不返回“已证明不等”，而是 unknown。
`x/x` 对 `1`、`(x^2)^.5` 对 `x`、符号指数、零次幂（包括 `0^0`）均返回 unknown；
即使 SymPy 能形式约分为零，也不据此声称相等。
不支持算子即便与自身比较也返回 unsupported，Scarf 期望不会被绕过。

一般 simplify/expand/factor 是原定义域上的形式代数变换，可能约去分母；
结果 metadata 明确标记 source exclusions remain applicable，保留原 AST 供恢复条件，不扩张定义域。
不自动生成或求解分母非零条件。调用方不能将变换结果重新送入比较后，把结论提升为原表达式在更大定义域上的等价。
有分支疑点的幂不使用 force/polar 等强制假设。
SymPy 的化简与数学相等边界参见[官方 Gotchas](https://docs.sympy.org/latest/tutorials/intro-tutorial/gotchas.html)。

## 6. 安全与依赖

没有 eval/exec、parse_expr 或字符串 sympify；数值只接受受限十进制/科学计数/有理数字面量，经 Fraction 与 Rational 整数构造。
数值文本上限 256 字符、指数绝对值上限 1000；AST/SymPy 转换每树最多 2048 节点、深度 64，进入既有递归 Validator 前先检查。
SymPy 内部数学操作没有超时或进程隔离，规模检查不构成 CPU/内存硬限制；本阶段为本地研究工具，不应暴露为任意公网输入服务。
模块导入不加载 SymPy；实际使用才加载，缺依赖时报明确 ImportError。新测试在缺 SymPy 时明确跳过，不能把跳过当功能通过。
本次在既有 `.venv` 安装 SymPy 1.14.0 和传递依赖 mpmath 1.3.0；没有清空或重建环境。

## 7. PowerShell 安装、使用与复现

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
.\.venv\Scripts\python.exe -m pip install -r requirements-sympy.txt
@'
from math_representation.sympy_adapter import SympyAdapter
from math_representation.parser import parse_expression
from math_representation.scarf_examples import build_scarf_registry
from math_representation.printer import LatexPrinter
r = build_scarf_registry()
a = SympyAdapter(r)
source = parse_expression('(x+y)^2', r)
result = a.expand(source)
print(LatexPrinter(r).render(result.ast))
print(a.equivalent(result, source).status)
print(LatexPrinter(r).render(a.differentiate(parse_expression('x^4', r), 'x', 3).ast))
'@ | .\.venv\Scripts\python.exe -
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider
.\.venv\Scripts\python.exe -m math_representation.sympy_adapter
.\.venv\Scripts\python.exe -m math_representation.parser
.\.venv\Scripts\python.exe -m streamlit --version
.\.venv\Scripts\streamlit.exe --version
```

## 8. 证据：用户提供的 M1.3

聊天“问候交流”（6b17b269-6bf8-83ee-b1eb-6b565ffbac05）用户提供的最终 pytest：
**42 items 和 60 subtests passed，0.28s**。这是历史用户证据，不是本阶段测得。
历史文档中 Work 表述属于当时记录，本阶段只按用户提供归档。

## 9. 证据：本次实际执行

环境：Windows PowerShell；Python 3.12.9、pytest 9.2.0、SymPy 1.14.0、mpmath 1.3.0。

| 检查 | 本次观察 |
|---|---|
| 改动前 pytest `-q -p no:cacheprovider` | 42 passed，60 subtests passed，0.31s，退出码 0 |
| 首轮 unittest | 46 tests，0.513s，1 个子测试失败：0^0 与 1 被判 equal |
| 修复后 unittest discover | 47 tests，0.528s，OK，退出码 0；其中 26 个 DSL、21 个 Adapter 方法 |
| 修复后完整 pytest `-v -p no:cacheprovider` | 63 passed，112 subtests passed，1.22s，退出码 0 |
| Adapter 模块入口 | 打印 Python API/延迟依赖提示，退出码 0；不声称有命令行数学处理功能 |
| Parser 模块入口 | 退出码 0 |
| Streamlit 模块和控制台 `--version` | 两者均输出 1.68.0，退出码 0 |
| 本报告 PowerShell 使用示例 | 实际输出 `x^{2} + y^{2} + 2\,x\,y`、`equal`、`24\,x`，退出码 0 |

unittest 不收集原有 16 个 pytest 函数；全项目验收以完整 pytest 为准。
测试均离线，无 HTTP/LLM 调用；没有打开会初始化数据库的 Streamlit UI。
首次缺 SymPy 是环境检查结果，安装后实际测试；首次失败后修复等价幂检查并新增连续来源链测试。
Git 首次报 ownership 检查问题；后续只用单次 `git -c safe.directory=D:/Projects/dp_discovery_lab` 查询，没有改全局配置。

## 10. 限制与交接

本阶段不证明凸性，不识别随机恒等式，不实现六类特殊算子映射，不为未解释函数推断可微性，
不保证任意数学表达式能在操作后转换回来；无法转换的结果明确抛 UnsupportedExpression。
没有 M0 UI 接入、数据库迁移或新 schema；未做 UI 交互验收。
下一阶段可先设计调用方如何展示 unknown/unsupported、保存 envelope 与原定义域，
再单独讨论受控函数白名单与可微性声明。期望、优化、积分等需独立语义与假设设计后才能新增映射。
