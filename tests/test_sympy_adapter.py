import json
import subprocess
import sys
import unittest
from unittest.mock import patch

try:
    import sympy as sp
except ImportError:
    sp = None

from math_representation.ast_nodes import Number, SymbolRef, FunctionCall
from math_representation.parser import parse_expression, expression_to_json, parse_expression_json
from math_representation.printer import LatexPrinter
from math_representation.scarf_examples import build_scarf_registry
from math_representation.sympy_adapter import SympyAdapter, UnsupportedExpression, SympyConversion


@unittest.skipUnless(sp is not None, 'optional SymPy not installed')
class SympyAdapterTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_scarf_registry()
        self.adapter = SympyAdapter(self.registry)

    def parse(self, text):
        return parse_expression(text, self.registry)

    def test_supported_roundtrip(self):
        for text in ['1', '.5', '2e-3', 'x', 'x+y', 'x-y', 'x*y', 'x^3', '-x', 'L(y)', 'V(n-1,y-D)']:
            with self.subTest(text=text):
                original = self.parse(text)
                converted = self.adapter.to_sympy(original)
                result = self.adapter.from_sympy(converted)
                second = self.adapter.to_sympy(result.ast)
                self.assertEqual(sp.simplify(converted.expression-second.expression), 0)
                self.assertEqual(result.metadata['source_asts'][0], original.model_dump(mode='json'))
                self.assertTrue(LatexPrinter(self.registry).render(result.ast))
                self.assertEqual(parse_expression_json(expression_to_json(result.ast)), result.ast)

    def test_exact_numbers(self):
        for text, expected in [('1/3', sp.Rational(1,3)), ('.1', sp.Rational(1,10)), ('001', sp.Integer(1)), ('-2e-3', sp.Rational(-1,500))]:
            self.assertEqual(self.adapter.to_sympy(Number(value=text)).expression, expected)

    def test_bad_numeric_literals(self):
        for text in ['1/0', 'nan', 'oo', '__import__("os")', '1+2', '2e1001', '1//2']:
            with self.subTest(text=text), self.assertRaises(UnsupportedExpression):
                self.adapter.to_sympy(Number(value=text))

    def test_expand(self):
        result = self.adapter.expand(self.parse('(x+y)^2'))
        self.assertEqual(self.adapter.equivalent(result.ast, self.parse('x^2+2*x*y+y^2')).status, 'equal')
        self.assertEqual(result.ast.kind, 'add')

    def test_factor(self):
        result = self.adapter.factor(self.parse('x^2-y^2'))
        self.assertEqual(result.ast.kind, 'mul')
        self.assertEqual(self.adapter.equivalent(result.ast, self.parse('(x-y)*(x+y)')).status, 'equal')

    def test_simplify(self):
        result = self.adapter.simplify(self.parse('x+x-y+y'))
        self.assertEqual(self.adapter.equivalent(result.ast, self.parse('2*x')).status, 'equal')

    def test_derivative_orders(self):
        for order, expected in [(1, '4*x^3'), (2, '12*x^2'), (3, '24*x')]:
            with self.subTest(order=order):
                result = self.adapter.differentiate(self.parse('x^4+y'), 'x', order)
                self.assertEqual(self.adapter.equivalent(result.ast, self.parse(expected)).status, 'equal')

    def test_invalid_derivatives(self):
        for order in [0, 4, -1, True, 1.5]:
            with self.subTest(order=order), self.assertRaises(UnsupportedExpression):
                self.adapter.differentiate(self.parse('x^2'), 'x', order)
        with self.assertRaises(UnsupportedExpression):
            self.adapter.differentiate(self.parse('x'), 'missing')
        with self.assertRaises(UnsupportedExpression):
            self.adapter.differentiate(self.parse('L(y)'), 'y')

    def test_unsupported_ast_operators(self):
        for text in ['expect(V(n-1,y-D),D,mu_D)', 'inf(L(y),y,x,infinity)', 'indicator(y>x)', 'diff(L(y),y,h)', 'integral(L(y),y,0,1)', 'derivative(L(y),y)', 'infinity']:
            with self.subTest(text=text):
                node = self.parse(text)
                before = node.model_dump(mode='json')
                for action in [self.adapter.to_sympy, self.adapter.simplify, self.adapter.expand, self.adapter.factor]:
                    with self.assertRaises(UnsupportedExpression):
                        action(node)
                self.assertEqual(self.adapter.equivalent(node, node).status, 'unsupported')
                self.assertEqual(node.model_dump(mode='json'), before)

    def test_scarf_nested_expectation(self):
        node = self.parse('c*y+L(y)+alpha*expect(V(n-1,y-D),D,mu_D)')
        with self.assertRaisesRegex(UnsupportedExpression, 'Expectation'):
            self.adapter.simplify(node)

    def test_reverse_unsupported(self):
        x = self.adapter.to_sympy(self.parse('x')).expression
        for value in ['x+1', 1, sp.Float('.1'), sp.oo, sp.nan, sp.I, sp.pi, sp.sin(x), sp.Integral(x,x), sp.Derivative(sp.Function('f')(x),x), sp.Matrix([x]), sp.Symbol('missing'), sp.Symbol('x',positive=True)]:
            with self.subTest(value=str(value)), self.assertRaises(UnsupportedExpression):
                self.adapter.from_sympy(value)

    def test_function_identity_and_arity(self):
        node = self.parse('L(y)')
        value = self.adapter.to_sympy(node).expression
        self.assertEqual(self.adapter.from_sympy(value).ast.function_id, 'L')
        with self.assertRaises(UnsupportedExpression):
            self.adapter.to_sympy(FunctionCall(function_id='L', arguments=[]))
        with self.assertRaises(UnsupportedExpression):
            self.adapter.from_sympy(value.func())
        with self.assertRaises(UnsupportedExpression):
            self.adapter.from_sympy(sp.Function('L')(value.args[0]))

    def test_symbol_validation(self):
        with self.assertRaises(UnsupportedExpression):
            self.adapter.to_sympy(SymbolRef(symbol_id='missing'))

    def test_metadata_snapshot(self):
        node = self.parse('x+x')
        registry_before = self.registry.model_dump(mode='json')
        node_before = node.model_dump(mode='json')
        self.registry.symbols[0].domain = 'changed'
        result = self.adapter.simplify(node)
        self.assertEqual(result.metadata['registry'], registry_before)
        self.assertEqual(result.metadata['source_asts'], [node_before])
        self.assertEqual(node.model_dump(mode='json'), node_before)
        self.assertIn('+00:00', result.metadata['provenance'][-1]['timestamp'])
        json.dumps(result.metadata)
        self.assertEqual(result.metadata['provenance'][-1]['operation'], 'simplify')

    def test_domains_and_pending_assumptions(self):
        c = self.adapter.to_sympy(self.parse('c')).expression
        n = self.adapter.to_sympy(self.parse('n')).expression
        self.assertTrue(c.is_nonnegative)
        self.assertTrue(n.is_integer)
        result = self.adapter.simplify(self.parse('x^2'))
        self.assertEqual(result.metadata['registry']['assumptions'], self.registry.model_dump(mode='json')['assumptions'])
        self.assertNotIn('convex', str(c.assumptions0))

    def test_equivalence_equal(self):
        for left, right in [('x-y', 'x+-y'), ('(x+y)^2', 'x^2+2*x*y+y^2'), ('L(y)+L(y)', '2*L(y)'), ('.1+.2', '.3')]:
            self.assertEqual(self.adapter.equivalent(self.parse(left),self.parse(right)).status, 'equal')

    def test_equivalence_unknown(self):
        for left, right in [('x', 'y'), ('1','2'), ('x/x','1'), ('(x^2)^.5','x'), ('x^y','x'), ('0^0','1')]:
            with self.subTest(left=left):
                self.assertEqual(self.adapter.equivalent(self.parse(left),self.parse(right)).status, 'unknown')

    def test_conversion_registry_mismatch(self):
        converted = self.adapter.to_sympy(self.parse('x'))
        self.registry.symbols[0].domain = 'positive_real'
        with self.assertRaises(UnsupportedExpression):
            SympyAdapter(self.registry).from_sympy(converted)

    def test_lazy_optional_dependency(self):
        code = "import sys; import math_representation.sympy_adapter; assert 'sympy' not in sys.modules"
        subprocess.run([sys.executable, '-c', code], check=True, capture_output=True)
        with patch('math_representation.sympy_adapter._sympy', side_effect=ImportError('optional')):
            with self.assertRaises(ImportError):
                SympyAdapter(self.registry).to_sympy(self.parse('x'))

    def test_chained_provenance(self):
        original = self.parse('(x+y)^2')
        first = self.adapter.expand(original)
        second = self.adapter.factor(first)
        operations = [x['operation'] for x in second.metadata['provenance']]
        self.assertEqual(operations, ['to_sympy', 'expand', 'to_sympy', 'factor'])
        self.assertEqual(second.metadata['source_asts'], [original.model_dump(mode='json')])
        self.assertEqual(self.adapter.equivalent(second, original).status, 'equal')

    def test_unsupported_generated_result(self):
        with self.assertRaises(UnsupportedExpression):
            self.adapter.differentiate(self.parse('x^y'), 'y')  # introduces log


if __name__ == '__main__':
    unittest.main()
