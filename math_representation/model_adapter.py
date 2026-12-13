"""Read-only M0 -> M1 bridge; no LaTeX guessing or mathematical inference."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re

from pydantic import BaseModel, Field, ValidationError

from core.dp_schema import ModelSpec
from .ast_nodes import EquationRecord
from .expression import ExpressionRecord
from .symbols import AssumptionSpec, SymbolSpec, SymbolTable
from .dsl_parser import DSLParseError, parse_equation, parse_expression
from .printer import LatexPrinter


class FieldReport(BaseModel):
    source_field: str
    status: str  # mapped | preserved | partial | unsupported
    reason: str
    record_ids: list[str] = Field(default_factory=list)


class ModelAdapterResult(BaseModel):
    schema_version: str = "1.0"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    project_id: str
    model_id: str
    model_version_id: str
    status: str = "unsupported"
    registry: SymbolTable = Field(default_factory=SymbolTable)
    equations: list[EquationRecord] = Field(default_factory=list)
    expressions: list[ExpressionRecord] = Field(default_factory=list)
    source_model: dict = Field(default_factory=dict)
    source_version: dict = Field(default_factory=dict)
    sources: dict = Field(default_factory=dict)
    reports: list[FieldReport] = Field(default_factory=list)


_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_RESERVED = {"expect", "diff", "derivative", "integral", "inf", "indicator", "infinity"}
_FORMULAS = ("transition_equation", "feasible_action_set", "stage_cost",
             "terminal_cost", "initial_condition")


class ModelToASTAdapter:
    """Map only declared atoms and the existing M1.3 DSL subset.

    Supplementary registry/aliases/DSL interpretations are explicit caller data,
    retained in provenance. Free-text assumptions remain opaque, never proofs.
    EquationRecord lacks project/model/source fields: keep the result envelope.
    """

    def __init__(self, registry: SymbolTable | None = None, *, aliases=None,
                 formula_bindings=None, assumption_dependencies=None):
        self.registry = (registry or SymbolTable()).model_copy(deep=True)
        self.aliases = dict(aliases or {})
        self.formula_bindings = dict(formula_bindings or {})
        self.dependencies = deepcopy(assumption_dependencies or {})

    def adapt(self, model: ModelSpec | dict, *, project_id: str,
              model_version_id: str) -> ModelAdapterResult:
        for label, value in (("project_id", project_id), ("model_version_id", model_version_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label} must be supplied explicitly")
        raw = model.model_dump(mode="json") if isinstance(model, ModelSpec) else deepcopy(model)
        if not isinstance(raw, dict):
            raise TypeError("Expected a real ModelSpec or its JSON object")
        out = ModelAdapterResult(project_id=project_id, model_id=raw.get("model_id", ""),
                                 model_version_id=model_version_id, source_model=raw,
                                 registry=self.registry.model_copy(deep=True))

        def report(path, status, reason, ids=()):
            out.reports.append(FieldReport(source_field=path, status=status,
                                           reason=reason, record_ids=list(ids)))

        if not out.model_id.strip():
            report("model_id", "unsupported", "Missing stable M0 model_id; no UUID generated")
            return out
        if raw.get("schema_version", "1.0") != "1.0":
            report("schema_version", "unsupported", "Only the inspected M0 schema 1.0 is supported")
            return out
        try:
            parsed = ModelSpec.model_validate(raw)
        except ValidationError as exc:
            for error in exc.errors(include_input=False, include_url=False):
                report(".".join(map(str, error["loc"])), "unsupported", error["msg"])
            return out
        aliases = {}
        used_paths = set()

        def source(path, original, **extra):
            return dict(project_id=project_id, model_id=out.model_id,
                        model_version_id=model_version_id, source_field=path,
                        original=deepcopy(original), **extra)

        for group, role in (("states", "state"), ("actions", "decision"),
                            ("disturbances", "random")):
            items = getattr(parsed, group)
            if not items:
                report(group, "partial", "No M0 components supplied")
            for index, item in enumerate(items):
                path = f"{group}[{index}]"
                atom = item.symbol
                sid = atom if _ID.fullmatch(atom) and atom not in _RESERVED else f"m0_{group}_{index}"
                if not atom.strip() or atom in aliases or out.registry.get_symbol(sid):
                    report(path, "unsupported", "Missing/duplicate/conflicting component symbol")
                    continue
                aliases[atom] = sid
                out.registry.symbols.append(SymbolSpec(symbol_id=sid, name=atom, role=role,
                                                       domain=item.domain, description=item.description))
                out.sources[f"symbol:{sid}"] = source(path, item.model_dump(mode="json"))
                report(path, "partial" if item.domain else "mapped",
                       "Component mapped; domain retained verbatim, not interpreted", [sid])
        for atom, sid in self.aliases.items():
            if not atom or not out.registry.get_symbol(sid):
                raise ValueError(f"Alias target is not a registered symbol: {atom!r}")
            if atom in aliases and aliases[atom] != sid:
                raise ValueError(f"Alias conflicts with M0 declaration: {atom!r}")
            aliases[atom] = sid
        # Simultaneous, boundary-aware substitution: never erase time subscripts.
        pattern = re.compile(r"(?<![A-Za-z0-9_])(?:" +
                             "|".join(re.escape(x) for x in sorted(aliases, key=len, reverse=True)) +
                             r")(?![A-Za-z0-9_])") if aliases else None

        for index, item in enumerate(parsed.assumptions):
            path = f"assumptions[{index}]"
            if "assumption_id" not in raw["assumptions"][index]:
                report(path, "unsupported", "Missing original assumption_id; generated M0 default rejected")
                continue
            if any(a.assumption_id == item.assumption_id for a in out.registry.assumptions):
                report(path, "unsupported", "Duplicate assumption ID")
                continue
            out.registry.assumptions.append(AssumptionSpec(
                assumption_id=item.assumption_id, predicate="m0_text", subject_id=out.model_id,
                parameters={"category": item.category, "source": item.source,
                            "original_status": item.status, "note": item.note},
                description=item.statement,
                status={"user_confirmed": "assumed", "derived": "derived"}.get(item.status, "pending")))
            out.sources[f"assumption:{item.assumption_id}"] = source(path, item.model_dump(mode="json"))
            report(path, "partial", "Opaque M0 statement; no machine predicate inferred", [item.assumption_id])

        def formula(path, text, name, original, *, latex=False, relation_only=False, original_id=None):
            used_paths.add(path)
            deps = self.dependencies.get(path, [])
            if not isinstance(deps, list) or any(not isinstance(x, str) for x in deps):
                raise ValueError(f"Invalid assumption dependencies: {path}")
            known = {a.assumption_id for a in out.registry.assumptions}
            if any(x not in known for x in deps):
                report(path, "unsupported", "Unknown assumption dependency")
                return
            explicit = path in self.formula_bindings
            dsl = self.formula_bindings[path] if explicit else text
            if not isinstance(dsl, str):
                raise ValueError(f"DSL binding must be text: {path}")
            if not text.strip():
                report(path, "partial", "Missing original formula; binding cannot invent it")
                return
            if pattern and not explicit:
                dsl = pattern.sub(lambda m: aliases[m[0]], dsl)
            try:
                try:
                    record = parse_equation(dsl, out.registry, name)
                except DSLParseError:
                    if relation_only:
                        raise
                    ast = parse_expression(dsl, out.registry)
                    record = ExpressionRecord(expression_id=path, name=name, ast=ast,
                                              project_id=project_id, model_id=out.model_id,
                                              model_version_id=model_version_id,
                                              display_latex=LatexPrinter(out.registry).render(ast))
            except DSLParseError as exc:
                report(path, "unsupported", str(exc))
                return
            record.raw_text = None if latex else text
            record.raw_latex = text if latex else None
            record.assumption_ids = list(deps)
            record.model_version_id = model_version_id
            if isinstance(record, EquationRecord):
                record.equation_id = original_id or path
                rid = record.equation_id
                out.equations.append(record)
                key = f"equation:{path}"
            else:
                rid = record.expression_id
                out.expressions.append(record)
                key = f"expression:{path}"
            out.sources[key] = source(path, original, record_id=rid, dsl=dsl,
                                      interpretation="caller_dsl" if explicit else "M1_DSL_with_atom_aliases",
                                      assumption_ids=list(deps))
            report(path, "partial" if explicit else "mapped",
                   "Caller interpretation retained; equivalence to original not proven" if explicit
                   else "Parsed and validated with M1.3; no implicit assumption dependencies", [rid])

        for path in _FORMULAS:
            formula(path, getattr(parsed, path), path, raw.get(path),
                    relation_only=path in {"transition_equation", "feasible_action_set"})
        for index, item in enumerate(parsed.constraints):
            if "constraint_id" not in raw["constraints"][index]:
                report(f"constraints[{index}]", "unsupported", "Missing original constraint_id")
                continue
            formula(f"constraints[{index}].expression", item.expression, item.name,
                    item.model_dump(mode="json"), relation_only=True, original_id=item.constraint_id)
        for index, item in enumerate(parsed.equations):
            if "equation_id" not in raw["equations"][index]:
                report(f"equations[{index}]", "unsupported", "Missing original equation_id")
                continue
            formula(f"equations[{index}].latex", item.latex, item.name,
                    item.model_dump(mode="json"), latex=True, relation_only=True, original_id=item.equation_id)
        for path in set(self.formula_bindings) | set(self.dependencies):
            if path not in used_paths:
                raise ValueError(f"Unknown formula source field: {path}")
        semantic = {"objective", "time_structure", "information_structure"}
        for path in ModelSpec.model_fields:
            if path not in raw:
                report(path, "partial", "Absent in input; M0 default used only for inspection")
            elif path in semantic:
                report(path, "partial", "Preserved as M0 metadata; no M1 semantic translation")
            elif path not in {*_FORMULAS, "states", "actions", "disturbances", "assumptions", "equations", "constraints"}:
                report(path, "preserved", "Retained in source_model")
        out.sources["adapter_configuration"] = dict(
            registry=self.registry.model_dump(mode="json"), aliases=self.aliases,
            formula_bindings=self.formula_bindings, assumption_dependencies=self.dependencies)
        meaningful = bool(out.registry.symbols or out.registry.assumptions or out.equations or out.expressions)
        out.status = "partial" if meaningful else "unsupported"
        if meaningful and all(r.status in {"mapped", "preserved"} for r in out.reports):
            out.status = "mapped"
        return out

    def load_version(self, project_id: str, model_version_id: str, *, repository=None):
        """Use existing public repository APIs; never initialize/migrate/write DB."""
        if repository is None:
            from storage import repository
        matches = [v for v in repository.list_model_versions(project_id)
                   if v["model_version_id"] == model_version_id]
        if len(matches) != 1:
            raise ValueError("Version not uniquely owned by the requested project")
        raw = repository.load_model_version(model_version_id)
        if raw is None or raw.get("model_id") != matches[0]["model_id"]:
            raise ValueError("Missing model or version/model identity mismatch")
        out = self.adapt(raw, project_id=project_id, model_version_id=model_version_id)
        out.source_version = deepcopy(matches[0])
        return out


if __name__ == "__main__":
    print("M1.5 ModelToASTAdapter: Python API; read-only, partial/unsupported reports.")
