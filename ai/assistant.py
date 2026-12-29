
import json
import logging
import re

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


def format_whatsapp_message(message):
    """
    Convert common Markdown formatting into WhatsApp-compatible text.
    """

    if not message:
        return ""

    message = str(message).strip()

    # Normalize line endings.
    message = message.replace("\r\n", "\n").replace("\r", "\n")

    lines = message.split("\n")
    output = []

    table_headers = None

    for line in lines:

        stripped = line.strip()

        # Remove Markdown table separator rows.
        if (
            stripped.startswith("|")
            and re.fullmatch(r"[\|\-\:\s]+", stripped)
        ):
            continue

        # Detect Markdown table rows.
        if "|" in stripped and stripped.startswith("|"):

            cells = [
                cell.strip()
                for cell in stripped.strip("|").split("|")
            ]

            cells = [
                cell for cell in cells
                if cell
            ]

            if not cells:
                continue

            # First table row contains column headings.
            if table_headers is None:
                table_headers = cells
                continue

            # Convert each table row into readable bullets.
            for index, value in enumerate(cells):

                if index < len(table_headers):
                    heading = table_headers[index]

                    output.append(
                        f"• *{heading}:* {value}"
                    )

                else:
                    output.append(f"• {value}")

            output.append("")
            continue

        # End table processing when normal text resumes.
        if table_headers is not None:
            table_headers = None

        # Remove Markdown heading symbols.
        stripped = re.sub(
            r"^#{1,6}\s*",
            "",
            stripped
        )

        # Convert Markdown bold to WhatsApp bold.
        stripped = stripped.replace("**", "*")

        # Convert Markdown bullet markers.
        stripped = re.sub(
            r"^\s*[-+]\s+",
            "• ",
            stripped
        )

        # Remove excessive spaces.
        stripped = re.sub(
            r"[ \t]+",
            " ",
            stripped
        )

        output.append(stripped)

    message = "\n".join(output)

    # Clean up excessive blank lines.
    message = re.sub(
        r"\n{3,}",
        "\n\n",
        message
    )

    return message.strip()


def handle_message(lid, message):
    message = str(message or "").strip()

    if not message:
        return None

    try:
        context = get_current_pregnancy_context(lid)

    except Exception:
        logger.exception(
            "Could not retrieve pregnancy context for %s",
            lid
        )

        return _fallback_message("en")

    if not context.get("subscribed"):
        return None

    language = _language_from_context(context)

    # -----------------------------------------------------
    # URGENT MEDICAL WARNING
    # -----------------------------------------------------

    if contains_urgent_warning(message):

        response = urgent_response(language)

        save_message(lid, "user", message)
        save_message(lid, "assistant", response)

        return format_whatsapp_message(response)

    # -----------------------------------------------------
    # SAVE USER MESSAGE AND LOAD CONVERSATION
    # -----------------------------------------------------

    save_message(lid, "user", message)

    history = get_history(
        lid,
        MAX_HISTORY_MESSAGES
    )

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "system",
            "content": (
                "Saved pregnancy context for this sender:\n"
                + json.dumps(
                    context,
                    default=str,
                    ensure_ascii=False
                )
                + "\nUse this information when relevant. "
                "Never expose internal database details."
            ),
        },
    ]

    messages.extend(history)

    if (
        not history
        or history[-1].get("content") != message
    ):

        messages.append({
            "role": "user",
            "content": message
        })

    # -----------------------------------------------------
    # AI RESPONSE AND TOOL EXECUTION
    # -----------------------------------------------------

    try:

        for _ in range(MAX_TOOL_ROUNDS):

            result = chat_completion(
                messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )

            tool_calls = result.get("tool_calls") or []

            # ---------------------------------------------
            # FINAL AI RESPONSE
            # ---------------------------------------------

            if not tool_calls:

                response = (
                    result.get("content") or ""
                ).strip()

                if not response:
                    response = _fallback_message(language)

                response = format_whatsapp_message(response)

                save_message(
                    lid,
                    "assistant",
                    response
                )

                return response

            # ---------------------------------------------
            # PROCESS TOOL CALLS
            # ---------------------------------------------

            messages.append({
                "role": "assistant",
                "content": result.get("content"),
                "tool_calls": tool_calls,
            })

            for tool_call in tool_calls:

                function = tool_call.get("function") or {}

                tool_name = function.get("name")

                raw_arguments = (
                    function.get("arguments") or "{}"
                )

                try:

                    arguments = json.loads(raw_arguments)

                    if not isinstance(arguments, dict):
                        raise ValueError(
                            "Tool arguments must be an object"
                        )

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
                        "error": (
                            "This information is temporarily unavailable."
                        )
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

        logger.warning(
            "AI reached maximum tool rounds for %s",
            lid
        )

    except AIProviderError:

        logger.exception(
            "Groq provider error for %s",
            lid
        )

    except Exception:

        logger.exception(
            "Unexpected AI assistant error for %s",
            lid
        )

    # -----------------------------------------------------
    # FALLBACK RESPONSE
    # -----------------------------------------------------

    response = format_whatsapp_message(
        _fallback_message(language)
    )

    save_message(
        lid,
        "assistant",
        response
    )

    return response
