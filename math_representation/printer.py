##这份代码实现的是通用 AST 展示规则，不是针对某一条 Scarf 公式进行字符串替换。
from __future__ import annotations

from pydantic import BaseModel

from .ast_nodes import (
    Number,
    SymbolRef,
    Add,
    Sub,
    Mul,
    Pow,
    Neg,
    Infinity,
    FunctionCall,
    Expectation,
    Derivative,
    Integral,
    Difference,
    Infimum,
    Relation,
    Indicator,
    EquationRecord,
)

from .symbols import SymbolTable


GREEK_SYMBOLS = {
    "alpha": r"\alpha",
    "beta": r"\beta",
    "gamma": r"\gamma",
    "delta": r"\delta",
    "theta": r"\theta",
    "lambda": r"\lambda",
    "mu": r"\mu",
    "sigma": r"\sigma",
    "rho": r"\rho",
    "pi": r"\pi",
    "epsilon": r"\epsilon",
    "kappa": r"\kappa",
}


RELATION_SYMBOLS = {
    "=": "=",
    "!=": r"\neq",
    "<": "<",
    "<=": r"\leq",
    ">": ">",
    ">=": r"\geq",
}


class LatexPrinter:
    """
    将数学 AST 转换成 LaTeX。

    注意：
    本模块只负责表达式展示，不负责数学证明。
    """

    def __init__(
        self,
        registry: SymbolTable,
        strict: bool = True,
    ):
        self.registry = registry
        self.strict = strict

    # =================================================
    # 公共接口
    # =================================================

    def render(self, expression) -> str:

        return self._render(expression, 0)

    def render_equation(
        self,
        equation: EquationRecord
    ) -> str:

        return self._render(
            equation.relation,
            0
        )

    # =================================================
    # 标识符转换
    # =================================================

    def _identifier_to_latex(
        self,
        name: str
    ) -> str:

        if name in GREEK_SYMBOLS:
            return GREEK_SYMBOLS[name]

        if "_" in name:

            base, subscript = name.split("_", 1)

            base = GREEK_SYMBOLS.get(
                base,
                base
            )

            return (
                f"{base}_"
                f"{{{subscript}}}"
            )

        return name

    def _symbol_name(
        self,
        symbol_id: str
    ) -> str:

        symbol = self.registry.get_symbol(
            symbol_id
        )

        if symbol is None:

            if self.strict:
                raise ValueError(
                    f"未注册的数学符号：{symbol_id}"
                )

            return symbol_id

        return self._identifier_to_latex(
            symbol.name
        )

    # =================================================
    # 核心渲染器
    # =================================================

    def _render(
        self,
        node,
        parent_precedence: int = 0
    ) -> str:

        # ---------------------------------------------
        # 数值
        # ---------------------------------------------

        if isinstance(node, Number):

            value = node.value

            if "/" in value:

                parts = value.split("/")

                if len(parts) == 2:

                    return (
                        rf"\frac{{{parts[0]}}}"
                        rf"{{{parts[1]}}}"
                    )

            return value

        # ---------------------------------------------
        # 符号
        # ---------------------------------------------

        if isinstance(node, SymbolRef):

            return self._symbol_name(
                node.symbol_id
            )

        # ---------------------------------------------
        # 无穷
        # ---------------------------------------------

        if isinstance(node, Infinity):

            return (
                r"+\infty"
                if node.sign > 0
                else r"-\infty"
            )

        # ---------------------------------------------
        # 加法
        # ---------------------------------------------

        if isinstance(node, Add):

            parts = []

            for term in node.terms:

                if isinstance(term, Neg):

                    parts.append(
                        "- "
                        + self._render(
                            term.expression,
                            10
                        )
                    )

                else:

                    parts.append(
                        self._render(term, 10)
                    )

            result = " + ".join(parts)

            if parent_precedence > 10:

                return (
                    r"\left("
                    + result
                    + r"\right)"
                )

            return result

        # ---------------------------------------------
        # 减法
        # ---------------------------------------------

        if isinstance(node, Sub):

            left = self._render(
                node.left,
                10
            )

            right = self._render(
                node.right,
                11
            )

            result = f"{left} - {right}"

            if parent_precedence > 10:

                return (
                    r"\left("
                    + result
                    + r"\right)"
                )

            return result

        # ---------------------------------------------
        # 乘法
        # ---------------------------------------------

        if isinstance(node, Mul):

            factors = [

                self._render(
                    factor,
                    20
                )

                for factor in node.factors
            ]

            result = r"\,".join(factors)
            if parent_precedence > 20:
                return r"\left(" + result + r"\right)"
            return result

        # ---------------------------------------------
        # 幂
        # ---------------------------------------------

        if isinstance(node, Pow):

            base = self._render(
                node.base,
                31
            )

            exponent = self._render(
                node.exponent
            )

            result = f"{base}^{{{exponent}}}"
            if parent_precedence > 30:
                return r"\left(" + result + r"\right)"
            return result

        # ---------------------------------------------
        # 负号
        # ---------------------------------------------

        if isinstance(node, Neg):

            result = "-" + self._render(node.expression, 25)
            if parent_precedence > 25:
                return r"\left(" + result + r"\right)"
            return result

        # ---------------------------------------------
        # 函数调用
        # ---------------------------------------------

        if isinstance(node, FunctionCall):

            function = self.registry.get_function(
                node.function_id
            )

            if function is None:

                raise ValueError(
                    f"未注册函数：{node.function_id}"
                )

            name = (
                function.latex_name
                or function.name
            )

            index_count = (
                function.index_argument_count
            )

            if index_count > len(node.arguments):

                raise ValueError(
                    f"函数 {name} 的下标参数数量错误"
                )

            index_args = node.arguments[
                :index_count
            ]

            normal_args = node.arguments[
                index_count:
            ]

            index = ""

            if index_args:

                index_text = ",".join(
                    self._render(arg)
                    for arg in index_args
                )

                index = f"_{{{index_text}}}"

            args = ", ".join(
                self._render(arg)
                for arg in normal_args
            )

            if normal_args:

                return (
                    f"{name}{index}"
                    f"\\left({args}\\right)"
                )

            return f"{name}{index}"

        # ---------------------------------------------
        # 期望算子
        # ---------------------------------------------

        if isinstance(node, Expectation):

            expression = self._render(
                node.integrand
            )

            random_name = self._symbol_name(
                node.random_variable_id
            )

            distribution_name = (
                self._identifier_to_latex(
                    node.distribution_id
                )
            )

            return (
                rf"\mathbb{{E}}_"
                rf"{{{random_name}\sim{distribution_name}}}"
                rf"\left[{expression}\right]"
            )

        # ---------------------------------------------
        # 导数
        # ---------------------------------------------

        if isinstance(node, Derivative):

            variable = self._symbol_name(
                node.variable_id
            )

            expression = self._render(
                node.expression
            )

            order = node.order

            if order == 1:

                operator = (
                    rf"\frac{{d}}{{d{variable}}}"
                )

            else:

                operator = (
                    rf"\frac{{d^{{{order}}}}}"
                    rf"{{d{variable}^{{{order}}}}}"
                )

            return (
                operator
                + rf"\left[{expression}\right]"
            )

        # ---------------------------------------------
        # 积分
        # ---------------------------------------------

        if isinstance(node, Integral):

            variable = self._symbol_name(
                node.variable_id
            )

            lower = self._render(
                node.lower_bound
            )

            upper = self._render(
                node.upper_bound
            )

            expression = self._render(
                node.expression
            )

            return (
                rf"\int_{{{lower}}}^{{{upper}}}"
                rf"{expression}"
                rf"\,d{variable}"
            )

        # ---------------------------------------------
        # 差分
        # ---------------------------------------------

        if isinstance(node, Difference):

            step = self._render(
                node.step
            )

            expression = self._render(
                node.expression
            )

            order = node.order

            superscript = (
                f"^{{{order}}}"
                if order > 1
                else ""
            )

            return (
                rf"\Delta_{{{step}}}"
                + superscript
                + r"\,"
                + expression
            )

        # ---------------------------------------------
        # 下确界
        # ---------------------------------------------

        if isinstance(node, Infimum):

            variable = self._symbol_name(
                node.variable_id
            )

            lower = self._render(
                node.lower_bound
            )

            if (
                isinstance(node.upper_bound, Infinity)
                and node.upper_bound.sign > 0
            ):

                condition = (
                    rf"{variable}\geq {lower}"
                )

            else:

                upper = self._render(
                    node.upper_bound
                )

                condition = (
                    rf"{variable}\in"
                    rf"\left[{lower},{upper}\right]"
                )

            expression = self._render(
                node.expression
            )

            return (
                rf"\inf_{{{condition}}}"
                rf"\left\{{{expression}\right\}}"
            )

        # ---------------------------------------------
        # 数学关系
        # ---------------------------------------------

        if isinstance(node, Relation):

            left = self._render(node.left)

            right = self._render(node.right)

            operator = RELATION_SYMBOLS[node.op]

            return (
                f"{left} {operator} {right}"
            )

        # ---------------------------------------------
        # 指示函数
        # ---------------------------------------------

        if isinstance(node, Indicator):

            condition = self._render(
                node.condition
            )

            return (
                rf"\mathbf{{1}}_"
                rf"\left\{{{condition}\right\}}"
            )

        raise TypeError(
            f"不支持的 AST 节点：{type(node).__name__}"
        )
