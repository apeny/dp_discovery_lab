"""Conservative, optional SymPy bridge. No text-to-code parsing.

Public conversions carry registry snapshots and source ASTs. Algebraic
normalization is not a lossless syntactic round trip; source node IDs survive
in provenance, not necessarily in the newly generated tree.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from fractions import Fraction
import re

from .ast_nodes import Number, SymbolRef, Add, Sub, Mul, Pow, Neg, FunctionCall
from .symbols import SymbolTable
from .validator import validate_expression


class UnsupportedExpression(ValueError):
    """Input/result is outside the explicitly supported subset."""


def _sympy():
    try:
        import sympy
    except ImportError as exc:
        raise ImportError('M1.4 requires optional sympy==1.14.0') from exc
    return sympy


@dataclass
class SympyConversion:
    expression: object
    metadata: dict


@dataclass
class AdapterResult:
    ast: object
    metadata: dict


@dataclass
class EquivalenceResult:
    status: str  # equal | unknown | unsupported; never asserts inequality
    reason: str
    metadata: dict = field(default_factory=dict)


_DOMAINS = {
    'real': {'real': True}, 'integer': {'integer': True},
    'nonnegative_integer': {'integer': True, 'nonnegative': True},
    'nonnegative_real': {'real': True, 'nonnegative': True},
    'positive_real': {'real': True, 'positive': True},
    # Bounds (0,1) remain metadata; only the sound positive-real part is used.
    'open_unit_interval': {'real': True, 'positive': True},
}
_NUMBER = re.compile(r'[+-]?(?:(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[0-9]+/[0-9]+)\Z')


class SympyAdapter:
    """Snapshot a SymbolTable; predicates/statuses remain uninterpreted metadata.

    Only exact scalar algebra is supported. Registered functions are opaque
    ordinary functions, never Python callables or built-in SymPy functions.
    Raw SymPy input is a trusted in-process object, not an untrusted plugin.
    """

    def __init__(self, registry: SymbolTable):
        self._registry = registry.model_copy(deep=True)
        self._symbols = self._functions = None

    def _setup(self):
        sp = _sympy()
        if self._symbols is None:
            self._symbols = {s.symbol_id: sp.Symbol(s.symbol_id, **_DOMAINS.get(s.domain, {}))
                             for s in self._registry.symbols}
            self._functions = {f.function_id: sp.Function('__m14_function_' + f.function_id)
                               for f in self._registry.functions}
        return sp

    def _metadata(self, operation, sources=(), previous=None, **details):
        meta = deepcopy(previous) if previous is not None else {
            'schema_version': 1,
            'registry': self._registry.model_dump(mode='json'),
            'source_asts': [x.model_dump(mode='json') for x in sources],
            'provenance': [],
        }
        meta['provenance'].append({
            'operation': operation, 'timestamp': datetime.now(timezone.utc).isoformat(),
            'sympy_version': self._setup().__version__, **details,
        })
        return meta

    def _check_ast(self, root):
        stack = [(root, 1)]
        count = 0
        while stack:
            node, depth = stack.pop()
            count += 1
            if count > 2048 or depth > 64:
                raise UnsupportedExpression('AST size/depth limit exceeded')
            if type(node) not in (Number, SymbolRef, Add, Sub, Mul, Pow, Neg, FunctionCall):
                raise UnsupportedExpression(f'Unsupported AST node: {type(node).__name__}')
            for name in type(node).model_fields:
                value = getattr(node, name)
                for child in value if isinstance(value, list) else [value]:
                    if hasattr(type(child), 'model_fields'):
                        stack.append((child, depth + 1))
        report = validate_expression(root, self._registry)
        if not report['valid']:
            raise UnsupportedExpression('; '.join(report['errors']))

    def _number(self, text):
        # Fraction parses only validated decimal/rational literals; no sympify(str).
        if len(text) > 256 or not _NUMBER.fullmatch(text):
            raise UnsupportedExpression('Invalid exact numeric literal')
        exponent = re.search(r'[eE]([+-]?[0-9]+)', text)
        if exponent and abs(int(exponent[1])) > 1000:
            raise UnsupportedExpression('Numeric exponent limit exceeded')
        try:
            value = Fraction(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise UnsupportedExpression('Invalid rational literal') from exc
        return self._setup().Rational(value.numerator, value.denominator)

    def _to(self, node):
        sp = self._setup()
        cls = type(node)
        if cls is Number:
            return self._number(node.value)
        if cls is SymbolRef:
            return self._symbols[node.symbol_id]
        if cls is Add:
            return sp.Add(*(self._to(x) for x in node.terms), evaluate=False)
        if cls is Sub:
            return sp.Add(self._to(node.left), sp.Mul(-1, self._to(node.right), evaluate=False), evaluate=False)
        if cls is Mul:
            return sp.Mul(*(self._to(x) for x in node.factors), evaluate=False)
        if cls is Neg:
            return sp.Mul(-1, self._to(node.expression), evaluate=False)
        if cls is Pow:
            return sp.Pow(self._to(node.base), self._to(node.exponent), evaluate=False)
        return self._functions[node.function_id](*(self._to(x) for x in node.arguments))

    def to_sympy(self, ast):
        previous = None
        if isinstance(ast, AdapterResult):
            previous = ast.metadata
            if previous.get('registry') != self._registry.model_dump(mode='json'):
                raise UnsupportedExpression('Result registry mismatch')
            ast = ast.ast
        self._check_ast(ast)
        return SympyConversion(self._to(ast), self._metadata('to_sympy', [ast], previous))

    def _from(self, expr, depth=1, budget=None):
        sp = self._setup()
        budget = [2048] if budget is None else budget
        budget[0] -= 1
        if depth > 64 or budget[0] < 0:
            raise UnsupportedExpression('SymPy size/depth limit exceeded')
        convert = lambda x: self._from(x, depth + 1, budget)
        if isinstance(expr, sp.Rational):
            return Number(value=str(expr))
        if type(expr) is sp.Symbol:
            for key, symbol in self._symbols.items():
                if expr == symbol:
                    return SymbolRef(symbol_id=key)
            raise UnsupportedExpression('Unknown symbol or incompatible assumptions')
        if type(expr) is sp.Add:
            return Add(terms=[convert(x) for x in expr.args])
        if type(expr) is sp.Mul:
            return Mul(factors=[convert(x) for x in expr.args])
        if type(expr) is sp.Pow:
            return Pow(base=convert(expr.base), exponent=convert(expr.exp))
        for key, function in self._functions.items():
            if getattr(expr, 'func', None) == function:
                return FunctionCall(function_id=key, arguments=[convert(x) for x in expr.args])
        raise UnsupportedExpression(f'Unsupported SymPy node: {type(expr).__name__}')

    def from_sympy(self, expression):
        self._setup()
        previous = None
        if isinstance(expression, SympyConversion):
            previous = expression.metadata
            if previous.get('registry') != self._registry.model_dump(mode='json'):
                raise UnsupportedExpression('Conversion registry mismatch')
            expression = expression.expression
        ast = self._from(expression)
        self._check_ast(ast)
        return AdapterResult(ast, self._metadata('from_sympy', previous=previous,
                             source_sympy=self._setup().srepr(expression),
                             output_ast=ast.model_dump(mode='json')))

    def _transform(self, ast, operation, variable_id=None, order=None):
        converted = self.to_sympy(ast)
        sp = self._setup()
        try:
            if operation == 'differentiate':
                if type(order) is not int or not 1 <= order <= 3:
                    raise UnsupportedExpression('Derivative order must be an integer in 1..3')
                if variable_id not in self._symbols:
                    raise UnsupportedExpression('Unknown differentiation variable')
                # The registry declares no smoothness for opaque functions.
                if converted.expression.has(sp.Function):
                    raise UnsupportedExpression('Function differentiability is not declared')
                result = sp.diff(converted.expression, self._symbols[variable_id], order)
            else:
                result = getattr(sp, operation)(converted.expression)
            ast_result = self._from(result)
            self._check_ast(ast_result)
        except (ValueError, TypeError, NotImplementedError) as exc:
            if isinstance(exc, UnsupportedExpression):
                raise
            raise UnsupportedExpression(f'{operation} could not produce supported algebra') from exc
        return AdapterResult(ast_result, self._metadata(
            operation, previous=converted.metadata, variable_id=variable_id, order=order,
            output_ast=ast_result.model_dump(mode='json'),
            domain_policy='formal algebra on original domain; source exclusions remain applicable'))

    def simplify(self, ast):
        return self._transform(ast, 'simplify')

    def expand(self, ast):
        return self._transform(ast, 'expand')

    def factor(self, ast):
        return self._transform(ast, 'factor')

    def differentiate(self, ast, variable_id, order=1):
        return self._transform(ast, 'differentiate', variable_id, order)

    def equivalent(self, left, right):
        """Prove only polynomial-like identities with strictly positive integer powers.

        Rational/branch-sensitive identities return unknown, even if formal
        cancellation would yield zero. No numerical sampling or equals().
        """
        try:
            a, b = self.to_sympy(left), self.to_sympy(right)
            sp = self._setup()
            meta = self._metadata('equivalent', previous=a.metadata)
            meta['right_operand'] = deepcopy(b.metadata)
            for expression in (a.expression, b.expression):
                for node in sp.preorder_traversal(expression):
                    if isinstance(node, sp.Pow) and not (
                        isinstance(node.exp, sp.Integer) and node.exp > 0
                    ):
                        return EquivalenceResult('unknown', 'Power may require domain/branch conditions', meta)
            difference = sp.simplify(sp.Add(a.expression, sp.Mul(-1, b.expression, evaluate=False), evaluate=False))
            if difference == sp.S.Zero:
                return EquivalenceResult('equal', 'Supported algebraic difference simplified exactly to zero', meta)
            return EquivalenceResult('unknown', 'Difference was not proved zero', meta)
        except UnsupportedExpression as exc:
            return EquivalenceResult('unsupported', str(exc))
        except (ValueError, TypeError, NotImplementedError) as exc:
            return EquivalenceResult('unknown', type(exc).__name__)


if __name__ == '__main__':
    print('M1.4 SympyAdapter: Python API; optional dependency loaded on use.')
