import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from math_representation.ast_nodes import (
    Add, Expectation, FunctionCall, Mul, Number, Pow, Sub, SymbolRef,
)
from math_representation.experiments import MathExperiment, run_experiment, save_experiment
from math_representation.expression import ExpressionRecord
from math_representation.parser import parse_expression
from math_representation.scarf_examples import build_auxiliary_equation, build_scarf_registry
from math_representation.transformations import (
    ForwardDifference, TransformationError, expand_difference, shift_expression,
)
from math_representation.validator import validate_expression, walk_models


def evaluate_fixture(ast, values):
    """Exact evaluation for a two-point demand and polynomial test functions."""
    match ast:
        case Number(value=text):
            return Fraction(text)
        case SymbolRef(symbol_id=symbol):
            return values[symbol]
        case Add(terms=terms):
            return sum(evaluate_fixture(term, values) for term in terms)
        case Sub(left=left, right=right):
            return evaluate_fixture(left, values) - evaluate_fixture(right, values)
        case Mul(factors=factors):
            result = Fraction(1)
            for factor in factors:
                result *= evaluate_fixture(factor, values)
            return result
        case Pow(base=base, exponent=exponent):
            return evaluate_fixture(base, values) ** int(evaluate_fixture(exponent, values))
        case FunctionCall(function_id="L", arguments=[y]):
            return evaluate_fixture(y, values) ** 2
        case FunctionCall(function_id="V", arguments=[n, y]):
            return evaluate_fixture(n, values) + evaluate_fixture(y, values) ** 3
        case Expectation(integrand=integrand, random_variable_id="D", distribution_id="mu_D"):
            return sum(evaluate_fixture(integrand, values | {"D": d}) for d in (0, 2)) / 2
    raise AssertionError(f"Unexpected fixture node: {ast}")


class ForwardDifferenceTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_scarf_registry()
        self.step = SymbolRef(symbol_id="h")

    def test_numeric_cubic_all_orders_from_existing_dsl(self):
        # f(2), f(4), f(6), f(8) are 8, 64, 216, 512.
        for order, expected in enumerate((56, 96, 48), start=1):
            with self.subTest(order=order):
                operator = parse_expression(f"diff(y^3,y,2,{order})", self.registry)
                result = expand_difference(operator, self.registry)
                self.assertEqual(result.operator_ast.order, order)
                self.assertEqual(evaluate_fixture(result.expanded_ast, {"y": 2}), expected)
                self.assertEqual([c.code for c in result.required_conditions], ["shifted_domain"])

    def test_scarf_orders_keep_expectations_and_match_exact_finite_differences(self):
        original = build_auxiliary_equation().relation.right
        snapshot = original.model_dump()
        source_expectation = next(n for n in walk_models(original) if isinstance(n, Expectation))
        values = {"y": 4, "h": 1, "n": 3, "c": 2, "alpha": Fraction(1, 2)}
        # The fixture gives G(4), G(5), G(6), G(7) = 43, 74, 119, 181.
        for order, expected in enumerate((31, 14, 3), start=1):
            with self.subTest(order=order):
                result = ForwardDifference("y", self.step, order).apply(original, self.registry)
                self.assertEqual(evaluate_fixture(result.expanded_ast, values), expected)
                expectations = [n for n in walk_models(result.expanded_ast) if isinstance(n, Expectation)]
                self.assertEqual(len(expectations), order + 1)
                for node in expectations:
                    self.assertEqual((node.random_variable_id, node.distribution_id), ("D", "mu_D"))
                    self.assertEqual(node.integrand.function_id, "V")
                    self.assertEqual(evaluate_fixture(node.integrand.arguments[0], values), 2)
                for ast in (result.operator_ast, result.expanded_ast):
                    self.assertTrue(validate_expression(ast, self.registry)["valid"])
                conditions = {c.code: c for c in result.required_conditions}
                self.assertIn("fixed_positive_step", conditions)
                law = conditions["fixed_law_and_integrability"]
                self.assertEqual(law.source_node_id, source_expectation.node_id)
                self.assertEqual(law.distribution_id, "mu_D")
                self.assertIn(f"0..{order}", law.statement)
        self.assertEqual(original.model_dump(), snapshot)

    def test_shift_reaches_free_arguments_inside_expectation(self):
        source = parse_expression("expect(V(n-1,y-D),D,mu_D)", self.registry)
        shifted = shift_expression(source, "y", self.step, self.registry)
        self.assertEqual((shifted.random_variable_id, shifted.distribution_id), ("D", "mu_D"))
        self.assertEqual(evaluate_fixture(shifted, {"y": 4, "h": 2, "n": 3}),
                         evaluate_fixture(source, {"y": 6, "n": 3}))
        self.assertIsInstance(source.integrand.arguments[1].left, SymbolRef)

    def test_shift_respects_binder_and_rejects_capture(self):
        source = parse_expression("D + expect(y-D,D,mu_D)", self.registry)
        shifted = shift_expression(source, "D", self.step, self.registry)
        self.assertEqual(evaluate_fixture(shifted, {"D": 9, "y": 4, "h": 2}), 14)
        with self.assertRaisesRegex(TransformationError, "capture"):
            shift_expression(source, "y", SymbolRef(symbol_id="D"), self.registry)

    def test_shift_reaches_indicator_condition_and_substitutes_once(self):
        source = parse_expression("indicator(y > x)", self.registry)
        result = shift_expression(source, "y", SymbolRef(symbol_id="y"), self.registry)
        self.assertEqual([term.symbol_id for term in result.condition.left.terms], ["y", "y"])
        self.assertEqual(result.condition.right.symbol_id, "x")
        self.assertIsInstance(source.condition.left, SymbolRef)

    def test_unknown_symbols_and_nested_calculus_are_rejected(self):
        with self.assertRaisesRegex(TransformationError, "unknown"):
            ForwardDifference("y", self.step).apply(SymbolRef(symbol_id="unknown"), self.registry)
        with self.assertRaisesRegex(TransformationError, "Unknown shift variable"):
            shift_expression(self.step, "unknown", self.step, self.registry)
        derivative = parse_expression("derivative(L(y),y)", self.registry)
        with self.assertRaisesRegex(TransformationError, "Derivative"):
            ForwardDifference("y", self.step).apply(derivative, self.registry)

    def test_rejects_invalid_orders_and_nonconstant_steps(self):
        source = SymbolRef(symbol_id="y")
        for order in (0, 4, True, "2"):
            with self.subTest(order=order), self.assertRaises(TransformationError):
                ForwardDifference("y", self.step, order).apply(source, self.registry)
        for step in (Number(value="0"), Number(value="-1/2"), Number(value="NaN"),
                     SymbolRef(symbol_id="y"), SymbolRef(symbol_id="D"),
                     parse_expression("h*y", self.registry)):
            with self.subTest(step=step), self.assertRaises(TransformationError):
                ForwardDifference("y", step).apply(source, self.registry)

    def test_result_trees_do_not_share_nodes_with_input_or_each_other(self):
        original = build_auxiliary_equation().relation.right
        result = ForwardDifference("y", self.step, 3).apply(original, self.registry)
        expanded = [node.node_id for node in walk_models(result.expanded_ast)]
        self.assertEqual(len(expanded), len(set(expanded)))
        self.assertTrue(set(expanded).isdisjoint(node.node_id for node in walk_models(original)))
        self.assertTrue(set(expanded).isdisjoint(node.node_id for node in walk_models(result.operator_ast)))
        self.step.symbol_id = "changed"
        self.assertEqual(result.operator_ast.step.symbol_id, "h")


class ExperimentTests(unittest.TestCase):
    def test_json_round_trip_retains_versions_original_and_expression_ancestry(self):
        registry = build_scarf_registry()
        equation = build_auxiliary_equation()
        source = ExpressionRecord(
            expression_id="my-expression",
            name=equation.name,
            ast=equation.relation.right,
            raw_text="source formula",
            project_id="my-project",
            model_id="my-model",
            model_version_id="my-version-7",
            assumption_ids=equation.assumption_ids,
        )
        experiment = run_experiment(
            source, registry, [ForwardDifference("y", SymbolRef(symbol_id="h"), 2)],
            source_reference="model revision 7, auxiliary equation RHS", source_equation=equation,
        )
        source.model_version_id = "my-version-8"
        registry.assumptions.clear()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "record.json"
            save_experiment(experiment, path)
            payload = path.read_bytes()
            with self.assertRaises(FileExistsError):
                save_experiment(experiment, path)
            self.assertEqual(path.read_bytes(), payload)
        restored = MathExperiment.model_validate_json(payload)
        self.assertEqual(restored, experiment)
        self.assertIsNotNone(restored.created_at.utcoffset())
        self.assertEqual(restored.original.raw_text, "source formula")
        self.assertEqual(restored.source_equation.raw_latex, equation.raw_latex)
        self.assertEqual(restored.source_reference, "model revision 7, auxiliary equation RHS")
        result = restored.results[0]
        self.assertEqual(result.parameters["order"], 2)
        self.assertEqual(result.operator_form.parent_expression_ids, ["my-expression"])
        self.assertEqual(result.expanded_form.parent_expression_ids, [result.operator_form.expression_id])
        for record in (restored.original, result.operator_form, result.expanded_form):
            self.assertEqual((record.project_id, record.model_id, record.model_version_id),
                             ("my-project", "my-model", "my-version-7"))
            self.assertEqual(record.assumption_ids, equation.assumption_ids)
        self.assertTrue(any(a.assumption_id == "A06" for a in restored.registry.assumptions))

    def test_cli_module_outputs_all_orders_and_saves_real_json(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "scarf.json"
            command = [sys.executable, "-B", "-m", "math_representation.transformation_demo",
                       "--output", str(output)]
            completed = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=15)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            for order in (1, 2, 3):
                self.assertIn(f"Order {order}", completed.stdout)
            self.assertEqual(completed.stdout.count("Operator:"), 3)
            self.assertEqual(completed.stdout.count("Expanded:"), 3)
            experiment = MathExperiment.model_validate_json(output.read_bytes())
            self.assertEqual([r.parameters["order"] for r in experiment.results], [1, 2, 3])
            self.assertEqual(experiment.original.model_version_id, "scarf-ast-fixture-v1")
            self.assertEqual(experiment.source_equation.equation_id, "E02")


if __name__ == "__main__":
    unittest.main()
