
from pydantic import TypeAdapter

from .ast_nodes import (
    Expr,
    EquationRecord
)


EXPR_ADAPTER = TypeAdapter(Expr)


def parse_expression_json(raw_json: str):

    return EXPR_ADAPTER.validate_json(
        raw_json
    )


def parse_equation_json(raw_json: str):

    return EquationRecord.model_validate_json(
        raw_json
    )


def expression_to_json(expression: Expr):

    return expression.model_dump_json(
        indent=2
    )


def equation_to_json(equation: EquationRecord):

    return equation.model_dump_json(
        indent=2
    )

# M1.3 DSL API; existing JSON helpers above remain compatible.
from .dsl_parser import (
    DSLParseError, MathematicalDSLParser, parse_expression, parse_equation,
)
