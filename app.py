
import os
import json
import streamlit as st

from core.dp_schema import (
    ModelSpec,
    make_scarf_example
)

from core.validator import validate_model

from storage.database import init_db

from storage.repository import (
    create_project,
    list_projects,
    get_project,
    add_message,
    get_messages,
    save_model_version,
    load_latest_model,
    list_model_versions,
    load_model_version,
    export_project_bundle
)

from agent.dp_agent import (
    MockAgent,
    DPModelAgent
)

from agent.llm_client import OpenAICompatibleClient


# -----------------------------
# 1. 初始化
# -----------------------------

st.set_page_config(
    page_title="DP Discovery Lab",
    page_icon="🧠",
    layout="wide"
)

init_db()


# -----------------------------
# 2. 初始化项目
# -----------------------------

projects = list_projects()

if not projects:

    pid = create_project("我的第一个 DP 项目")

    initial_model = ModelSpec()

    save_model_version(
        pid,
        initial_model,
        "创建初始模型",
        "incomplete"
    )

    st.session_state["active_project_id"] = pid

    st.rerun()


# -----------------------------
# 3. 侧边栏
# -----------------------------

st.sidebar.title("DP Discovery Lab")

st.sidebar.caption("动态规划数学研究平台")

new_project_name = st.sidebar.text_input(
    "新建研究项目名称"
)

if st.sidebar.button("创建新项目"):

    if new_project_name.strip():

        pid = create_project(
            new_project_name.strip()
        )

        model = ModelSpec(
            name=new_project_name.strip()
        )

        save_model_version(
            pid,
            model,
            "创建初始模型",
            "incomplete"
        )

        st.session_state["active_project_id"] = pid

        st.rerun()


projects = list_projects()

project_names = {
    p["project_id"]: p["name"]
    for p in projects
}

project_ids = list(project_names.keys())

active_id = st.session_state.get(
    "active_project_id",
    project_ids[0]
)

if active_id not in project_ids:
    active_id = project_ids[0]

selected_project_id = st.sidebar.selectbox(
    "当前研究项目",
    project_ids,
    index=project_ids.index(active_id),
    format_func=lambda x: project_names[x]
)

st.session_state["active_project_id"] = (
    selected_project_id
)


# -----------------------------
# 4. AI 模式
# -----------------------------

st.sidebar.divider()

st.sidebar.subheader("智能体设置")

mode = st.sidebar.radio(
    "运行模式",
    [
        "离线演示",
        "OpenAI-compatible"
    ]
)

base_url = ""
llm_model = ""
api_key = ""

if mode == "OpenAI-compatible":

    base_url = st.sidebar.text_input(
        "API Base URL",
        value=os.getenv("DP_LLM_BASE_URL", "")
    )

    llm_model = st.sidebar.text_input(
        "模型名称",
        value=os.getenv("DP_LLM_MODEL", "")
    )

    api_key = st.sidebar.text_input(
        "API Key",
        value=os.getenv("DP_LLM_API_KEY", ""),
        type="password"
    )

    st.sidebar.caption(
        "API Key 仅用于当前运行，不写入项目数据库。"
    )


# -----------------------------
# 5. 读取当前模型
# -----------------------------

project = get_project(selected_project_id)

model_data = load_latest_model(
    selected_project_id
)

if model_data:

    current_model = ModelSpec.model_validate(
        model_data
    )

else:

    current_model = ModelSpec(
        name=project["name"]
    )

    save_model_version(
        selected_project_id,
        current_model,
        "创建初始模型",
        "incomplete"
    )


versions = list_model_versions(
    selected_project_id
)

latest_version_id = (
    versions[0]["model_version_id"]
    if versions else "none"
)


# -----------------------------
# 6. 页面标题
# -----------------------------

st.title("🧠 DP Discovery Lab")

st.caption(
    "动态规划系统构建与数学建模工作台"
)

st.write(
    f"当前项目：**{project['name']}**"
)

st.caption(
    f"Model ID: {current_model.model_id}"
)


# -----------------------------
# 7. Scarf 模型模板
# -----------------------------

if st.button("加载 Scarf 库存动态规划模型模板"):

    scarf_model = make_scarf_example()

    scarf_model.model_id = current_model.model_id

    report = validate_model(scarf_model)

    save_model_version(
        selected_project_id,
        scarf_model,
        "加载 Scarf 模型模板",
        report["status"]
    )

    add_message(
        selected_project_id,
        "assistant",
        "已加载 Scarf 库存动态规划模型模板。"
        "其中的假设均为待确认状态。"
    )

    st.rerun()


# -----------------------------
# 8. 页面导航
# -----------------------------

tab_chat, tab_model, tab_versions, tab_export = st.tabs(
    [
        "💬 模型构建对话",
        "📐 数学模型",
        "🕘 模型版本",
        "📦 数据导出"
    ]
)


# ==================================================
# TAB 1：模型对话
# ==================================================

with tab_chat:

    st.subheader("与动态规划建模智能体对话")

    st.caption(
        "通过自然语言描述系统，智能体逐步整理数学模型。"
    )

    history = get_messages(
        selected_project_id
    )

    for item in history:

        with st.chat_message(item["role"]):

            st.markdown(item["content"])


    user_text = st.chat_input(
        "描述你的动态规划系统……"
    )

    if user_text:

        # 保存本轮之前的历史
        previous_history = get_messages(
            selected_project_id
        )

        add_message(
            selected_project_id,
            "user",
            user_text
        )

        try:

            if mode == "离线演示":

                agent = MockAgent()

            else:

                if not base_url or not llm_model:

                    raise ValueError(
                        "请先配置 API Base URL 和模型名称"
                    )

                client = OpenAICompatibleClient(
                    base_url=base_url,
                    model=llm_model,
                    api_key=api_key
                )

                agent = DPModelAgent(client)

            reply = agent.reply(
                user_text,
                current_model,
                previous_history
            )

            add_message(
                selected_project_id,
                "assistant",
                reply.assistant_message
            )

            report = validate_model(
                reply.model
            )

            save_model_version(
                selected_project_id,
                reply.model,
                reply.change_summary,
                report["status"]
            )

        except Exception as e:

            add_message(
                selected_project_id,
                "assistant",
                f"模型处理失败：{str(e)}"
            )

        st.rerun()


# ==================================================
# TAB 2：数学模型
# ==================================================

with tab_model:

    st.subheader("动态规划系统结构")

    report = validate_model(
        current_model
    )

    if report["status"] == "incomplete":

        st.warning("模型信息尚不完整。")

        for item in report["missing"]:
            st.write("- " + item)

    else:

        st.success(
            "模型基础结构已具备，等待数学审核。"
        )

    st.metric(
        "待确认假设数量",
        len(report["unconfirmed_assumptions"])
    )

    st.divider()

    st.markdown("### 基本信息")

    st.write("模型名称：", current_model.name)

    st.write(
        "研究问题：",
        current_model.problem_description
    )

    st.write(
        "问题类别：",
        current_model.problem_class
    )

    st.write(
        "优化目标：",
        current_model.objective
    )

    st.divider()

    st.markdown("### 状态变量")

    st.json([
        x.model_dump()
        for x in current_model.states
    ])

    st.markdown("### 决策变量")

    st.json([
        x.model_dump()
        for x in current_model.actions
    ])

    st.markdown("### 随机扰动")

    st.json([
        x.model_dump()
        for x in current_model.disturbances
    ])

    st.markdown("### 状态转移")

    st.code(
        current_model.transition_equation
    )

    st.markdown("### 决策可行域")

    st.code(
        current_model.feasible_action_set
    )

    st.markdown("### 单期成本")

    st.code(
        current_model.stage_cost
    )

    st.markdown("### 终端条件")

    st.code(
        current_model.terminal_cost
    )

    st.divider()

    st.markdown("### 数学方程")

    for equation in current_model.equations:

        st.markdown(
            f"**{equation.name}**"
        )

        st.latex(
            equation.latex
        )

        st.caption(
            "状态：" + equation.status
        )

    st.divider()

    st.markdown("### 系统假设")

    if current_model.assumptions:

        st.dataframe(
            [
                a.model_dump()
                for a in current_model.assumptions
            ],
            use_container_width=True
        )

    else:

        st.info("尚未录入假设。")

    st.markdown("### 系统约束")

    if current_model.constraints:

        st.dataframe(
            [
                c.model_dump()
                for c in current_model.constraints
            ],
            use_container_width=True
        )

    else:

        st.info("尚未录入约束。")

    st.markdown("### 待确认问题")

    for question in current_model.open_questions:

        st.write("- " + question)

    st.divider()

    st.markdown("### 手动编辑模型 JSON")

    raw_json = st.text_area(
        "可以直接修改结构化模型",
        value=current_model.model_dump_json(
            indent=2
        ),
        height=450,
        key=f"model_editor_{latest_version_id}"
    )

    if st.button("保存为新的模型版本"):

        try:

            edited_model = ModelSpec.model_validate_json(
                raw_json
            )

            # 不允许手动修改模型的稳定 ID
            edited_model.model_id = current_model.model_id

            report = validate_model(
                edited_model
            )

            version_id, created = save_model_version(
                selected_project_id,
                edited_model,
                "用户手动编辑模型",
                report["status"]
            )

            if created:
                st.success(
                    f"新版本已保存：{version_id}"
                )
            else:
                st.info("模型内容没有变化。")

            st.rerun()

        except Exception as e:

            st.error(
                f"模型 JSON 格式错误：{str(e)}"
            )


# ==================================================
# TAB 3：模型版本
# ==================================================

with tab_versions:

    st.subheader("模型版本历史")

    versions = list_model_versions(
        selected_project_id
    )

    if versions:

        st.dataframe(
            [
                {
                    "Revision": v["revision"],
                    "Version ID": v["model_version_id"],
                    "Change": v["change_summary"],
                    "Status": v["validation_status"],
                    "Created": v["created_at"]
                }
                for v in versions
            ],
            use_container_width=True
        )

        selected_version = st.selectbox(
            "查看历史版本",
            [
                v["model_version_id"]
                for v in versions
            ]
        )

        if st.button("查看选定版本"):

            historical_model = load_model_version(
                selected_version
            )

            st.json(
                historical_model
            )

    else:

        st.info("尚无模型版本。")


# ==================================================
# TAB 4：数据导出
# ==================================================

with tab_export:

    st.subheader("项目数据备份")

    bundle = export_project_bundle(
        selected_project_id
    )

    st.write(
        "导出内容包含：项目、原始聊天记录、"
        "全部模型版本。"
    )

    st.download_button(
        label="下载完整项目 JSON",
        data=json.dumps(
            bundle,
            ensure_ascii=False,
            indent=2
        ),
        file_name="dp_project_backup.json",
        mime="application/json"
    )

    st.divider()

    st.subheader("当前模型")

    st.download_button(
        label="只导出当前模型",
        data=current_model.model_dump_json(
            indent=2
        ),
        file_name="dp_model.json",
        mime="application/json"
    )
