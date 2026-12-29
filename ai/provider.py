
import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


class AIProviderError(Exception):
    pass


def chat_completion(messages, tools=None, tool_choice="auto"):
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise AIProviderError("GROQ_API_KEY is not configured")

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    timeout = int(os.getenv("AI_TIMEOUT_SEC", "25"))

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "max_completion_tokens": 900,
    }

    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice

    try:
        response = requests.post(
            GROQ_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout,
        )

        response.raise_for_status()

        data = response.json()
        return data["choices"][0]["message"]

    except requests.RequestException as exc:
        logger.exception("Groq request failed")
        raise AIProviderError(
            "The AI service is temporarily unavailable"
        ) from exc

    except (KeyError, IndexError, TypeError, ValueError) as exc:
        logger.exception("Unexpected Groq response")
        raise AIProviderError(
            "The AI service returned an invalid response"
        ) from exc
