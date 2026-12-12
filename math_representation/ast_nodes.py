
from __future__ import annotations

from typing import Annotated, Literal, Union
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def make_node_id():
    return uuid4().hex[:12]


class Node(BaseModel):
    """所有数学 AST 节点的基础类。"""

    model_config = ConfigDict(extra="forbid")

    node_id: str = Field(default_factory=make_node_id)


# =====================================================
# 1. 基础数学节点
# =====================================================

class Number(Node):
    kind: Literal["number"] = "number"

    # 使用字符串保存精确数值，例如 1/2、0.5、2
    value: str


class SymbolRef(Node):
    kind: Literal["symbol"] = "symbol"

    # 引用 Symbol Registry 中的 symbol_id
    symbol_id: str


class Add(Node):
    kind: Literal["add"] = "add"

    terms: list["Expr"]


class Sub(Node):
    kind: Literal["sub"] = "sub"

    left: "Expr"
    right: "Expr"


class Mul(Node):
    kind: Literal["mul"] = "mul"

    factors: list["Expr"]


class Pow(Node):
    kind: Literal["pow"] = "pow"

    base: "Expr"
    exponent: "Expr"


class Neg(Node):
    kind: Literal["neg"] = "neg"

    expression: "Expr"


class Infinity(Node):
    kind: Literal["infinity"] = "infinity"

    sign: Literal[-1, 1] = 1


# =====================================================
# 2. 函数调用
# =====================================================

class FunctionCall(Node):
    kind: Literal["function_call"] = "function_call"

    function_id: str

    arguments: list["Expr"]


# =====================================================
# 3. 随机算子
# =====================================================

class Expectation(Node):
    kind: Literal["expectation"] = "expectation"

    integrand: "Expr"

    random_variable_id: str

    distribution_id: str


# =====================================================
# 4. 微积分算子
# =====================================================

class Derivative(Node):
    kind: Literal["derivative"] = "derivative"

    expression: "Expr"

    variable_id: str

    order: int = 1


class Integral(Node):
    kind: Literal["integral"] = "integral"

    expression: "Expr"

    variable_id: str

    lower_bound: "Expr"

    upper_bound: "Expr"


# =====================================================
# 5. 差分算子
# =====================================================

class Difference(Node):
    kind: Literal["difference"] = "difference"

    expression: "Expr"

    variable_id: str

    step: "Expr"

    order: int = 1


# =====================================================
# 6. 优化算子
# =====================================================

class Infimum(Node):
    kind: Literal["infimum"] = "infimum"

    expression: "Expr"

    variable_id: str

    lower_bound: "Expr"

    upper_bound: "Expr"


# =====================================================
# 7. 数学关系
# =====================================================

class Relation(Node):
    kind: Literal["relation"] = "relation"

    left: "Expr"

    op: Literal[
        "=",
        "!=",
        "<",
        "<=",
        ">",
        ">="
    ]

    right: "Expr"


# =====================================================
# 8. 指示函数
# =====================================================

class Indicator(Node):
    kind: Literal["indicator"] = "indicator"

    condition: "Relation"


# =====================================================
# 9. 统一 AST 类型
# =====================================================

Expr = Annotated[
    Union[
        Number,
        SymbolRef,
        Add,
        Sub,
        Mul,
        Pow,
        Neg,
        Infinity,
        FunctionCall,
        Expectation,
        Derivative,
        Integral,
        Difference,
        Infimum,
        Indicator
    ],
    Field(discriminator="kind")
]


# 解决递归类型引用
for model in [
    Add,
    Sub,
    Mul,
    Pow,
    Neg,
    FunctionCall,
    Expectation,
    Derivative,
    Integral,
    Difference,
    Infimum,
    Relation,
    Indicator
]:
    model.model_rebuild(
        _types_namespace={
            "Expr": Expr,
            "Relation": Relation
        }
    )


# =====================================================
# 10. 数学方程记录
# =====================================================

class EquationRecord(BaseModel):

    model_config = ConfigDict(extra="forbid")

    equation_id: str = Field(default_factory=make_node_id)

    name: str

    relation: Relation

    raw_text: str | None = None

    raw_latex: str | None = None

    assumption_ids: list[str] = []

    model_version_id: str | None = None
