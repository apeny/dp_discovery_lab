# M1.2 — AST to LaTeX 数学公式展示器

## 1. 阶段信息

- 项目：DP Discovery Lab
- 模块：M1 Mathematical Expression Engine
- 阶段编号：M1.2
- 阶段名称：AST to LaTeX Printer
- 阶段状态：开发中，待本地验收
- 技术环境：Python 3.12+
- 主要依赖：Pydantic 2.x
- 测试框架：pytest

## 2. 阶段目标

建立数学 AST 到 LaTeX 的转换能力。

系统内部使用统一的 AST 保存数学表达式，外部使用 LaTeX 展示数学公式。

本阶段不负责数学等价性判断、符号证明和数学性质推导。

## 3. 计划任务

1. 实现基础代数表达式的 LaTeX 转换。
2. 实现函数调用和函数下标展示。
3. 实现期望算子展示。
4. 实现差分算子展示。
5. 实现导数和积分展示。
6. 实现 Bellman 优化算子展示。
7. 实现数学关系和指示函数展示。
8. 增加错误符号识别。
9. 编写独立测试。
10. 更新项目研发总目录。

## 4. 代码文件说明

### 4.1 symbols.py

扩展 FunctionSpec：

- latex_name：函数的 LaTeX 名称。
- index_argument_count：作为函数下标的参数数量。

例如：

V(n,x) 可以展示为 V_n(x)。

### 4.2 scarf_examples.py

扩展 Scarf 符号注册：

- V 函数；
- G 函数；
- L 函数；
- 差分步长 h。

### 4.3 printer.py

新增 LatexPrinter 类。

主要接口：

- render(expression)：转换普通数学表达式。
- render_equation(equation)：转换数学方程。
- _render(node)：递归处理 AST 节点。
- _symbol_name(symbol_id)：解析符号名称。
- _identifier_to_latex(name)：转换希腊字母及下标。

支持的节点：

- Number
- SymbolRef
- Add
- Sub
- Mul
- Pow
- Neg
- Infinity
- FunctionCall
- Expectation
- Derivative
- Integral
- Difference
- Infimum
- Relation
- Indicator

### 4.4 test_latex_printer.py

新增七项测试：

1. 辅助函数 LaTeX 转换。
2. Bellman 方程 LaTeX 转换。
3. 二阶差分展示。
4. 二阶导数展示。
5. 积分展示。
6. 未注册变量错误识别。
7. 分数展示。

## 5. 功能介绍

本阶段完成后，系统可以将结构化数学表达式转换为可读的 LaTeX。

Scarf 辅助函数：

G_n(y) = cy + L(y) + α E[V_(n-1)(y-D)]

可以由 AST 自动生成对应的 LaTeX。

差分表达式可以展示为：

Δ_h² G_n(y)

Bellman 方程可以展示为：

V_n(x) = inf_{y≥x} {K·1_{y>x} + G_n(y) - cx}

以上为功能示意，实际输出以 AST 结构为准。

## 6. 测试方法

本阶段测试：

```powershell
.venv\Scripts\python.exe -m pytest tests/test_latex_printer.py -v
```

全项目测试：

```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

预期结果：

- 本阶段 7 项测试通过；
- 全项目 16 项测试通过。

实际测试结果：待用户本地运行后登记。

## 7. 当前技术限制

1. 不支持任意 LaTeX 反向解析。
2. 不执行数学等价性证明。
3. 不自动化简任意数学表达式。
4. 不判断函数凸性和单调性。
5. 不验证期望、积分的数学存在条件。
6. 不负责数学推导规则的正确性证明。

LaTeX Printer 只负责数学表达展示。

## 8. 下一阶段

M1.3 — Mathematical DSL Parser。

计划实现：

1. 定义数学表达式 DSL。
2. 支持基础代数表达式解析。
3. 支持函数调用。
4. 支持期望算子。
5. 支持差分、导数和积分。
6. 支持优化算子。
7. DSL 转换为 AST。
8. 增加解析错误测试。

## 9. 阶段验收记录

| 项目 | 状态 |
|---|---|
| AST 基础结构 | 已通过 |
| JSON 序列化 | 已通过 |
| 错误校验 | 已通过 |
| LaTeX Printer 实现 | 待本地验收 |
| LaTeX Printer 测试 | 待本地验收 |
| 全项目回归测试 | 待本地验收 |

本阶段测试证据以用户实际运行的终端输出为准。