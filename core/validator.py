
def validate_model(model):

    missing = []

    if not model.states:
        missing.append("缺少状态变量")

    if not model.actions:
        missing.append("缺少决策变量")

    if not model.transition_equation:
        missing.append("缺少状态转移方程")

    if not model.feasible_action_set:
        missing.append("缺少决策可行域")

    if not model.stage_cost:
        missing.append("缺少单期成本或收益")

    if not model.initial_condition:
        missing.append("缺少初始条件")

    if model.objective == "unknown":
        missing.append("尚未确定优化目标")

    if model.time_structure.kind == "finite":

        if not model.time_structure.horizon:
            missing.append("缺少规划期限")

        if not model.terminal_cost:
            missing.append("缺少终端条件")

    unconfirmed = [
        a.statement
        for a in model.assumptions
        if a.status in ("proposed", "unknown")
    ]

    if missing:
        status = "incomplete"
    else:
        status = "ready_for_review"

    return {
        "status": status,
        "missing": missing,
        "unconfirmed_assumptions": unconfirmed,
        "is_ready_for_review": not missing
    }
