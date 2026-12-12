
import requests


class OpenAICompatibleClient:

    def __init__(
        self,
        base_url,
        model,
        api_key=""
    ):

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def chat(self, messages):

        url = (
            self.base_url
            + "/chat/completions"
        )

        headers = {
            "Content-Type": "application/json"
        }

        if self.api_key:
            headers["Authorization"] = (
                f"Bearer {self.api_key}"
            )

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2
        }

        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=120
        )

        response.raise_for_status()

        result = response.json()

        return result["choices"][0]["message"]["content"]
