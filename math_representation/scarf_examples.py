
from .ast_nodes import (
    Number,
    SymbolRef,
    Add,
    Sub,
    Mul,
    Neg,
    FunctionCall,
    Expectation,
    Infimum,
    Indicator,
    Relation,
    Infinity,
    EquationRecord
)

from .symbols import (
    SymbolSpec,
    FunctionSpec,
    DistributionSpec,
    AssumptionSpec,
    SymbolTable
)


# =====================================================
# 1. AST 快捷构造函数
# =====================================================

def num(value):

    return Number(value=str(value))


def sym(symbol_id):

    return SymbolRef(
        symbol_id=symbol_id
    )


def add(*terms):

    return Add(terms=list(terms))


def sub(left, right):

    return Sub(
        left=left,
        right=right
    )


def mul(*factors):

    return Mul(factors=list(factors))


def neg(expression):

    return Neg(
        expression=expression
    )


def call(function_id, *arguments):

    return FunctionCall(
        function_id=function_id,
        arguments=list(arguments)
    )


# =====================================================
# 2. Scarf 符号注册
# =====================================================

def build_scarf_registry():

    symbols = [

        SymbolSpec(
            symbol_id="x",
            name="x",
            role="state",
            domain="real",
            description="当前库存水平"
        ),

        SymbolSpec(
            symbol_id="y",
            name="y",
            role="decision",
            domain="real",
            description="订货后的库存水平"
        ),

        SymbolSpec(
            symbol_id="n",
            name="n",
            role="time_index",
            domain="nonnegative_integer",
            description="剩余规划期数"
        ),

        SymbolSpec(
            symbol_id="D",
            name="D",
            role="random",
            domain="nonnegative_real",
            description="随机需求"
        ),

        SymbolSpec(
            symbol_id="K",
            name="K",
            role="parameter",
            domain="positive_real",
            description="固定订货成本"
        ),

        SymbolSpec(
            symbol_id="c",
            name="c",
            role="parameter",
            domain="nonnegative_real",
            description="单位订货成本"
        ),

        SymbolSpec(
            symbol_id="alpha",
            name="alpha",
            role="parameter",
            domain="open_unit_interval",
            description="折现因子"
        ),
        SymbolSpec(
            symbol_id="h",
            name="h",
            role="parameter",
            domain="positive_real",
            description="差分步长"
        )
    ]

    functions = [

    FunctionSpec(
        function_id="V",
        name="V",
        argument_symbol_ids=["n", "x"],
        latex_name="V",
        index_argument_count=1,
        description="价值函数"
    ),

    FunctionSpec(
        function_id="G",
        name="G",
        argument_symbol_ids=["n", "y"],
        latex_name="G",
        index_argument_count=1,
        description="辅助函数"
    ),

    FunctionSpec(
        function_id="L",
        name="L",
        argument_symbol_ids=["y"],
        latex_name="L",
        index_argument_count=0,
        description="单期库存成本"
    )
]

    distributions = [

        DistributionSpec(
            distribution_id="mu_D",
            random_variable_id="D",
            support="nonnegative_real",
            temporal_structure="iid"
        )
    ]

    assumptions = [

        AssumptionSpec(
            assumption_id="A01",
            predicate="positive",
            subject_id="K",
            description="K > 0"
        ),

        AssumptionSpec(
            assumption_id="A02",
            predicate="nonnegative",
            subject_id="c",
            description="c >= 0"
        ),

        AssumptionSpec(
            assumption_id="A03",
            predicate="open_unit_interval",
            subject_id="alpha",
            description="0 < alpha < 1"
        ),

        AssumptionSpec(
            assumption_id="A04",
            predicate="nonnegative",
            subject_id="D",
            description="D >= 0"
        ),

        AssumptionSpec(
            assumption_id="A05",
            predicate="convex",
            subject_id="L",
            description="L(y) is convex"
        ),

        AssumptionSpec(
            assumption_id="A06",
            predicate="finite_expectation",
            subject_id="V",
            description="相关期望有限"
        )
    ]

    return SymbolTable(
        symbols=symbols,
        functions=functions,
        distributions=distributions,
        assumptions=assumptions
    )


# =====================================================
# 3. Bellman 方程
# =====================================================

def build_bellman_equation():

    x = sym("x")
    y = sym("y")

    n = sym("n")

    K = sym("K")
    c = sym("c")
    alpha = sym("alpha")
    D = sym("D")

    indicator = Indicator(
        condition=Relation(
            left=y,
            op=">",
            right=x
        )
    )

    random_cost = Expectation(
        integrand=call(
            "V",
            sub(n, num(1)),
            sub(y, D)
        ),
        random_variable_id="D",
        distribution_id="mu_D"
    )

    stage_cost = add(

        mul(K, indicator),

        mul(
            c,
            sub(y, x)
        ),

        call("L", y),

        mul(
            alpha,
            random_cost
        )
    )

    rhs = Infimum(
        expression=stage_cost,
        variable_id="y",
        lower_bound=x,
        upper_bound=Infinity(sign=1)
    )

    return EquationRecord(
        equation_id="E01",
        name="Scarf Bellman Equation",
        relation=Relation(
            left=call("V", n, x),
            op="=",
            right=rhs
        ),
        raw_latex=(
            r"V_n(x)=\inf_{y\geq x}"
            r"\left\{K\mathbf{1}_{\{y>x\}}"
            r"+c(y-x)+L(y)"
            r"+\alpha E[V_{n-1}(y-D)]\right\}"
        ),
        assumption_ids=[
            "A01",
            "A02",
            "A03",
            "A04",
            "A05",
            "A06"
        ]
    )


# =====================================================
# 4. 辅助函数 G_n(y)
# =====================================================

def build_auxiliary_equation():

    n = sym("n")
    y = sym("y")

    D = sym("D")

    c = sym("c")
    alpha = sym("alpha")

    expectation = Expectation(
        integrand=call(
            "V",
            sub(n, num(1)),
            sub(y, D)
        ),
        random_variable_id="D",
        distribution_id="mu_D"
    )

    rhs = add(

        mul(c, y),

        call("L", y),

        mul(alpha, expectation)
    )

    return EquationRecord(
        equation_id="E02",
        name="Scarf Auxiliary Function",
        relation=Relation(
            left=call("G", n, y),
            op="=",
            right=rhs
        ),
        raw_latex=(
            r"G_n(y)=cy+L(y)"
            r"+\alpha E[V_{n-1}(y-D)]"
        ),
        assumption_ids=["A03", "A05", "A06"]
    )


# =====================================================
# 5. 转换后的 Bellman 方程
# =====================================================

def build_transformed_bellman():

    x = sym("x")
    y = sym("y")

    n = sym("n")
    K = sym("K")
    c = sym("c")

    indicator = Indicator(
        condition=Relation(
            left=y,
            op=">",
            right=x
        )
    )

    inner = add(

        mul(K, indicator),

        call("G", n, y)
    )

    optimized = Infimum(
        expression=inner,
        variable_id="y",
        lower_bound=x,
        upper_bound=Infinity(sign=1)
    )

    rhs = add(
        neg(mul(c, x)),
        optimized
    )

    return EquationRecord(
        equation_id="E03",
        name="Transformed Bellman Equation",
        relation=Relation(
            left=call("V", n, x),
            op="=",
            right=rhs
        ),
        raw_latex=(
            r"V_n(x)=-cx+"
            r"\inf_{y\geq x}"
            r"\{K\mathbf{1}_{\{y>x\}}+G_n(y)\}"
        ),
        assumption_ids=["A01", "A02"]
    )


# =====================================================
# 6. 生成完整 Scarf AST 测试包
# =====================================================

def build_scarf_ast_bundle():

    registry = build_scarf_registry()

    equations = [

        build_bellman_equation(),

        build_auxiliary_equation(),

        build_transformed_bellman()
    ]

    return {
        "registry": registry,
        "equations": equations
    }
