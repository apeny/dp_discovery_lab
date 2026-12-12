
import json

from dataclasses import dataclass

from core.dp_schema import (
    ModelSpec,
    make_scarf_example
)

from agent.prompts import SYSTEM_PROMPT
from agent.llm_client import OpenAICompatibleClient


@dataclass
class AgentReply:

    assistant_message: str

    model: ModelSpec

    change_summary: str


class MockAgent:
    """
    离线测试模式，不调用大模型。
    用于先测试界面、数据库和模型保存。
    """

    def reply(self, user_text, current_model, history):

        if "scarf" in user_text.lower() or "库存" in user_text:

            model = make_scarf_example()

            model.model_id = current_model.model_id

            return AgentReply(
                assistant_message=(
                    "已加载 Scarf 库存动态规划模型模板。"
                    "当前假设均标记为待确认，"
                    "你可以继续修改和补充。"
                ),
                model=model,
                change_summary="加载 Scarf 模型模板"
            )

        return AgentReply(
            assistant_message=(
                "当前处于离线演示模式。"
                "你可以先加载 Scarf 模型模板，"
                "或者切换到真实大模型接口进行对话。"
            ),
            model=current_model,
            change_summary="无模型变更"
        )


class DPModelAgent:

    def __init__(self, client):

        self.client = client

    def reply(
        self,
        user_text,
        current_model,
        history
    ):

        system_message = (
            SYSTEM_PROMPT
            + "\n当前模型 JSON：\n"
            + current_model.model_dump_json(indent=2)
            + "\n模型 JSON Schema：\n"
            + json.dumps(
                ModelSpec.model_json_schema(),
                ensure_ascii=False
            )
        )

        messages = [
            {
                "role": "system",
                "content": system_message
            }
        ]

        for item in history[-12:]:

            if item["role"] in ("user", "assistant"):

                messages.append({
                    "role": item["role"],
                    "content": item["content"]
                })

        messages.append({
            "role": "user",
            "content": user_text
        })

        content = self.client.chat(messages)

        # 解析 JSON
        start = content.find("{")
        end = content.rfind("}")

        if start < 0 or end < start:
            raise ValueError("智能体没有返回有效 JSON")

        result = json.loads(content[start:end + 1])

        model = ModelSpec.model_validate(
            result["model"]
        )

        # 同一数学模型的 ID 必须保持稳定
        model.model_id = current_model.model_id

        return AgentReply(
            assistant_message=result["assistant_message"],
            model=model,
            change_summary=result.get(
                "change_summary",
                "模型更新"
            )
        )
