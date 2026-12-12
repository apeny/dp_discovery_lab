import unittest
from unittest.mock import patch

from math_representation.ast_nodes import (
    Add, Sub, Mul, Pow, Neg, Difference, Derivative, Integral, Infimum, Infinity,
)
from math_representation.parser import (
    DSLParseError, MathematicalDSLParser, parse_expression, parse_equation,
    expression_to_json, parse_expression_json, equation_to_json, parse_equation_json,
)
from math_representation.printer import LatexPrinter
from math_representation.scarf_examples import build_scarf_registry
from math_representation.validator import validate_expression
from math_representation.symbols import DistributionSpec


class MathematicalDSLTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_scarf_registry()
        self.parser = MathematicalDSLParser(self.registry)
        self.printer = LatexPrinter(self.registry)

    def parse(self, source):
        return parse_expression(source, self.registry)

    def test_numbers_preserve_lexemes(self):
        for text in ['0', '001', '.5', '1.', '1.25', '2e-3', '3E+2']:
            with self.subTest(text=text):
                self.assertEqual(self.parse(text).value, text)

    def test_precedence(self):
        node = self.parse('x + y * c')
        self.assertIsInstance(node, Add)
        self.assertIsInstance(node.terms[1], Mul)

    def test_parentheses(self):
        self.assertIsInstance(self.parse('(x + y) * c').factors[0], Add)

    def test_subtraction_left_associative(self):
        self.assertIsInstance(self.parse('x - y - c').left, Sub)

    def test_division_left_associative(self):
        node = self.parse('x / y / c')
        self.assertIsInstance(node.factors[0], Mul)
        self.assertEqual(node.factors[1].exponent.value, '-1')

    def test_division_grouped_denominator(self):
        self.assertIsInstance(self.parse('x / (y + c)').factors[1].base, Add)

    def test_power_right_associative(self):
        for text in ['x ^ y ^ c', 'x ** y ** c']:
            self.assertIsInstance(self.parse(text).exponent, Pow)

    def test_unary_precedence(self):
        self.assertIsInstance(self.parse('-x^2'), Neg)
        self.assertIsInstance(self.parse('(-x)^2').base, Neg)
        self.assertIsInstance(self.parse('x^-2').exponent, Neg)
        self.assertEqual(self.parse('+x').symbol_id, 'x')

    def test_registered_function(self):
        node = self.parse('V(n-1, y-D)')
        self.assertEqual(node.function_id, 'V')
        self.assertIsInstance(node.arguments[1], Sub)

    def test_auxiliary_scarf_equation(self):
        text = 'G(n,y) = c*y + L(y) + alpha*expect(V(n-1,y-D),D,mu_D)'
        node = parse_equation(text, self.registry, name='Scarf auxiliary')
        self.assertEqual(node.raw_text, text)
        self.assertTrue(validate_expression(node, self.registry)['valid'])
        self.assertIn(r'\mathbb{E}_{D\sim\mu_{D}}', self.printer.render_equation(node))

    def test_bellman_scarf_equation(self):
        node = self.parser.parse_equation(
            'V(n,x) = inf(K*indicator(y>x)+c*(y-x)+L(y)'
            '+alpha*expect(V(n-1,y-D),D,mu_D),y,x,infinity)')
        self.assertIsInstance(node.relation.right, Infimum)
        self.assertIn(r'\inf_{y\geq x}', self.printer.render_equation(node))

    def test_transformed_scarf_equation(self):
        node = self.parser.parse_equation(
            'V(n,x) = -c*x + inf(K*indicator(y>x)+G(n,y),y,x,infinity)')
        self.assertTrue(validate_expression(node, self.registry)['valid'])

    def test_difference_and_derivative_orders(self):
        for text, cls, order in [('diff(G(n,y),y,h)', Difference, 1),
                                 ('diff(G(n,y),y,h,2)', Difference, 2),
                                 ('derivative(L(y),y)', Derivative, 1),
                                 ('derivative(L(y),y,3)', Derivative, 3)]:
            node = self.parse(text)
            self.assertIsInstance(node, cls)
            self.assertEqual(node.order, order)
            self.assertTrue(self.printer.render(node))

    def test_nested_operators(self):
        node = self.parse('derivative(expect(diff(V(n,y-D),y,h,2),D,mu_D),y)')
        self.assertIsInstance(node.expression.integrand, Difference)
        self.assertTrue(self.printer.render(node))

    def test_integral_and_infinity(self):
        node = self.parse('integral(L(y),y,-infinity,infinity)')
        self.assertIsInstance(node, Integral)
        self.assertIsInstance(node.lower_bound, Infinity)
        self.assertEqual(node.lower_bound.sign, -1)
        self.assertIn(r'\int_{-\infty}^{+\infty}', self.printer.render(node))

    def test_indicator_relations(self):
        for op in ['=', '!=', '<', '<=', '>', '>=']:
            self.assertEqual(self.parse(f'indicator(x{op}y)').condition.op, op)

    def test_json_compatibility(self):
        node = self.parse('diff(G(n,y),y,h,2) / (x+y)')
        self.assertEqual(parse_expression_json(expression_to_json(node)), node)
        eq = self.parser.parse_equation('G(n,y) = L(y)')
        self.assertEqual(parse_equation_json(equation_to_json(eq)), eq)

    def test_unknown_identifiers_and_arity(self):
        for text, message in [('unknown', '未定义变量'), ('unknown(x)', 'Unknown function'),
                              ('V(x)', '参数数量错误'), ('L()', '参数数量错误'),
                              ('expect(x,D,missing)', '概率分布未定义'),
                              ('expect(x,x,mu_D)', '不是随机变量'),
                              ('derivative(x,missing)', '求导变量未定义'),
                              ('diff(x,missing,h)', '差分变量未定义'),
                              ('integral(x,missing,0,1)', '积分变量未定义'),
                              ('inf(x,missing,0,1)', '优化变量未定义')]:
            with self.subTest(text=text), self.assertRaisesRegex(DSLParseError, message):
                self.parse(text)

    def test_distribution_mismatch(self):
        self.registry.distributions.append(DistributionSpec(
            distribution_id='other', random_variable_id='x', support='real'))
        with self.assertRaisesRegex(DSLParseError, '不匹配'):
            self.parse('expect(x,D,other)')

    def test_syntax_errors(self):
        for text in ['', 'x+', '(x+y', 'x y', 'L(x,)', 'x **', '1..2',
                     'indicator(x)', 'indicator(x<y<c)', 'x=y', 'inf',
                     'expect(x,D)', 'diff(x,y)', 'integral(x,y,0)',
                     'derivative(x,y,1,2)', 'expect(x,D,mu_D+x)', 'L(x)(y)']:
            with self.subTest(text=text), self.assertRaises(DSLParseError):
                self.parse(text)

    def test_invalid_orders(self):
        for order in ['0', '-1', '1.5', '1e2', 'x', '1+1', '1000000000']:
            with self.subTest(order=order), self.assertRaises(DSLParseError):
                self.parse(f'derivative(x,x,{order})')

    def test_forbidden_python_syntax(self):
        for text in ['__import__("os")', 'x.__class__', 'x[0]', '[x for x in y]',
                     'lambda x:x', 'x; y', 'L(x=1)', '{x}', '"x"', 'exec(x)', 'eval(x)']:
            with self.subTest(text=text), self.assertRaises(DSLParseError):
                self.parse(text)

    def test_location_and_reuse_after_error(self):
        with self.assertRaises(DSLParseError) as caught:
            self.parser.parse_expression('x+\n)')
        self.assertEqual((caught.exception.line, caught.exception.column), (2, 1))
        self.assertEqual(self.parser.parse_expression('y').symbol_id, 'y')

    def test_always_invokes_existing_validator(self):
        with patch('math_representation.dsl_parser.validate_expression',
                   return_value={'valid': False, 'errors': ['sentinel']}) as validator:
            with self.assertRaisesRegex(DSLParseError, 'sentinel'):
                self.parse('x')
            validator.assert_called_once()

    def test_resource_limits(self):
        for text in [' ' * 16385, 'x+' * 600 + 'x', '(' * 50 + 'x' + ')' * 50,
                     '- ' * 50 + 'x', 'x-' * 80 + 'x']:
            with self.subTest(length=len(text)), self.assertRaisesRegex(DSLParseError, 'limit'):
                self.parse(text)

    def test_printer_keeps_required_grouping(self):
        for text in ['(x*y)^2', '(-x)^2', '(x^y)^2']:
            with self.subTest(text=text):
                latex = self.printer.render(self.parse(text))
                self.assertIn(r'\left(', latex)


if __name__ == '__main__':
    unittest.main()
