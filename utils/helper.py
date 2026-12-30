
import logging
from datetime import date, timedelta
import re

import psycopg2

from utils.db import Db
from utils.waha import WAHA

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOTAL_TIP_DAYS = 42 * 7  # 294


# =========================================================
# REGIONS AND COUNTIES
# =========================================================

REGIONS = {
    "1": {
        "name": "Coast",
        "counties": [
            "Mombasa", "Kwale", "Kilifi",
            "Tana River", "Lamu", "Taita Taveta"
        ]
    },
    "2": {
        "name": "Eastern",
        "counties": [
            "Marsabit", "Isiolo", "Meru", "Tharaka Nithi",
            "Embu", "Kitui", "Machakos", "Makueni"
        ]
    },
    "3": {
        "name": "Central",
        "counties": [
            "Kiambu", "Murang'a", "Nyeri",
            "Kirinyaga", "Nyandarua"
        ]
    },
    "4": {
        "name": "Rift Valley",
        "counties": [
            "Turkana", "West Pokot", "Samburu", "Trans Nzoia",
            "Uasin Gishu", "Elgeyo Marakwet", "Nandi",
            "Baringo", "Laikipia", "Nakuru", "Narok",
            "Kajiado", "Kericho", "Bomet"
        ]
    },
    "5": {
        "name": "Western",
        "counties": [
            "Kakamega", "Vihiga", "Bungoma", "Busia"
        ]
    },
    "6": {
        "name": "Nairobi",
        "counties": [
            "Nairobi"
        ]
    }
}


def send_message(lid, message):
    try:
        WAHA().send_text(lid, message)

    except Exception:
        logger.exception(
            "Failed to send WhatsApp message to %s",
            lid
        )

# =========================================================
# REGISTRATION MESSAGES
# =========================================================

def language_prompt():
    return (
        "Which language would you prefer for your daily pregnancy tips?\n\n"
        "1. English\n"
        "2. Kiswahili\n\n"
        "Reply 1 or 2.\n"
        "Reply SKIP to continue in English."
    )


def region_prompt(language="en"):
    if language == "sw":
        return (
            "Asante! ❤️\n\n"
            "Tafadhali chagua eneo lako:\n\n"
            "1. Pwani\n"
            "2. Mashariki\n"
            "3. Kati\n"
            "4. Bonde la Ufa\n"
            "5. Magharibi\n"
            "6. Nairobi\n\n"
            "Jibu kwa nambari husika au SKIP kuruka hatua hii."
        )

    return (
        "Thank you! ❤️\n\n"
        "Kindly select your region:\n\n"
        "1. Coast\n"
        "2. Eastern\n"
        "3. Central\n"
        "4. Rift Valley\n"
        "5. Western\n"
        "6. Nairobi\n\n"
        "Reply with the corresponding number or SKIP."
    )


def county_prompt(region, language="en"):
    if region not in REGIONS:
        return region_prompt(language)

    counties = REGIONS[region]["counties"]

    if language == "sw":
        message = (
            f"Umechagua eneo la {REGIONS[region]['name']}.\n\n"
            "Tafadhali chagua kaunti yako:\n\n"
        )

        message += "\n".join(
            f"{i}. {county}"
            for i, county in enumerate(counties, 1)
        )

        message += "\n\nJibu kwa nambari husika au SKIP."

        return message

    message = (
        f"You selected {REGIONS[region]['name']} Region.\n\n"
        "Kindly select your county:\n\n"
    )

    message += "\n".join(
        f"{i}. {county}"
        for i, county in enumerate(counties, 1)
    )

    message += "\n\nReply with the corresponding number or SKIP."

    return message


def get_language_message(language, english, swahili):
    return swahili if language == "sw" else english


# =========================================================
# DASHBOARD STATISTICS
# =========================================================

def get_dashboard_stats():
    """Aggregate anonymous numbers for the public dashboard."""

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                # General statistics
                cursor.execute("""
                    SELECT
                        COUNT(*),
                        COUNT(*) FILTER (WHERE active),
                        COUNT(*) FILTER (
                            WHERE created_at >= NOW() - INTERVAL '7 days'
                        ),
                        COUNT(*) FILTER (
                            WHERE created_at::date = CURRENT_DATE
                        )
                    FROM mothers;
                """)

                total, active, new_7d, new_today = cursor.fetchone()

                # Daily signups
                cursor.execute("""
                    SELECT created_at::date AS d, COUNT(*)
                    FROM mothers
                    WHERE created_at::date >= CURRENT_DATE - INTERVAL '13 days'
                    GROUP BY d;
                """)

                by_day = {
                    row[0]: row[1]
                    for row in cursor.fetchall()
                }

                # Active mothers and pregnancy progress
                cursor.execute("""
                    SELECT start_week, start_date
                    FROM mothers
                    WHERE active = TRUE
                    AND start_date IS NOT NULL;
                """)

                active_rows = cursor.fetchall()

                # Tip library
                cursor.execute("SELECT day FROM tips;")

                tip_days = {
                    row[0]
                    for row in cursor.fetchall()
                }

                # Location coverage
                cursor.execute("""
                    SELECT
                        COUNT(*) FILTER (
                            WHERE county IS NOT NULL
                            AND TRIM(county) <> ''
                        ),
                        COUNT(*) FILTER (
                            WHERE county IS NULL
                            OR TRIM(county) = ''
                        )
                    FROM mothers;
                """)

                location_set, location_missing = cursor.fetchone()

                # Mothers by county
                cursor.execute("""
                    SELECT
                        county,
                        region,
                        COUNT(*) AS count
                    FROM mothers
                    WHERE county IS NOT NULL
                    AND TRIM(county) <> ''
                    GROUP BY county, region
                    ORDER BY count DESC, county ASC;
                """)

                counties = [
                    {
                        "county": row[0],
                        "region": row[1] or "Not specified",
                        "count": row[2]
                    }
                    for row in cursor.fetchall()
                ]

                # Mothers by region
                cursor.execute("""
                    SELECT
                        region,
                        COUNT(*) AS count
                    FROM mothers
                    WHERE region IS NOT NULL
                    AND TRIM(region) <> ''
                    GROUP BY region
                    ORDER BY count DESC, region ASC;
                """)

                regions = [
                    {
                        "region": row[0],
                        "count": row[1]
                    }
                    for row in cursor.fetchall()
                ]

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error building dashboard stats: %s",
            db_err
        )
        return None

    today = date.today()

    signups = []

    for i in range(13, -1, -1):
        d = today - timedelta(days=i)

        signups.append({
            "label": d.strftime("%d %b"),
            "short": d.strftime("%d") if i % 2 == 0 else "",
            "count": by_day.get(d, 0),
        })

    week_counts = {
        w: 0 for w in range(1, 43)
    }

    trimesters = {
        "first": 0,
        "second": 0,
        "third": 0
    }

    tips_due_today = 0

    for start_week, start_date in active_rows:

        elapsed = (today - start_date).days

        day = (start_week * 7) + elapsed

        week = min(
            42,
            max(1, start_week + elapsed // 7)
        )

        week_counts[week] += 1

        if week <= 13:
            trimesters["first"] += 1
        elif week <= 27:
            trimesters["second"] += 1
        else:
            trimesters["third"] += 1

        if day in tip_days:
            tips_due_today += 1

    tips_total = len(tip_days)

    return {
        "total": total,
        "active": active,
        "new_7d": new_7d,
        "new_today": new_today,
        "tips_due_today": tips_due_today,
        "tips_total": tips_total,
        "tips_coverage": min(
            100,
            tips_total / TOTAL_TIP_DAYS * 100
        ),
        "retention": (
            active / total * 100
        ) if total else 0,
        "trimesters": trimesters,
        "weeks": [
            {"week": w, "count": c}
            for w, c in week_counts.items()
        ],
        "signups": signups,

        # Location statistics
        "location_set": location_set,
        "location_missing": location_missing,
        "location_coverage": (
            location_set / total * 100
        ) if total else 0,
        "counties": counties,
        "regions": regions,
    }


# =========================================================
# MOTHER MANAGEMENT
# =========================================================

def get_mother(lid):
    """
    Returns:
    lid, start_week, start_date, language,
    region, county, registration_step
    """

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    SELECT
                        lid,
                        start_week,
                        start_date,
                        COALESCE(language, 'en'),
                        region,
                        county,
                        COALESCE(registration_step, 'complete')
                    FROM mothers
                    WHERE lid = %s;
                """, (lid,))

                return cursor.fetchone()

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error fetching mother: %s",
            db_err
        )
        return None


def create_mother(lid, start_week):
    """
    Creates a new subscriber or reactivates an existing one.

    Existing language and location preferences are preserved
    when an unsubscribed mother subscribes again.
    """

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    INSERT INTO mothers (
                        lid,
                        start_week,
                        start_date,
                        active,
                        language,
                        registration_step
                    )
                    VALUES (
                        %s, %s, %s, TRUE, 'en', 'awaiting_language'
                    )

                    ON CONFLICT (lid) DO UPDATE
                    SET active = TRUE,
                        start_week = EXCLUDED.start_week,
                        start_date = EXCLUDED.start_date;
                """, (
                    lid,
                    start_week,
                    date.today()
                ))

                db.conn.commit()

                return True

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error creating mother: %s",
            db_err
        )
        return False


def deactivate_mother(lid):
    """Only unsubscribe should deactivate a mother."""

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET active = FALSE
                    WHERE lid = %s;
                """, (lid,))

                db.conn.commit()

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error deactivating mother: %s",
            db_err
        )


def get_active_mothers():
    """
    Retains the original three-column tuple structure
    to avoid breaking the existing daily GitHub Actions script.
    """

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    SELECT
                        lid,
                        start_week,
                        start_date,
                        COALESCE(language, 'en'),
                        region,
                        county,
                        COALESCE(registration_step, 'complete')
                    FROM mothers
                    WHERE start_date IS NOT NULL
                    AND active = TRUE;
                """)

                return cursor.fetchall()

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error fetching active mothers: %s",
            db_err
        )
        return None


def get_mother_language(lid):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    SELECT COALESCE(language, 'en')
                    FROM mothers
                    WHERE lid = %s;
                """, (lid,))

                result = cursor.fetchone()

                return result[0] if result else "en"

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error fetching mother language: %s",
            db_err
        )
        return "en"


def update_mother_week(lid, new_week):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET active = TRUE,
                        start_week = %s,
                        start_date = CURRENT_DATE
                    WHERE lid = %s
                    RETURNING
                        lid,
                        start_week,
                        start_date,
                        COALESCE(language, 'en'),
                        region,
                        county,
                        COALESCE(registration_step, 'complete');
                """, (new_week, lid))

                mother = cursor.fetchone()

                db.conn.commit()

                return mother

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error updating mother: %s",
            db_err
        )
        return None


# =========================================================
# REGISTRATION PREFERENCES
# =========================================================

def update_registration_step(lid, step):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET registration_step = %s
                    WHERE lid = %s;
                """, (step, lid))

                db.conn.commit()

                return True

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error updating registration step: %s",
            db_err
        )
        return False


def update_mother_language(lid, language):
    if language not in ("en", "sw"):
        return False

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET language = %s
                    WHERE lid = %s;
                """, (language, lid))

                db.conn.commit()

                return True

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error updating language: %s",
            db_err
        )
        return False


def update_mother_region(lid, region):
    if region not in REGIONS:
        return False

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET region = %s,
                        county = NULL,
                        registration_step = 'awaiting_county'
                    WHERE lid = %s;
                """, (
                    REGIONS[region]["name"],
                    lid
                ))

                db.conn.commit()

                return True

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error updating region: %s",
            db_err
        )
        return False


def update_mother_county(lid, county):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:

                cursor.execute("""
                    UPDATE mothers
                    SET county = %s,
                        registration_step = 'complete'
                    WHERE lid = %s;
                """, (county, lid))

                db.conn.commit()

                return True

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error updating county: %s",
            db_err
        )
        return False


# =========================================================
# PREGNANCY WEEK EXTRACTION
# =========================================================

def extract_week(message):
    if not message:
        return None

    message = message.lower().strip()

    match = re.search(
        r'\b(?:weeks?|wks?|wk|wiki)(?:\s+ya)?\s*[:\-]?\s*(\d{1,2})\b',
        message
    )

    if not match:
        match = re.fullmatch(r'\s*(\d{1,2})\s*', message)

    if not match:
        return None

    week = int(match.group(1))

    if 1 <= week <= 42:
        return week

    return None


# =========================================================
# DAILY TIP MANAGEMENT
# =========================================================

def get_current_day(start_week, start_date):
    elapsed_days = (date.today() - start_date).days

    return (start_week * 7) + elapsed_days


def get_tip(day, language="en"):
    """
    Returns a database tuple, preserving the original
    get_tip() return structure.

    Kiswahili falls back to English if translation is missing.
    Appends an invitation to chat with PregnaTips.
    """

    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        CASE
                            WHEN %s = 'sw'
                            THEN COALESCE(
                                NULLIF(message_sw, ''),
                                message
                            )
                            ELSE message
                        END
                    FROM tips
                    WHERE day = %s;
                """, (language, day))

                result = cursor.fetchone()

                if not result:
                    return None

                tip = result[0] or ""

                if language == "sw":
                    footer = (
                        "\n\n💬 *Una swali au jambo linalokusumbua?*\n"
                        "Jibu ujumbe huu moja kwa moja na uzungumze "
                        "na PregnaTips kupitia WhatsApp. "
                        "Tuko hapa kukusaidia katika safari yako "
                        "ya ujauzito. ❤️"
                    )
                else:
                    footer = (
                        "\n\n💬 *Have a question or concern?*\n"
                        "Simply reply to this message and chat "
                        "directly with PregnaTips on WhatsApp. "
                        "We're here to support you throughout "
                        "your pregnancy. ❤️"
                    )

                return (tip.rstrip() + footer,)

    except psycopg2.Error as db_err:
        logger.exception(
            "Database error fetching tip: %s",
            db_err
        )
        return None
                           

def get_tip_for_mother(mother):
    # Original tuple structure:
    # lid, start_week, start_date

    day = get_current_day(
        mother[1],
        mother[2]
    )

    # Support both original three-column tuples and
    # expanded seven-column get_mother() tuples.
    if len(mother) > 3:
        language = mother[3] or "en"
    else:
        language = get_mother_language(mother[0])

    tip = get_tip(day, language)

    return tip[0] if tip else None


def send_tip_to_mother(mother):
    if not mother:
        return

    tip = get_tip_for_mother(mother)

    if tip:
        start_week = mother[1]
        start_date = mother[2]

        days_elapsed = (date.today() - start_date).days

        current_day = (
            (start_week - 1) * 7
            + days_elapsed
            + 1
        )

        current_week = (current_day - 1) // 7 + 1

        message = (
            f"*Day {current_day} · Week {current_week}*\n"
            f"{tip}"
        )

        try:
            WAHA().send_text(
                mother[0],
                message
            )

        except Exception:
            logger.exception(
                "Failed to send tip to mother %s",
                mother[0]
            )

    else:
        logger.warning(
            "No tip found for mother %s",
            mother[0]
        )
