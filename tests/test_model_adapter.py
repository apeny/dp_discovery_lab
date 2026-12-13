"""Integration fixtures use the actual M0 factory and SQLite repository."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core.dp_schema import ModelSpec, Component, make_scarf_example
from math_representation.model_adapter import ModelToASTAdapter, ModelAdapterResult
from math_representation.symbols import SymbolTable, SymbolSpec, FunctionSpec
from math_representation.validator import validate_expression
from math_representation.printer import LatexPrinter


class ModelAdapterTests(unittest.TestCase):
    def adapt(self, model, adapter=None):
        return (adapter or ModelToASTAdapter()).adapt(model, project_id="project-1", model_version_id="version-1")

    def test_full_real_scarf_preserves_every_field_and_reports_limits(self):
        model = make_scarf_example()
        before = model.model_dump(mode="json")
        result = self.adapt(model)
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.source_model, before)
        self.assertEqual(model.model_dump(mode="json"), before)
        self.assertEqual([s.role for s in result.registry.symbols], ["state", "decision", "random"])
        self.assertEqual(len(result.registry.assumptions), 5)
        self.assertEqual(len(result.equations), 1)  # actual nonnegative-order constraint
        self.assertEqual(result.equations[0].raw_text, model.constraints[0].expression)
        reports = {r.source_field: r for r in result.reports}
        for field in ("transition_equation", "stage_cost", "terminal_cost", "feasible_action_set", "equations[0].latex"):
            self.assertEqual(reports[field].status, "unsupported")
        for field in before:
            self.assertTrue(any(r.source_field == field or r.source_field.startswith(field + "[")
                                for r in result.reports), field)
        self.assertEqual(ModelAdapterResult.model_validate_json(result.model_dump_json()), result)
        self.assertIsNotNone(__import__("datetime").datetime.fromisoformat(result.created_at).tzinfo)

    def test_explicit_scarf_enrichment_preserves_raw_and_dependency(self):
        model = make_scarf_example()
        reg = SymbolTable(symbols=[SymbolSpec(symbol_id=s, name=s, role="parameter", domain="")
                                   for s in ("K", "c", "next_x")],
                          functions=[FunctionSpec(function_id="L", name="L", argument_symbol_ids=["y_t"])])
        adapter = ModelToASTAdapter(reg, aliases={"x_{t+1}": "next_x"},
                                   formula_bindings={"stage_cost": "K*indicator(y_t>x_t)+c*(y_t-x_t)+L(y_t)"},
                                   assumption_dependencies={"stage_cost": [model.assumptions[-1].assumption_id]})
        out = self.adapt(model, adapter)
        self.assertTrue(any(e.raw_text == model.transition_equation for e in out.equations))
        expr = out.expressions[0]
        self.assertEqual(expr.raw_text, model.stage_cost)
        self.assertEqual(expr.assumption_ids, [model.assumptions[-1].assumption_id])
        self.assertEqual((expr.project_id, expr.model_id, expr.model_version_id),
                         ("project-1", model.model_id, "version-1"))
        self.assertEqual(out.sources["expression:stage_cost"]["interpretation"], "caller_dsl")
        self.assertTrue(LatexPrinter(out.registry).render(expr.ast))
        for root in out.equations + out.expressions:
            self.assertTrue(validate_expression(root, out.registry)["valid"])
        self.assertEqual(reg, adapter.registry)  # caller declaration never extended in place

    def test_missing_model_id_never_generates_identity(self):
        out = self.adapt({"name": "incomplete"})
        self.assertEqual(out.model_id, "")
        self.assertEqual(out.status, "unsupported")
        self.assertEqual(out.reports[0].source_field, "model_id")

    def test_missing_fields_and_invalid_schema(self):
        out = self.adapt({"model_id": "m"})
        self.assertTrue(any(r.source_field == "states" and r.status == "partial" for r in out.reports))
        for raw in ({"model_id": "m", "objective": "invalid"},
                    {"model_id": "m", "new_field": "retain me"},
                    {"model_id": "m", "constraints": [{"name": "bad"}]}):
            with self.subTest(raw=raw):
                result = self.adapt(raw)
                self.assertEqual(result.status, "unsupported")
                self.assertEqual(result.source_model, raw)
                self.assertTrue(result.reports)

    def test_unknown_expressions_and_constraints_are_not_dropped(self):
        model = make_scarf_example()
        model.stage_cost = "mystery(x_t)"
        model.constraints[0].expression = "x_t < y_t < 10"
        out = self.adapt(model)
        reports = {r.source_field: r for r in out.reports}
        self.assertEqual(reports["stage_cost"].status, "unsupported")
        self.assertIn("Unknown function", reports["stage_cost"].reason)
        self.assertEqual(reports["constraints[0].expression"].status, "unsupported")
        self.assertEqual(out.source_model["constraints"][0]["expression"], "x_t < y_t < 10")

    def test_symbol_boundaries_and_time_atoms_do_not_collapse(self):
        model = ModelSpec(model_id="m", states=[Component(name="x", symbol="x_t")],
                          disturbances=[Component(name="d", symbol="D_{t+1}")],
                          stage_cost="D_{t+1} + x_t", transition_equation="x_{t+1} = x_t")
        out = self.adapt(model)
        self.assertEqual(out.expressions[0].ast.terms[0].symbol_id, "m0_disturbances_0")
        self.assertTrue(any(r.source_field == "transition_equation" and r.status == "unsupported" for r in out.reports))
        model.stage_cost = "D_{t+1}extra"
        self.assertFalse(self.adapt(model).expressions)

    def test_assumptions_are_opaque_and_pending_not_inferred_convex(self):
        model = make_scarf_example()
        out = self.adapt(model)
        for a, original in zip(out.registry.assumptions, model.assumptions):
            self.assertEqual(a.predicate, "m0_text")
            self.assertEqual(a.description, original.statement)
            self.assertEqual(a.status, "pending")
            self.assertEqual(a.parameters["original_status"], "proposed")
        self.assertFalse(out.equations[0].assumption_ids)
        adapter = ModelToASTAdapter(assumption_dependencies={"constraints[0].expression": ["missing"]})
        self.assertFalse(self.adapt(model, adapter).equations)

    def test_duplicate_and_missing_components_reported(self):
        model = ModelSpec(model_id="m", states=[Component(name="a", symbol="x"),
                                                Component(name="b", symbol="x"), Component(name="empty")])
        out = self.adapt(model)
        self.assertEqual(len(out.registry.symbols), 1)
        self.assertEqual(sum(r.status == "unsupported" for r in out.reports), 2)

    def test_latex_equation_metadata_and_stable_id(self):
        model = make_scarf_example()
        model.equations[0].latex = "x_t = y_t"
        out = self.adapt(model)
        eq = out.equations[-1]
        self.assertEqual(eq.equation_id, model.equations[0].equation_id)
        self.assertEqual(eq.raw_latex, "x_t = y_t")
        self.assertIsNone(eq.raw_text)
        src = out.sources["equation:equations[0].latex"]
        self.assertEqual(src["original"], model.equations[0].model_dump(mode="json"))
        self.assertEqual(src["project_id"], "project-1")

    def test_bad_configuration_rejected_without_silent_ignore(self):
        model = make_scarf_example()
        for adapter in (ModelToASTAdapter(aliases={"x": "missing"}),
                        ModelToASTAdapter(formula_bindings={"typo": "0"}),
                        ModelToASTAdapter(assumption_dependencies={"typo": []})):
            with self.subTest(adapter=adapter), self.assertRaises(ValueError):
                self.adapt(model, adapter)
        with self.assertRaises(ValueError):
            ModelToASTAdapter().adapt(model, project_id="", model_version_id="v")

    def test_real_repository_two_versions_and_project_ownership(self):
        from storage import database, repository
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "fixture.sqlite3"
            with patch.object(database, "DB_PATH", db):
                database.init_db()
                project = repository.create_project("M1.5 integration")
                other = repository.create_project("other")
                model = make_scarf_example()
                v1, created = repository.save_model_version(project, model)
                self.assertTrue(created)
                model.stage_cost = "0"
                v2, _ = repository.save_model_version(project, model)
                snapshot = db.read_bytes()
                a = ModelToASTAdapter()
                old = a.load_version(project, v1)
                new = a.load_version(project, v2)
                self.assertNotEqual(old.source_model["stage_cost"], new.source_model["stage_cost"])
                self.assertEqual(old.model_version_id, v1)
                self.assertEqual(new.model_version_id, v2)
                self.assertEqual(new.source_version["revision"], 2)
                self.assertEqual(old.source_version["model_id"], model.model_id)
                self.assertEqual(new.expressions[0].model_version_id, v2)
                with self.assertRaises(ValueError):
                    a.load_version(other, v1)
                with self.assertRaises(ValueError):
                    a.load_version(project, "missing")
                self.assertEqual(db.read_bytes(), snapshot)

    def test_repository_identity_mismatch_rejected(self):
        from unittest.mock import Mock
        repo = Mock()
        repo.list_model_versions.return_value = [{"model_version_id": "v", "model_id": "m"}]
        repo.load_model_version.return_value = {"model_id": "different"}
        with self.assertRaises(ValueError):
            ModelToASTAdapter().load_version("p", "v", repository=repo)

    def test_missing_nested_ids_are_not_synthesized_and_future_schema_rejected(self):
        raw = make_scarf_example().model_dump(mode="json")
        for group, key in (("constraints", "constraint_id"), ("equations", "equation_id"),
                           ("assumptions", "assumption_id")):
            for item in raw[group]:
                del item[key]
        out = self.adapt(raw)
        self.assertFalse(out.registry.assumptions)
        self.assertFalse(out.equations)
        self.assertTrue(any("Missing original" in r.reason for r in out.reports))
        raw["schema_version"] = "2.0"
        self.assertEqual(self.adapt(raw).status, "unsupported")


if __name__ == "__main__":
    unittest.main()
