import json
import logging
from urllib.parse import quote

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


class ReceptionistModel:
    def __init__(self, client: httpx.Client, settings: Settings):
        self.client = client
        self.settings = settings

    def choose(self, instruction: str, data: dict) -> dict:
        config = self.settings
        gemini = config.receptionist_provider == "gemini"
        secret = config.gemini_api_key if gemini else config.groq_api_key
        if not secret or not config.receptionist_model:
            return {}
        payload = json.dumps(data, ensure_ascii=False)
        if gemini:
            model = quote(config.receptionist_model.removeprefix("models/"), safe="")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            headers = {"x-goog-api-key": secret.get_secret_value()}
            body = {
                "systemInstruction": {"parts": [{"text": instruction}]},
                "contents": [{"parts": [{"text": payload}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
            }
        else:
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {"Authorization": f"Bearer {secret.get_secret_value()}"}
            body = {
                "model": config.receptionist_model,
                "messages": [{"role": "system", "content": instruction}, {"role": "user", "content": payload}],
                "response_format": {"type": "json_object"},
                "temperature": 0,
            }
        for _ in range(config.receptionist_attempts):
            try:
                response = self.client.post(url, json=body, headers=headers, timeout=config.receptionist_timeout)
            except httpx.TransportError:
                continue
            if response.status_code in {408, 429, 500, 502, 503, 504}:
                continue
            if not response.is_success:
                break
            try:
                result = response.json()
                if gemini:
                    content = result["candidates"][0]["content"]["parts"][0]["text"]
                    usage = result.get("usageMetadata", {})
                    counts = (usage.get("promptTokenCount"), usage.get("candidatesTokenCount"))
                else:
                    content = result["choices"][0]["message"]["content"]
                    usage = result.get("usage", {})
                    counts = (usage.get("prompt_tokens"), usage.get("completion_tokens"))
                logger.info("Receptionist model usage provider=%s input=%s output=%s", config.receptionist_provider, *counts)
                decoded = json.loads(content)
                return decoded if isinstance(decoded, dict) else {}
            except (KeyError, IndexError, TypeError, ValueError, AttributeError):
                break
        return {}
