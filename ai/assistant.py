
import json
import logging

from .conversation import get_history, save_message
from .provider import chat_completion, AIProviderError
from .prompts import SYSTEM_PROMPT
from .safety import contains_urgent_warning, urgent_response
from .tools import (
    TOOL_DEFINITIONS,
    execute_tool,
    get_current_pregnancy_context,
)

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_HISTORY_MESSAGES = 10


def _language_from_context(context):
    language = context.get("language", "en")

    return "sw" if language == "sw" else "en"


def _fallback_message(language):
    if language == "sw":
        return (
            "Samahani, kwa sasa nina changamoto ya kujibu ujumbe wako. "
            "Tafadhali jaribu tena baada ya muda mfupi. ❤️"
        )

    return (
        "Sorry, I'm having trouble responding right now. "
        "Please try again shortly. ❤️"
    )


def handle_message(lid, message):
    """
    Handle an ordinary WhatsApp message from an existing PregnaTips mother.
    """

    message = str(message or "").strip()

    if not message:
        return None

    try:
        context = get_current_pregnancy_context(lid)
    except Exception:
        logger.exception("Could not retrieve pregnancy context for %s", lid)
        return _fallback_message("en")

    if not context.get("subscribed"):
        return None

    language = _language_from_context(context)

    # Check for potentially urgent symptoms before sending the message to AI.
    if contains_urgent_warning(message):
        response = urgent_response(language)

        save_message(lid, "user", message)
        save_message(lid, "assistant", response)

        return response

    save_message(lid, "user", message)

    history = get_history(lid, MAX_HISTORY_MESSAGES)

    # The current user message was already saved, so history includes it.
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        }
    ]

    messages.append({
        "role": "system",
        "content": (
            "Saved pregnancy context for this sender:\n"
            + json.dumps(context, default=str, ensure_ascii=False)
            + "\nUse this information when relevant. "
            "Never expose internal database details."
        ),
    })

    messages.extend(history)

    # Avoid sending the current message twice if history includes it.
    if not history or history[-1].get("content") != message:
        messages.append({
            "role": "user",
            "content": message,
        })

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            result = chat_completion(
                messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )

            tool_calls = result.get("tool_calls") or []

            if not tool_calls:
                response = (result.get("content") or "").strip()

                if not response:
                    response = _fallback_message(language)

                save_message(lid, "assistant", response)

                return response

            # Preserve the assistant tool-call message in the conversation.
            messages.append({
                "role": "assistant",
                "content": result.get("content"),
                "tool_calls": tool_calls,
            })

            for tool_call in tool_calls:
                function = tool_call.get("function") or {}
                tool_name = function.get("name")
                raw_arguments = function.get("arguments") or "{}"

                try:
                    arguments = json.loads(raw_arguments)

                    if not isinstance(arguments, dict):
                        raise ValueError("Tool arguments must be an object")

                    tool_result = execute_tool(
                        tool_name,
                        arguments,
                        lid,
                    )

                except Exception as exc:
                    logger.warning(
                        "AI tool execution failed (%s): %s",
                        tool_name,
                        exc,
                    )
                    tool_result = {
                        "error": "This information is temporarily unavailable."
                    }

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.get("id"),
                    "content": json.dumps(
                        tool_result,
                        default=str,
                        ensure_ascii=False,
                    ),
                })

        logger.warning("AI reached maximum tool rounds for %s", lid)

    except AIProviderError:
        logger.exception("Groq provider error for %s", lid)

    except Exception:
        logger.exception("Unexpected AI assistant error for %s", lid)

    response = _fallback_message(language)
    save_message(lid, "assistant", response)

    return response
