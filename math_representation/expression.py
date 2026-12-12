
from pydantic import BaseModel, Field

from .ast_nodes import Expr, EquationRecord


class ExpressionRecord(BaseModel):

    expression_id: str

    name: str

    ast: Expr

    # 用户原始输入
    raw_text: str | None = None

    raw_latex: str | None = None

    # 系统生成的展示形式
    display_latex: str | None = None

    # 所属项目和模型版本
    project_id: str

    model_id: str

    model_version_id: str

    # 生成来源
    source_kind: str = "model"

    # 上游表达式
    parent_expression_ids: list[str] = Field(
        default_factory=list
    )

    # 使用的变换规则
    transformation_rule_id: str | None = None

    # 依赖假设
    assumption_ids: list[str] = Field(
        default_factory=list
    )


class EquationCollection(BaseModel):

    equations: list[EquationRecord] = Field(
        default_factory=list
    )

    expressions: list[ExpressionRecord] = Field(
        default_factory=list
    )
