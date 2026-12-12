
from pydantic import BaseModel

from .ast_nodes import (
    SymbolRef,
    FunctionCall,
    Expectation,
    Difference,
    Derivative,
    Integral,
    Infimum
)

from .symbols import SymbolTable


def walk_models(value):

    if isinstance(value, BaseModel):

        yield value

        for name in type(value).model_fields:

            child = getattr(value, name)

            yield from walk_models(child)

    elif isinstance(value, list):

        for item in value:

            yield from walk_models(item)


def validate_expression(root, registry: SymbolTable):

    errors = []

    for node in walk_models(root):

        # 变量引用
        if isinstance(node, SymbolRef):

            if registry.get_symbol(
                node.symbol_id
            ) is None:

                errors.append(
                    f"未定义变量：{node.symbol_id}"
                )

        # 函数调用
        elif isinstance(node, FunctionCall):

            func = registry.get_function(
                node.function_id
            )

            if func is None:

                errors.append(
                    f"未定义函数：{node.function_id}"
                )

            elif len(node.arguments) != len(
                func.argument_symbol_ids
            ):

                errors.append(
                    f"函数 {node.function_id} 参数数量错误"
                )

        # 期望算子
        elif isinstance(node, Expectation):

            random_var = registry.get_symbol(
                node.random_variable_id
            )

            distribution = registry.get_distribution(
                node.distribution_id
            )

            if random_var is None:

                errors.append(
                    f"随机变量未定义：{node.random_variable_id}"
                )

            elif random_var.role != "random":

                errors.append(
                    f"{node.random_variable_id} 不是随机变量"
                )

            if distribution is None:

                errors.append(
                    f"概率分布未定义：{node.distribution_id}"
                )

            elif distribution.random_variable_id != (
                node.random_variable_id
            ):

                errors.append(
                    "随机变量与概率分布不匹配"
                )

        # 差分算子
        elif isinstance(node, Difference):

            if registry.get_symbol(
                node.variable_id
            ) is None:

                errors.append(
                    f"差分变量未定义：{node.variable_id}"
                )

            if node.order < 1:

                errors.append(
                    "差分阶数必须大于等于 1"
                )

        # 导数算子
        elif isinstance(node, Derivative):

            if registry.get_symbol(
                node.variable_id
            ) is None:

                errors.append(
                    f"求导变量未定义：{node.variable_id}"
                )

            if node.order < 1:

                errors.append(
                    "导数阶数必须大于等于 1"
                )

        # 积分算子
        elif isinstance(node, Integral):

            if registry.get_symbol(
                node.variable_id
            ) is None:

                errors.append(
                    f"积分变量未定义：{node.variable_id}"
                )

        # 优化算子
        elif isinstance(node, Infimum):

            if registry.get_symbol(
                node.variable_id
            ) is None:

                errors.append(
                    f"优化变量未定义：{node.variable_id}"
                )

    return {
        "valid": len(errors) == 0,
        "errors": errors
    }
