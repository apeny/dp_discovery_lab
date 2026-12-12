from math_representation.scarf_examples import (
    build_scarf_ast_bundle
)

from math_representation.parser import (
    equation_to_json,
    parse_equation_json,
    expression_to_json,
    parse_expression_json
)

from math_representation.ast_nodes import (
    Difference,
    FunctionCall,
    SymbolRef
)


def test_equation_json_roundtrip():

    bundle = build_scarf_ast_bundle()

    original = bundle["equations"][0]

    json_data = equation_to_json(original)

    restored = parse_equation_json(json_data)

    assert (
        restored.model_dump(mode="json")
        ==
        original.model_dump(mode="json")
    )


def test_difference_json_roundtrip():

    original = Difference(
        expression=FunctionCall(
            function_id="G",
            arguments=[
                SymbolRef(symbol_id="n"),
                SymbolRef(symbol_id="y")
            ]
        ),
        variable_id="y",
        step=SymbolRef(symbol_id="h"),
        order=2
    )

    json_data = expression_to_json(original)

    restored = parse_expression_json(json_data)

    assert (
        restored.model_dump(mode="json")
        ==
        original.model_dump(mode="json")
    )