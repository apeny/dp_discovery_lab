# M1.3 — Mathematical DSL Parser

- 阶段状态：已完成。
- 验收状态：测试通过（下述命令实际执行）。
- 证据来源：用户提供的 M1.2 历史结果；Work 在工程本地实际运行验证，两者分别列出。
- 验证日期：2026-12-12（Asia/Shanghai）。
- 工程：`D:\Projects\dp_discovery_lab`；当前聊天工作区 OR-Discovery 为独立工程。

## 1. 阶段目标

将受限数学文本转换为现有 AST，并与 SymbolTable、Validator、JSON 序列化及 LatexPrinter 兼容。

## 2. 计划任务

实现数字、符号、四则运算及优先级、括号、已注册函数和六种显式构造器；限制输入语法与资源；解析后校验；增加离线测试并同步研发记录。

## 3. 完成任务

已实现上述任务及方程解析、幂与一元正负号。新增 26 个 unittest 测试方法，由 pytest 一并回归原有 16 项。
补充修复 Printer 对乘积、负数和嵌套幂作为幂底数时的括号处理。
M0 的 app、core、agent、storage、数据库、schema 均未修改；没有启动会初始化数据库的 Streamlit 应用。
未实现自然语言、LaTeX 反向解析、数学求值、化简或证明；尚未接入 M0 UI。

## 4. 工程结构

| 路径（相对工程根目录） | 操作与作用 |
|---|---|
| `math_representation/dsl_parser.py` | 新增白名单词法和 Pratt 优先级解析器 |
| `math_representation/parser.py` | 保留四个 JSON 接口，追加导出 DSL 接口 |
| `math_representation/printer.py` | 修复必要括号 |
| `tests/test_math_dsl_parser.py` | 新增 26 个离线 unittest 测试方法 |
| `docs/development/M1-03-math-dsl-parser.md` | 新增本阶段记录 |
| `docs/development/README.md` | 新增研发索引及证据登记（此前不存在） |
| `docs/development/m1-03-originals/parser.py.original` | 修改前原文件，逐字节备份 |
| `docs/development/m1-03-originals/printer.py.original` | 修改前原文件，逐字节备份 |

新增文件采用独占创建，路径存在时报错。既有 JSON AST、SymbolTable、Validator、requirements.txt 和历史 M1.2 文档保持原状。M1.2 的最新验收登记见本目录 README；历史文档中的“待验收”属于此前记录。

## 5. 代码说明

公开接口从 `math_representation.parser` 导入：

- `parse_expression(source, registry)`：返回 Expr，要求完整消费输入。
- `parse_equation(source, registry, name="DSL equation")`：返回 EquationRecord，保留 raw_text。
- `MathematicalDSLParser(registry)`：提供同名解析方法，每次独立创建状态，失败后可继续使用。
- `DSLParseError(ValueError)`：携带 position（从 0 起）、line 和 column（从 1 起）。语法错误定位当前 token，注册表校验错误定位输入结尾，并列出 Validator 原始原因。

词法规则仅接受 ASCII 标识符 `[A-Za-z][A-Za-z0-9_]*`、数字、指定运算符及空白；数字文本精确保留，不转换为浮点数。
绑定优先级从低到高为加减、乘除、一元正负、幂；加减乘除左结合，`^` 和 `**` 右结合。
例如 `-x^2` 表示 `-(x^2)`，`x^-2` 也有效。
除法 `a/b` 表示 `Mul(a, Pow(b, Number("-1")))`，避免引入新 AST/schema。

安全边界：不使用 Python 求值或执行接口，不导入用户指定模块，不调用注册函数的 Python 实现。
注册函数仅生成 FunctionCall 数据。禁止属性访问、下标、字符串、列表、字典、推导式、分号、关键字参数及任意 Python 语法。
最多 16384 个字符、1024 个 token、40 层解析递归、64 层 AST 深度；后者使用显式栈检查，然后调用既有 `validate_expression`。
合法语法但未知符号、未知分布、变量角色不符、分布不匹配和函数参数数量错误均拒绝返回 AST。
这些校验不判断分母是否为零或积分是否存在。

## 6. 功能介绍

所有参数为位置参数，标识符按 registry ID 匹配；不会自动创建变量。
算子变量及分布参数必须为裸 ID，不能写成字符串或表达式；变量也须预先注册。

| 写法 | 含义 |
|---|---|
| `1`, `.5`, `2e-3`, `x + y*c`, `(x+y)/c` | 数字及四则运算 |
| `V(n-1,y-D)` | 已注册函数，参数数目须正确 |
| `expect(V(n-1,y-D),D,mu_D)` | 表达式、随机变量 ID、分布 ID |
| `diff(G(n,y),y,h)` / `diff(G(n,y),y,h,2)` | 表达式、变量 ID、步长、可选阶数（默认 1） |
| `derivative(L(y),y)` / `derivative(L(y),y,2)` | 表达式、变量 ID、可选阶数（默认 1） |
| `integral(L(y),y,0,infinity)` | 表达式、变量 ID、下界、上界 |
| `inf(G(n,y),y,x,infinity)` | 表达式、变量 ID、下界、上界；inf 是下确界构造器 |
| `indicator(y>x)` | 单个关系：`=`, `!=`, `<`, `<=`, `>`, `>=` |
| `infinity`, `-infinity` | 正、负无穷；与 inf 构造器区分 |

六种构造器名与 `infinity` 为保留字。阶数只允许 `1..999999999` 的十进制整数字面量；不接受负数、浮点数、指数记法或表达式。不支持隐式乘法或链式关系。

PowerShell 使用示例（不会打开应用或数据库）：

```powershell
Set-Location 'D:\Projects\dp_discovery_lab'
@'
from math_representation.parser import parse_equation
from math_representation.scarf_examples import build_scarf_registry
from math_representation.printer import LatexPrinter
r = build_scarf_registry()
equation = parse_equation(
    'G(n,y) = c*y + L(y) + alpha*expect(V(n-1,y-D),D,mu_D)', r)
print(LatexPrinter(r).render_equation(equation))
'@ | .\.venv\Scripts\python.exe -
```

## 7. 测试验收

### 用户提供的 M1.2 历史证据

用户明确提供：全项目 **16/16 通过，0.22 秒**，工程根目录 `D:\Projects\dp_discovery_lab`。
引用聊天“问候交流”（`6b17b269-6bf8-83ee-b1eb-6b565ffbac05`）。缓存终端片段末尾有截断；0.22 秒按本次用户明确说明登记，不将其写成 Work 独立测得的时间。

### Work 实际执行结果

环境：Windows PowerShell；工程 `.venv\Scripts\python.exe`，Python 3.12.9；Pydantic 2.14.4；pytest 9.2.0；anyio 4.16.0。运行依赖沿用既有 Pydantic 2.x。无需新增依赖或安装操作。

| 阶段/命令 | 本次实测结果 |
|---|---|
| 改动前 `python -m pytest -q` | 16 passed，0.24s；1 条缓存目录权限警告 |
| 首次新增测试 | unittest 26 项中 1 项失败；pytest 有一个子测试失败，原因是 `(x^y)^2` 的 Printer 括号丢失 |
| 修复后 `python -m unittest discover -s tests -v` | Ran 26 tests in 0.021s，OK |
| 修复后 `python -m pytest tests -v -p no:cacheprovider` | 42 passed，60 subtests passed，0.28s；退出码 0 |
| `python -m math_representation.parser` | 退出码 0；模块导入检查，非新增命令行功能 |
| `python -m streamlit --version` | Streamlit 1.68.0，退出码 0 |
| `.venv\Scripts\streamlit.exe --version` | Streamlit 1.68.0，退出码 0；已有控制台入口可用 |

复现命令（在工程根目录执行）：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider
.\.venv\Scripts\python.exe -m math_representation.parser
.\.venv\Scripts\python.exe -m streamlit --version
.\.venv\Scripts\streamlit.exe --version
```

unittest 仅发现本阶段 26 个 TestCase 测试方法；旧 16 个 pytest 函数需要通过 pytest 执行，不能据 unittest 结果声称全项目通过。
禁用 pytest 缓存插件避开已有缓存目录权限问题，无需删除或更改权限。
覆盖三条 Scarf 公式、优先级和结合性、嵌套算子、JSON 往返、Printer、未知标识符/函数/分布、参数数目与阶数、语法错误、Python 注入式输入、资源限制，以及解析后确实调用 Validator。

## 8. 下一阶段

M1.4 SymPy Adapter 可消费这些既有 AST。后续再规划 UI 接入与数学性质验证，本阶段没有增加 SymPy、LLM 或数据库依赖。
