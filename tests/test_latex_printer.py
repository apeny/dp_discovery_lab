
import pytest

from math_representation.scarf_examples import (
    build_scarf_ast_bundle,
)

from math_representation.printer import LatexPrinter

from math_representation.ast_nodes import (
    Number,
    SymbolRef,
    FunctionCall,
    Difference,
    Derivative,
    Integral,
    Infinity,
)


def get_printer():

    bundle = build_scarf_ast_bundle()

    return LatexPrinter(bundle["registry"]), bundle


def test_render_auxiliary_equation():

    printer, bundle = get_printer()

    equation = bundle["equations"][1]

    latex = printer.render_equation(equation)

    assert r"G_{n}\left(y\right)" in latex

    assert r"\alpha" in latex

    assert r"\mathbb{E}_{D\sim\mu_{D}}" in latex

    assert r"V_{n - 1}\left(y - D\right)" in latex


def test_render_bellman_equation():

    printer, bundle = get_printer()

    equation = bundle["equations"][0]

    latex = printer.render_equation(equation)

    assert r"\inf_{y\geq x}" in latex

    assert r"\mathbf{1}" in latex

    assert r"K" in latex

    assert r"V_{n - 1}" in latex


def test_render_difference():

    printer, bundle = get_printer()

    expression = Difference(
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

    latex = printer.render(expression)

    assert r"\Delta_{h}^{2}" in latex

    assert r"G_{n}\left(y\right)" in latex


def test_render_derivative():

    printer, bundle = get_printer()

    expression = Derivative(
        expression=FunctionCall(
            function_id="L",
            arguments=[
                SymbolRef(symbol_id="x")
            ]
        ),
        variable_id="x",
        order=2
    )

    latex = printer.render(expression)

    assert r"\frac{d^{2}}{dx^{2}}" in latex

    assert r"L\left(x\right)" in latex


def test_render_integral():

    printer, bundle = get_printer()

    expression = Integral(
        expression=FunctionCall(
            function_id="L",
            arguments=[
                SymbolRef(symbol_id="x")
            ]
        ),
        variable_id="x",
        lower_bound=Number(value="0"),
        upper_bound=Infinity(sign=1)
    )

    latex = printer.render(expression)

    assert r"\int_{0}^{+\infty}" in latex

    assert r"L\left(x\right)" in latex

    assert r"\,dx" in latex


def test_unknown_symbol():

    printer, bundle = get_printer()

    expression = SymbolRef(
        symbol_id="unknown_symbol"
    )

    with pytest.raises(ValueError):

        printer.render(expression)


def test_render_fraction():

    printer, bundle = get_printer()

    latex = printer.render(
        Number(value="1/2")
    )

    assert latex == r"\frac{1}{2}"
