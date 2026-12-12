
from uuid import uuid4
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class SchemaModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Component(SchemaModel):
    name: str
    symbol: str = ""
    description: str = ""
    domain: str = ""


class TimeStructure(SchemaModel):
    kind: Literal["finite", "infinite", "other"] = "finite"
    horizon: str = ""
    discount_factor: str = ""
    stage_index: str = "t"


class Assumption(SchemaModel):
    assumption_id: str = Field(
        default_factory=lambda: str(uuid4())
    )
    statement: str
    category: str = "other"

    status: Literal[
        "user_confirmed",
        "proposed",
        "unknown",
        "derived"
    ] = "unknown"

    source: Literal[
        "user",
        "agent",
        "mathematical_derivation"
    ] = "agent"

    note: str = ""


class Constraint(SchemaModel):
    constraint_id: str = Field(
        default_factory=lambda: str(uuid4())
    )
    name: str
    scope: str = "other"
    expression: str
    explanation: str = ""

    status: Literal[
        "user_confirmed",
        "proposed",
        "unknown",
        "derived"
    ] = "unknown"

    source: str = "agent"


class Equation(SchemaModel):
    equation_id: str = Field(
        default_factory=lambda: str(uuid4())
    )
    name: str
    latex: str
    role: str = ""
    status: Literal[
        "draft",
        "user_confirmed",
        "derived",
        "formally_verified"
    ] = "draft"
    derivation_notes: str = ""


class ModelSpec(SchemaModel):

    # 数据结构版本
    schema_version: str = "1.0"

    # 同一个数学模型的稳定 ID
    model_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    # 基础信息
    name: str = "未命名动态规划系统"
    problem_description: str = ""
    problem_class: str = ""

    # 优化目标
    objective: Literal[
        "minimize",
        "maximize",
        "unknown"
    ] = "unknown"

    # 时间结构
    time_structure: TimeStructure = Field(
        default_factory=TimeStructure
    )

    # 数学系统
    states: list[Component] = Field(default_factory=list)
    actions: list[Component] = Field(default_factory=list)
    disturbances: list[Component] = Field(default_factory=list)

    # 状态转移
    transition_equation: str = ""

    # 决策可行域
    feasible_action_set: str = ""

    # 成本和收益
    stage_cost: str = ""
    terminal_cost: str = ""

    # 初始条件和信息结构
    initial_condition: str = ""
    information_structure: str = ""

    # 约束与假设
    constraints: list[Constraint] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)

    # 数学公式
    equations: list[Equation] = Field(default_factory=list)

    # 尚未解决的问题
    open_questions: list[str] = Field(default_factory=list)

    # 来源和备注
    source_notes: str = ""


def make_scarf_example():

    return ModelSpec(

        name="Scarf 随机库存动态规划模型",

        problem_description=(
            "具有随机需求和固定订货成本的有限期库存控制问题"
        ),

        problem_class="随机动态规划 / 库存控制",

        objective="minimize",

        time_structure=TimeStructure(
            kind="finite",
            horizon="N",
            discount_factor="0 < alpha < 1"
        ),

        states=[
            Component(
                name="当前库存",
                symbol="x_t",
                domain="R"
            )
        ],

        actions=[
            Component(
                name="订货后库存",
                symbol="y_t",
                domain="y_t >= x_t"
            )
        ],

        disturbances=[
            Component(
                name="随机需求",
                symbol="D_{t+1}",
                domain="[0, D_max]"
            )
        ],

        transition_equation=(
            "x_{t+1} = y_t - D_{t+1}"
        ),

        feasible_action_set=(
            "A_t(x_t) = {y_t : y_t >= x_t}"
        ),

        stage_cost=(
            "K * I(y_t > x_t) "
            "+ c * (y_t - x_t) + L(y_t)"
        ),

        terminal_cost="V_0(x) = 0",

        initial_condition="x_0 给定",

        information_structure=(
            "在观察当前库存后选择订货决策；"
            "需求在决策之后实现，决策不能使用未来需求信息。"
        ),

        constraints=[
            Constraint(
                name="非负订货量",
                scope="action",
                expression="y_t - x_t >= 0",
                explanation="不允许负订货量",
                status="proposed"
            )
        ],

        assumptions=[
            Assumption(
                statement="需求 D_t 非负",
                category="distribution",
                status="proposed"
            ),
            Assumption(
                statement="需求有界",
                category="distribution",
                status="proposed"
            ),
            Assumption(
                statement="需求跨期独立同分布",
                category="independence",
                status="proposed"
            ),
            Assumption(
                statement="单期成本函数 L(y) 为凸函数",
                category="cost",
                status="proposed"
            ),
            Assumption(
                statement="固定订货成本 K > 0",
                category="cost",
                status="proposed"
            )
        ],

        equations=[
            Equation(
                name="Bellman 方程",
                latex=(
                    r"V_n(x)=\min_{y\geq x}"
                    r"\left\{K\mathbf{1}_{\{y>x\}}"
                    r"+c(y-x)+L(y)"
                    r"+\alpha\mathbb{E}"
                    r"[V_{n-1}(y-D)]\right\}"
                ),
                role="动态规划递推",
                status="draft"
            )
        ],

        open_questions=[
            "需求分布的具体形式是什么？",
            "单期成本函数 L(y) 的具体表达是什么？",
            "是否采用独立同分布需求？",
            "是否需要证明最优决策的存在性？"
        ],

        source_notes=(
            "可编辑的 Scarf 模型起始模板。"
            "具体公式、时序和假设需要与选定论文原文核对。"
        )
    )
