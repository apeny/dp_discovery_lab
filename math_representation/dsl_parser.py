"""Restricted mathematical DSL; constructs data only and always validates it."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .ast_nodes import (
    Add, Sub, Mul, Pow, Neg, Number, SymbolRef, Infinity, FunctionCall,
    Expectation, Difference, Derivative, Integral, Infimum, Indicator,
    Relation, EquationRecord,
)
from .symbols import SymbolTable
from .validator import validate_expression


class DSLParseError(ValueError):
    """Syntax, resource-limit or registry validation failure with source location."""

    def __init__(self, message: str, source: str, position: int):
        self.position = position
        self.line = source.count("\n", 0, position) + 1
        self.column = position - source.rfind("\n", 0, position)
        super().__init__(f"{message} (line {self.line}, column {self.column})")


@dataclass(frozen=True)
class _Token:
    kind: str
    text: str
    position: int


_TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
    r"|(?P<id>[A-Za-z][A-Za-z0-9_]*)|(?P<op>\*\*|<=|>=|!=|[+*/^(),=<>-])"
)
_RELATIONS = {"=", "!=", "<", "<=", ">", ">="}
_BINDING = {"+": 10, "-": 10, "*": 20, "/": 20, "^": 30, "**": 30}
_CONSTRUCTORS = {"expect", "diff", "derivative", "integral", "inf", "indicator"}


class MathematicalDSLParser:
    """Reusable parser facade. Each call creates isolated parsing state.

    Limits bound tokenization, recursive parsing, AST construction and validation.
    Names resolve by registry ID; constructor names and ``infinity`` are reserved.
    """

    MAX_SOURCE_LENGTH = 16384
    MAX_TOKENS = 1024
    MAX_PARSE_DEPTH = 40
    MAX_AST_DEPTH = 64

    def __init__(self, registry: SymbolTable):
        self.registry = registry

    def parse_expression(self, source: str):
        return _State(source, self.registry).parse(False)

    def parse_equation(self, source: str, name: str = "DSL equation"):
        relation = _State(source, self.registry).parse(True)
        return EquationRecord(name=name, relation=relation, raw_text=source)


class _State:
    def __init__(self, source, registry):
        if not isinstance(source, str):
            raise TypeError("DSL source must be a string")
        self.source, self.registry = source, registry
        self.tokens = []
        self.index = self.depth = 0
        if len(source) > MathematicalDSLParser.MAX_SOURCE_LENGTH:
            self.fail("DSL source length limit exceeded", 0)
        position = 0
        while position < len(source):
            match = _TOKEN.match(source, position)
            if match is None:
                self.fail(f"Forbidden or unexpected character {source[position]!r}", position)
            kind = match.lastgroup
            if kind != "space":
                self.tokens.append(_Token(kind, match.group(), position))
                if len(self.tokens) > MathematicalDSLParser.MAX_TOKENS:
                    self.fail("DSL token limit exceeded", position)
            position = match.end()
        self.tokens.append(_Token("eof", "", len(source)))

    @property
    def current(self):
        return self.tokens[self.index]

    def fail(self, message, position=None):
        raise DSLParseError(message, self.source,
                            self.current.position if position is None else position)

    def take(self, text):
        if self.current.text != text:
            self.fail(f"Expected {text!r}, got {self.current.text or 'end of input'!r}")
        token = self.current
        self.index += 1
        return token

    def identifier(self):
        if self.current.kind != "id":
            self.fail("Expected a bare registry identifier")
        token = self.current
        self.index += 1
        return token.text

    def parse(self, equation):
        root = self.relation() if equation else self.expression()
        if self.current.kind != "eof":
            self.fail(f"Unexpected trailing token {self.current.text!r}")
        # Check depth iteratively before the existing recursive validator runs.
        stack = [(root, 1)]
        while stack:
            node, depth = stack.pop()
            if depth > MathematicalDSLParser.MAX_AST_DEPTH:
                self.fail("DSL AST depth limit exceeded")
            for field in type(node).model_fields:
                value = getattr(node, field)
                children = value if isinstance(value, list) else [value]
                stack.extend((child, depth + 1) for child in children
                             if hasattr(type(child), "model_fields"))
        result = validate_expression(root, self.registry)
        if not result["valid"]:
            self.fail("AST validation failed: " + "; ".join(result["errors"]))
        return root

    def relation(self):
        left = self.expression()
        if self.current.text not in _RELATIONS:
            self.fail("Expected a relation operator (=, !=, <, <=, >, >=)")
        operator = self.current.text
        self.index += 1
        return Relation(left=left, op=operator, right=self.expression())

    def expression(self, minimum=0):
        self.depth += 1
        if self.depth > MathematicalDSLParser.MAX_PARSE_DEPTH:
            self.fail("DSL nesting limit exceeded")
        try:
            left = self.prefix()
            while self.current.text in _BINDING:
                operator = self.current.text
                binding = _BINDING[operator]
                if binding < minimum:
                    break
                self.index += 1
                right = self.expression(binding if operator in {"^", "**"} else binding + 1)
                if operator == "+":
                    left = Add(terms=[left, right])
                elif operator == "-":
                    left = Sub(left=left, right=right)
                elif operator == "*":
                    left = Mul(factors=[left, right])
                elif operator == "/":
                    left = Mul(factors=[left, Pow(base=right, exponent=Number(value="-1"))])
                else:
                    left = Pow(base=left, exponent=right)
            return left
        finally:
            self.depth -= 1

    def prefix(self):
        token = self.current
        if token.text in {"+", "-"}:
            self.index += 1
            expression = self.expression(25)
            if token.text == "+":
                return expression
            if isinstance(expression, Infinity):
                return Infinity(sign=-expression.sign)
            return Neg(expression=expression)
        if token.kind == "number":
            self.index += 1
            return Number(value=token.text)
        if token.text == "(":
            self.index += 1
            value = self.expression()
            self.take(")")
            return value
        if token.kind != "id":
            self.fail("Expected a number, symbol, constructor or parenthesized expression")
        name = self.identifier()
        if self.current.text == "(":
            self.index += 1
            if name in _CONSTRUCTORS:
                return self.constructor(name)
            if self.registry.get_function(name) is None:
                self.fail(f"Unknown function: {name}", token.position)
            arguments = []
            if self.current.text != ")":
                arguments.append(self.expression())
                while self.current.text == ",":
                    self.index += 1
                    arguments.append(self.expression())
            self.take(")")
            return FunctionCall(function_id=name, arguments=arguments)
        if name == "infinity":
            return Infinity()
        if name in _CONSTRUCTORS:
            self.fail(f"Constructor {name} requires parentheses", token.position)
        return SymbolRef(symbol_id=name)

    def order(self):
        if self.current.text != ",":
            return 1
        self.index += 1
        token = self.current
        if token.kind != "number" or not re.fullmatch(r"[0-9]+", token.text):
            self.fail("Order must be a positive integer literal")
        if len(token.text) > 9 or int(token.text) < 1:
            self.fail("Order must be in 1..999999999")
        self.index += 1
        return int(token.text)

    def constructor(self, name):
        if name == "indicator":
            result = Indicator(condition=self.relation())
        else:
            expression = self.expression()
            self.take(",")
            variable = self.identifier()
            if name == "expect":
                self.take(",")
                result = Expectation(integrand=expression, random_variable_id=variable,
                                     distribution_id=self.identifier())
            elif name == "derivative":
                result = Derivative(expression=expression, variable_id=variable, order=self.order())
            elif name == "diff":
                self.take(",")
                step = self.expression()
                result = Difference(expression=expression, variable_id=variable,
                                    step=step, order=self.order())
            else:
                self.take(",")
                lower = self.expression()
                self.take(",")
                upper = self.expression()
                model = Integral if name == "integral" else Infimum
                result = model(expression=expression, variable_id=variable,
                               lower_bound=lower, upper_bound=upper)
        self.take(")")
        return result


def parse_expression(source: str, registry: SymbolTable):
    """Parse and validate one expression; relations belong inside indicator()."""
    return MathematicalDSLParser(registry).parse_expression(source)


def parse_equation(source: str, registry: SymbolTable, name: str = "DSL equation"):
    """Parse a single relation into an EquationRecord with its original text."""
    return MathematicalDSLParser(registry).parse_equation(source, name)
