
from math_representation.scarf_examples import (
    build_scarf_ast_bundle
)

from math_representation.validator import (
    validate_expression
)


def test_scarf_registry():

    bundle = build_scarf_ast_bundle()

    registry = bundle["registry"]

    assert registry.get_symbol("x") is not None

    assert registry.get_symbol("D") is not None

    assert registry.get_function("V") is not None

    assert registry.get_distribution("mu_D") is not None


def test_bellman_equation():

    bundle = build_scarf_ast_bundle()

    registry = bundle["registry"]

    equation = bundle["equations"][0]

    result = validate_expression(
        equation.relation,
        registry
    )

    assert result["valid"], result["errors"]


def test_auxiliary_equation():

    bundle = build_scarf_ast_bundle()

    registry = bundle["registry"]

    equation = bundle["equations"][1]

    result = validate_expression(
        equation.relation,
        registry
    )

    assert result["valid"], result["errors"]


def test_transformed_bellman():

    bundle = build_scarf_ast_bundle()

    registry = bundle["registry"]

    equation = bundle["equations"][2]

    result = validate_expression(
        equation.relation,
        registry
    )

    assert result["valid"], result["errors"]
