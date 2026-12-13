"""Structural transformations on M1 expressions."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import comb
from typing import Protocol

from pydantic import JsonValue

from .ast_nodes import (
    Add,
    Derivative,
    Difference,
    Expectation,
    Expr,
    Infimum,
    Integral,
    Mul,
    Node,
    Number,
    Sub,
    SymbolRef,
    make_node_id,
)
from .symbols import SymbolTable
from .validator import validate_expression, walk_models


class TransformationError(ValueError):
    """An expression or parameter is outside the supported transformation subset."""


@dataclass(frozen=True)
class RequiredCondition:
    code: str
    statement: str
    source_node_id: str | None = None
    random_variable_id: str | None = None
    distribution_id: str | None = None


@dataclass(frozen=True)
class TransformationResult:
    operation: str
    parameters: dict[str, JsonValue]
    operator_ast: Expr
    expanded_ast: Expr
    required_conditions: tuple[RequiredCondition, ...]


class Transformation(Protocol):
    """An in-memory operation usable by the experiment runner."""

    def apply(self, expression: Expr, registry: SymbolTable) -> TransformationResult: ...


_UNSUPPORTED_SHIFT_NODES = (Derivative, Integral, Infimum, Difference)


def _validate(expression: Expr, registry: SymbolTable) -> None:
    report = validate_expression(expression, registry)
    if not report["valid"]:
        raise TransformationError("; ".join(report["errors"]))


def _require_shiftable(expression: Expr) -> None:
    for node in walk_models(expression):
        if isinstance(node, _UNSUPPORTED_SHIFT_NODES):
            raise TransformationError(f"Shifting a {type(node).__name__} subtree is unsupported")


def _children(node: Node):
    for name in type(node).model_fields:
        value = getattr(node, name)
        if isinstance(value, Node) or isinstance(value, list):
            yield name, value


def _rebuild(node: Node, visit):
    updates = {"node_id": make_node_id()}
    for name, value in _children(node):
        updates[name] = [visit(child) for child in value] if isinstance(value, list) else visit(value)
    return node.model_copy(update=updates)


def _clone(node: Node):
    return _rebuild(node, _clone)


def _free_symbols(node: Node, bound: frozenset[str] = frozenset()) -> set[str]:
    if isinstance(node, SymbolRef):
        return set() if node.symbol_id in bound else {node.symbol_id}
    if isinstance(node, Expectation):
        bound = bound | {node.random_variable_id}
    symbols = set()
    for _, value in _children(node):
        for child in value if isinstance(value, list) else [value]:
            symbols.update(_free_symbols(child, bound))
    return symbols


def _shift(expression: Expr, variable_id: str, offset: Expr) -> Expr:
    offset_symbols = _free_symbols(offset)

    def visit(node: Node, bound: frozenset[str]):
        if isinstance(node, SymbolRef) and node.symbol_id == variable_id and variable_id not in bound:
            captured = bound & offset_symbols
            if captured:
                raise TransformationError(f"Shift would capture bound symbol(s): {', '.join(sorted(captured))}")
            # The replacement is inserted once, even if offset also refers to variable_id.
            return Add(terms=[_clone(node), _clone(offset)])
        if isinstance(node, Expectation):
            bound = bound | {node.random_variable_id}
        return _rebuild(node, lambda child: visit(child, bound))

    return visit(expression, frozenset())


def shift_expression(expression: Expr, variable_id: str, offset: Expr, registry: SymbolTable) -> Expr:
    """Substitute x + offset for free x, using the existing expectation binder.

    The substitution is structural. Evaluations require the shifted arguments
    to be in the source domain and any expectation laws to remain as declared.
    """
    if registry.get_symbol(variable_id) is None:
        raise TransformationError(f"Unknown shift variable: {variable_id}")
    for value in (expression, offset):
        _validate(value, registry)
        _require_shiftable(value)
    return _shift(expression, variable_id, offset)


def _validate_step(step: Expr, variable_id: str, registry: SymbolTable) -> None:
    if isinstance(step, Number):
        try:
            if "/" in step.value:
                positive = Fraction(step.value) > 0
            else:
                value = Decimal(step.value)
                positive = value.is_finite() and value > 0
        except (InvalidOperation, ValueError, ZeroDivisionError):
            positive = False
        if not positive:
            raise TransformationError("A numeric step must be finite and positive")
        return
    if isinstance(step, SymbolRef) and step.symbol_id != variable_id:
        symbol = registry.get_symbol(step.symbol_id)
        if symbol is not None and symbol.role == "parameter":
            return
    raise TransformationError("The step must be a positive number or a fixed registered parameter")


def _conditions(difference: Difference) -> tuple[RequiredCondition, ...]:
    order = difference.order
    variable = difference.variable_id
    step = difference.step
    step_label = step.symbol_id if isinstance(step, SymbolRef) else step.value
    conditions = [RequiredCondition(
        "shifted_domain",
        f"The source is defined and finite at {variable} + j*({step_label}), j = 0..{order}.",
    )]
    if isinstance(step, SymbolRef):
        conditions.append(RequiredCondition(
            "fixed_positive_step",
            f"{step.symbol_id} is finite, positive and held fixed across all shifts.",
        ))
    for node in walk_models(difference.expression):
        if isinstance(node, Expectation):
            conditions.append(RequiredCondition(
                "fixed_law_and_integrability",
                f"{node.distribution_id} is held fixed with respect to {variable}. "
                f"Each integrand at j = 0..{order} is integrable under that law.",
                source_node_id=node.node_id,
                random_variable_id=node.random_variable_id,
                distribution_id=node.distribution_id,
            ))
    return tuple(conditions)


def expand_difference(difference: Difference, registry: SymbolTable) -> TransformationResult:
    """Expand Delta_h^k f(x) as sum_j (-1)^(k-j) binom(k,j) f(x+j*h)."""
    order = difference.order
    if type(order) is not int or order not in (1, 2, 3):
        raise TransformationError("Forward difference order must be an integer from 1 to 3")
    _validate(difference, registry)
    _validate_step(difference.step, difference.variable_id, registry)
    _require_shiftable(difference.expression)

    expanded = None
    for multiple in range(order, -1, -1):
        if multiple == 0:
            term = _clone(difference.expression)
        else:
            step = difference.step
            offset = step if multiple == 1 else Mul(factors=[Number(value=str(multiple)), step])
            term = _shift(difference.expression, difference.variable_id, offset)
        coefficient = comb(order, multiple)
        if coefficient != 1:
            term = Mul(factors=[Number(value=str(coefficient)), term])
        if expanded is None:
            expanded = term
        elif (order - multiple) % 2:
            expanded = Sub(left=expanded, right=term)
        else:
            expanded = Add(terms=[expanded, term])

    _validate(expanded, registry)
    return TransformationResult(
        operation="forward_difference",
        parameters={
            "order": order,
            "variable_id": difference.variable_id,
            "step": difference.step.model_dump(mode="json"),
            "expectation_policy": "keep_separate",
        },
        operator_ast=_clone(difference),
        expanded_ast=expanded,
        required_conditions=_conditions(difference),
    )


@dataclass(frozen=True)
class ForwardDifference:
    variable_id: str
    step: Expr
    order: int = 1

    def apply(self, expression: Expr, registry: SymbolTable) -> TransformationResult:
        # Check before constructing the Pydantic node, which coerces booleans and strings.
        if type(self.order) is not int:
            raise TransformationError("Forward difference order must be an integer from 1 to 3")
        return expand_difference(Difference(
            expression=expression, variable_id=self.variable_id, step=self.step, order=self.order,
        ), registry)
