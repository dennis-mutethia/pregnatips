
import json
import logging
import re

from .conversation import get_history, save_message
from .provider import chat_completion, AIProviderError
from .prompts import SYSTEM_PROMPT
from .safety import contains_urgent_warning, urgent_response
from .web_search import search_medical_sources
from .tools import (
    TOOL_DEFINITIONS,
    execute_tool,
    get_current_pregnancy_context,
)

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_HISTORY_MESSAGES = 10
MAX_RESPONSE_WORDS = 100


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


def _medical_search_query(message, context=None):
    """
    Return a general medical search topic.

    Never send personal names, phone numbers or identifying
    details from a mother's WhatsApp message to the search provider.
    """

    text = (message or "").lower()
    context = context or {}

    development_terms = (
        "baby development",
        "baby developing",
        "fetal development",
        "foetal development",
        "pregnancy week",
        "weeks pregnant",
        "baby size",
        "baby weight",
        "fetal weight",
        "foetal weight",
        "baby length",
        "fetal length",
        "foetal length",
        "baby growth",
        "baby movement",
        "quickening",
        "heartbeat",
        "heart beat",
        "baby's heart",
        "baby brain",
        "baby lungs",
    )

    medication_terms = (
        "medication",
        "medicine",
        "drug safety",
        "painkiller",
        "antibiotic",
        "supplement",
        "vitamin",
        "paracetamol",
        "ibuprofen",
    )

    symptom_terms = (
        "bleeding",
        "abdominal pain",
        "stomach pain",
        "headache",
        "swelling",
        "fever",
        "vomiting",
        "nausea",
        "nauseous",
        "morning sickness",
        "dizziness",
        "discharge",
        "contractions",
        "pregnancy symptoms",
        "warning signs",
    )

    nutrition_terms = (
        "pregnancy diet",
        "food during pregnancy",
        "nutrition during pregnancy",
        "what should i eat",
        "foods to avoid",
        "drinking water",
    )

    if any(term in text for term in development_terms):

        week = context.get("pregnancy_week")

        if week:
            return (
                f"fetal development and growth "
                f"during pregnancy week {week}"
            )

        return "fetal development and growth during pregnancy"

    if any(term in text for term in medication_terms):
        return (
            "medication and supplement safety during pregnancy"
        )

    if any(term in text for term in symptom_terms):
        return (
            "pregnancy symptoms nausea and warning signs "
            "medical guidance"
        )

    if any(term in text for term in nutrition_terms):
        return (
            "maternal nutrition and food safety during pregnancy"
        )

    return None


def _limit_response_words(message, maximum=MAX_RESPONSE_WORDS):
    """
    Limit ordinary AI responses without shortening emergency warnings.
    """

    words = message.split()

    if len(words) <= maximum:
        return message

    shortened = " ".join(words[:maximum])

    sentence_matches = list(
        re.finditer(r'[.!?](?=\s|$)', shortened)
    )

    if sentence_matches:

        last_sentence = sentence_matches[-1].end()

        candidate = shortened[:last_sentence].strip()

        if len(candidate.split()) >= 20:
            return candidate

    return shortened.rstrip(" ,;:") + "…"


def format_whatsapp_message(message):
    """
    Convert common Markdown formatting into WhatsApp-compatible text.
    """

    if not message:
        return ""

    message = str(message).strip()

    message = message.replace(
        "\r\n",
        "\n"
    ).replace("\r", "\n")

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

        # Convert Markdown table rows into bullets.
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

            if table_headers is None:
                table_headers = cells
                continue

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

        stripped = re.sub(
            r"[ \t]+",
            " ",
            stripped
        )

        output.append(stripped)

    message = "\n".join(output)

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

    # -----------------------------------------------------
    # GET AUTHORITATIVE MOTHER PROFILE
    # -----------------------------------------------------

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

    saved_week = context.get("pregnancy_week")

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
        }
    ]

    # -----------------------------------------------------
    # AUTOMATIC TRUSTED MEDICAL SOURCE SEARCH
    # -----------------------------------------------------

    search_query = _medical_search_query(
        message,
        context
    )

    medical_sources = None

    if search_query:

        try:

            medical_sources = search_medical_sources(
                search_query
            )

        except Exception:

            logger.exception(
                "Automatic medical search failed"
            )

            medical_sources = {
                "results": [],
                "note": "Medical-source search unavailable."
            }

    # -----------------------------------------------------
    # PREVIOUS CONVERSATION
    # -----------------------------------------------------

    messages.extend(history)

    # -----------------------------------------------------
    # AUTHORITATIVE PROFILE INSTRUCTIONS
    # -----------------------------------------------------

    profile_instructions = (
        "AUTHORITATIVE SAVED PREGNANCY PROFILE:\n"
        + json.dumps(
            context,
            default=str,
            ensure_ascii=False
        )
        + """

IMPORTANT PERSONALIZATION RULES:

1. The pregnancy_week in this saved profile is the
   authoritative current pregnancy week.

2. Never infer the mother's current pregnancy week
   from previous conversations.

3. Previous questions about week 15, week 20 or any
   other pregnancy week do not mean that the mother
   is currently in that week.

4. Conversation history must NEVER override the
   saved pregnancy profile.

5. When answering personal pregnancy questions,
   use the pregnancy_week from this profile.

6. If pregnancy_week is unavailable, do not guess
   or infer it from conversation history.

7. If the mother asks about a different pregnancy
   week for educational purposes, answer about that
   requested week without changing her saved profile.

8. Never expose internal database details.

9. The saved language preference must be followed
   even when previous conversations used another language.
"""
    )

    # Add this AFTER conversation history so the latest
    # authoritative profile instructions are explicit.
    messages.append({
        "role": "system",
        "content": profile_instructions
    })

    # -----------------------------------------------------
    # MEDICAL SOURCE INSTRUCTIONS
    # -----------------------------------------------------

    if medical_sources is not None:

        messages.append({
            "role": "system",
            "content": (
                "MEDICAL SOURCE SEARCH RESULTS:\n"
                + json.dumps(
                    medical_sources,
                    default=str,
                    ensure_ascii=False
                )
                + "\n\n"
                "Use these results carefully. Search snippets are not "
                "full articles or independently verified clinical "
                "guidance. Do not invent measurements or statistics. "
                "If the sources do not establish a precise fact, "
                "do not provide a guessed figure. Explain uncertainty "
                "briefly. Never claim to have read the full article."
            ),
        })

    # -----------------------------------------------------
    # CURRENT USER MESSAGE
    # -----------------------------------------------------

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

                response = _limit_response_words(response)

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
