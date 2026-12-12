
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class SymbolSpec(BaseModel):

    symbol_id: str

    name: str

    role: Literal[
        "state",
        "decision",
        "random",
        "parameter",
        "time_index",
        "auxiliary"
    ]

    domain: str

    description: str = ""



class FunctionSpec(BaseModel):

    function_id: str

    name: str

    argument_symbol_ids: list[str]

    description: str = ""

    # LaTeX 展示名称
    latex_name: str | None = None

    # 前几个参数作为函数下标
    # 例如 V(n, x) -> V_n(x)
    index_argument_count: int = Field(
        default=0,
        ge=0
    )



class DistributionSpec(BaseModel):

    distribution_id: str

    random_variable_id: str

    support: str

    temporal_structure: Literal[
        "iid",
        "nonstationary",
        "dependent",
        "unknown"
    ] = "unknown"


class AssumptionSpec(BaseModel):

    assumption_id: str

    predicate: str

    subject_id: str

    parameters: dict[str, str] = Field(
        default_factory=dict
    )

    description: str = ""

    status: Literal[
        "assumed",
        "derived",
        "pending"
    ] = "assumed"


class SymbolTable(BaseModel):

    symbols: list[SymbolSpec] = Field(
        default_factory=list
    )

    functions: list[FunctionSpec] = Field(
        default_factory=list
    )

    distributions: list[DistributionSpec] = Field(
        default_factory=list
    )

    assumptions: list[AssumptionSpec] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_unique_ids(self):

        groups = [
            [x.symbol_id for x in self.symbols],
            [x.function_id for x in self.functions],
            [
                x.distribution_id
                for x in self.distributions
            ],
            [
                x.assumption_id
                for x in self.assumptions
            ]
        ]

        for group in groups:

            if len(group) != len(set(group)):
                raise ValueError(
                    "Registry 中存在重复 ID"
                )

        return self

    def get_symbol(self, symbol_id):

        for item in self.symbols:

            if item.symbol_id == symbol_id:
                return item

        return None

    def get_function(self, function_id):

        for item in self.functions:

            if item.function_id == function_id:
                return item

        return None

    def get_distribution(self, distribution_id):

        for item in self.distributions:

            if item.distribution_id == distribution_id:
                return item

        return None
