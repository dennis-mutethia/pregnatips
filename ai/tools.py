
import logging
from datetime import date

from utils.db import Db
from .web_search import search_medical_sources

logger = logging.getLogger(__name__)


def get_current_pregnancy_context(lid):
    """Retrieve the calling mother's own pregnancy information."""

    with Db() as db:
        with db.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT start_week, start_date, COALESCE(language, 'en'),
                       region, county, active
                FROM mothers
                WHERE lid = %s;
                """,
                (lid,),
            )
            row = cursor.fetchone()

    if not row:
        return {"subscribed": False}

    start_week, start_date, language, region, county, active = row

    elapsed = max(
        0,
        (date.today() - start_date).days
    ) if start_date else 0

    current_week = min(
        42,
        max(1, int(start_week) + elapsed // 7)
    )

    return {
        "subscribed": bool(active),
        "pregnancy_week": current_week,
        "language": language or "en",
        "region": region,
        "county": county,
    }


def get_weekly_tips(week):
    try:
        week = int(week)
    except (TypeError, ValueError):
        return {"error": "Invalid pregnancy week."}

    if week < 1 or week > 42:
        return {"error": "Pregnancy week must be between 1 and 42."}

    first_day = (week - 1) * 7 + 1
    last_day = week * 7

    with Db() as db:
        with db.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT day, message, message_sw
                FROM tips
                WHERE day BETWEEN %s AND %s
                ORDER BY day;
                """,
                (first_day, last_day),
            )
            rows = cursor.fetchall()

    return {
        "week": week,
        "tips": [
            {
                "day": row[0],
                "english": row[1],
                "kiswahili": row[2] or None,
            }
            for row in rows
        ],
    }


def search_pregnancy_tips(query):
    query = " ".join(str(query or "").split())[:160]

    if not query:
        return {"tips": []}

    pattern = f"%{query}%"

    with Db() as db:
        with db.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT day, message, message_sw
                FROM tips
                WHERE message ILIKE %s
                   OR COALESCE(message_sw, '') ILIKE %s
                ORDER BY day
                LIMIT 6;
                """,
                (pattern, pattern),
            )
            rows = cursor.fetchall()

    return {
        "tips": [
            {
                "day": row[0],
                "english": row[1],
                "kiswahili": row[2] or None,
            }
            for row in rows
        ]
    }


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_pregnancy_context",
            "description": (
                "Get the current pregnancy week, saved language preference "
                "and subscription status for this WhatsApp sender. No arguments."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weekly_tips",
            "description": (
                "Retrieve existing PregnaTips database tips for a pregnancy week."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "week": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 42,
                    }
                },
                "required": ["week"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_pregnancy_tips",
            "description": (
                "Search the existing PregnaTips tips table for relevant content."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "maxLength": 160,
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_medical_sources",
            "description": (
                "Search public pregnancy and maternal-health guidance from WHO, "
                "Kenya Ministry of Health, NHS, CDC, ACOG or UNICEF. Use a general "
                "topic only; never include names, phone numbers or identifying details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "maxLength": 240,
                    }
                },
                "required": ["query"],
            },
        },
    },
]


def execute_tool(name, arguments, lid):
    """Execute only explicitly permitted AI tools."""

    arguments = arguments or {}

    if name == "get_current_pregnancy_context":
        return get_current_pregnancy_context(lid)

    if name == "get_weekly_tips":
        return get_weekly_tips(arguments.get("week"))

    if name == "search_pregnancy_tips":
        return search_pregnancy_tips(arguments.get("query", ""))

    if name == "search_medical_sources":
        return search_medical_sources(arguments.get("query", ""))

    raise ValueError(f"Tool is not permitted: {name}")
