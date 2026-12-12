from math_representation.scarf_examples import (
    build_scarf_registry
)

from math_representation.ast_nodes import (
    Number,
    SymbolRef,
    Relation,
    FunctionCall,
    Expectation
)

from math_representation.validator import (
    validate_expression
)


def test_unknown_symbol():

    registry = build_scarf_registry()

    expression = Relation(
        left=SymbolRef(symbol_id="unknown_x"),
        op="=",
        right=Number(value="0")
    )

    result = validate_expression(
        expression,
        registry
    )

    assert result["valid"] is False


def test_wrong_function_arguments():

    registry = build_scarf_registry()

    expression = FunctionCall(
        function_id="V",
        arguments=[
            SymbolRef(symbol_id="x")
        ]
    )

    result = validate_expression(
        expression,
        registry
    )

    assert result["valid"] is False


def test_unknown_distribution():

    registry = build_scarf_registry()

    expression = Expectation(
        integrand=FunctionCall(
            function_id="V",
            arguments=[
                SymbolRef(symbol_id="n"),
                SymbolRef(symbol_id="y")
            ]
        ),
        random_variable_id="D",
        distribution_id="unknown_distribution"
    )

    result = validate_expression(
        expression,
        registry
    )

    assert result["valid"] is False