"""Build and persist versioned transformation experiments, separate from execution."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, Field, JsonValue

from .ast_nodes import Difference, EquationRecord, Expr, SymbolRef
from .expression import ExpressionRecord
from .printer import LatexPrinter
from .symbols import SymbolTable
from .transformations import RequiredCondition, Transformation


class ExperimentTransformation(BaseModel):
    operation: str
    parameters: dict[str, JsonValue]
    required_conditions: list[RequiredCondition]
    operator_form: ExpressionRecord
    expanded_form: ExpressionRecord


class MathExperiment(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    experiment_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_reference: str
    source_equation: EquationRecord | None = None
    original: ExpressionRecord
    registry: SymbolTable
    results: list[ExperimentTransformation]


def _render(printer: LatexPrinter, ast: Expr) -> str:
    if isinstance(ast, Difference):
        # Group the complete operand and show the variable alongside the step.
        step = printer.render(ast.step)
        variable = printer.render(SymbolRef(symbol_id=ast.variable_id))
        order = f"^{{{ast.order}}}" if ast.order != 1 else ""
        return rf"\Delta_{{{step},{variable}}}{order}\left[{printer.render(ast.expression)}\right]"
    return printer.render(ast)


def _record(source: ExpressionRecord, ast: Expr, parent_id: str, operation: str,
            form: str, printer: LatexPrinter) -> ExpressionRecord:
    return ExpressionRecord(
        expression_id=str(uuid4()),
        name=f"{source.name} ({form})",
        ast=ast,
        display_latex=_render(printer, ast),
        project_id=source.project_id,
        model_id=source.model_id,
        model_version_id=source.model_version_id,
        source_kind="transformation",
        parent_expression_ids=[parent_id],
        transformation_rule_id=operation,
        assumption_ids=list(source.assumption_ids),
    )


def run_experiment(
    source: ExpressionRecord,
    registry: SymbolTable,
    transformations: Iterable[Transformation],
    *,
    source_reference: str,
    source_equation: EquationRecord | None = None,
) -> MathExperiment:
    """Collect transformations of the same source without writing any files."""
    if not all(value.strip() for value in (source.project_id, source.model_id, source.model_version_id,
                                           source.expression_id, source_reference)):
        raise ValueError("An experiment requires source, project, model and model version identities")
    original = source.model_copy(deep=True)
    snapshot = registry.model_copy(deep=True)
    printer = LatexPrinter(snapshot)
    if original.display_latex is None:
        original.display_latex = printer.render(original.ast)

    results = []
    for transformation in transformations:
        result = transformation.apply(original.ast, snapshot)
        operator = _record(original, result.operator_ast, original.expression_id,
                           result.operation, "operator", printer)
        expanded = _record(original, result.expanded_ast, operator.expression_id,
                           result.operation, "expanded", printer)
        results.append(ExperimentTransformation(
            operation=result.operation,
            parameters=result.parameters,
            required_conditions=list(result.required_conditions),
            operator_form=operator,
            expanded_form=expanded,
        ))
    if not results:
        raise ValueError("An experiment requires at least one transformation")
    return MathExperiment(
        source_reference=source_reference,
        source_equation=source_equation.model_copy(deep=True) if source_equation is not None else None,
        original=original,
        registry=snapshot,
        results=results,
    )


def save_experiment(experiment: MathExperiment, destination: str | Path) -> Path:
    """Create a UTF-8 JSON file exclusively. An existing file is an error."""
    path = Path(destination)
    payload = experiment.model_dump_json(indent=2) + "\n"
    stream = path.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(payload)
    except OSError:
        # This path was exclusively created by this call. Discard incomplete JSON.
        path.unlink(missing_ok=True)
        raise
    return path
