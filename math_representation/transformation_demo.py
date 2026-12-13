"""CLI for the forward differences of the M1 Scarf auxiliary function."""

from __future__ import annotations

import argparse
from pathlib import Path

from .ast_nodes import SymbolRef
from .experiments import run_experiment, save_experiment
from .expression import ExpressionRecord
from .printer import LatexPrinter
from .scarf_examples import build_auxiliary_equation, build_scarf_registry
from .transformations import ForwardDifference


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--order", choices=(1, 2, 3), type=int,
                        help="show only this order (default: all three)")
    parser.add_argument("--output", type=Path,
                        help="new JSON path (default: a unique file in the current directory)")
    args = parser.parse_args(argv)

    registry = build_scarf_registry()
    equation = build_auxiliary_equation()
    source = ExpressionRecord(
        expression_id=f"{equation.equation_id}.rhs",
        name=equation.name,
        ast=equation.relation.right,
        project_id="demo-scarf-project",
        model_id="demo-scarf-inventory",
        model_version_id="scarf-ast-fixture-v1",
        source_kind="m1_scarf_fixture",
        assumption_ids=list(equation.assumption_ids),
    )
    orders = (args.order,) if args.order is not None else (1, 2, 3)
    experiment = run_experiment(
        source,
        registry,
        [ForwardDifference("y", SymbolRef(symbol_id="h"), order) for order in orders],
        source_reference="math_representation.scarf_examples.build_auxiliary_equation:E02.relation.right",
        source_equation=equation,
    )
    destination = args.output or Path(f"scarf-forward-differences-{experiment.experiment_id}.json")
    try:
        save_experiment(experiment, destination)
    except FileExistsError:
        parser.error(f"output already exists: {destination}")
    except OSError as exc:
        parser.error(f"could not save experiment: {exc}")

    print(f"Scarf auxiliary equation ({source.model_version_id}):")
    print(LatexPrinter(registry).render_equation(equation))
    for result in experiment.results:
        print(f"\nOrder {result.parameters['order']}")
        print(f"  Operator: {result.operator_form.display_latex}")
        print(f"  Expanded: {result.expanded_form.display_latex}")
        for condition in result.required_conditions:
            print(f"  Requires: {condition.statement}")
    print(f"\nSaved JSON: {destination.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
