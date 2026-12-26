


import logging
from datetime import date, timedelta
import re

import psycopg2

from utils.db import Db
from utils.waha import WAHA

# Configure logging for debugging and monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


TOTAL_TIP_DAYS = 42 * 7  # 294


def get_dashboard_stats():
    """Aggregate, anonymous numbers for the dashboard. No phone numbers leave this function."""
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                # Totals
                cursor.execute("""
                    SELECT
                        COUNT(*),
                        COUNT(*) FILTER (WHERE active),
                        COUNT(*) FILTER (WHERE created_at >= NOW() - INTERVAL '7 days'),
                        COUNT(*) FILTER (WHERE created_at::date = CURRENT_DATE)
                    FROM mothers;
                """)
                total, active, new_7d, new_today = cursor.fetchone()

                # Sign-ups per day, last 14 days
                cursor.execute("""
                    SELECT created_at::date AS d, COUNT(*)
                    FROM mothers
                    WHERE created_at::date >= CURRENT_DATE - INTERVAL '13 days'
                    GROUP BY d;
                """)
                by_day = {row[0]: row[1] for row in cursor.fetchall()}

                # Active mothers (for current week + tips due today)
                cursor.execute("""
                    SELECT start_week, start_date
                    FROM mothers
                    WHERE active = TRUE AND start_date IS NOT NULL;
                """)
                active_rows = cursor.fetchall()

                # Tip library
                cursor.execute("SELECT day FROM tips;")
                tip_days = {row[0] for row in cursor.fetchall()}

    except psycopg2.Error as db_err:
        logger.exception("Database error building dashboard stats: %s", db_err)
        return None

    today = date.today()

    # Sign-ups chart
    signups = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        signups.append({
            "label": d.strftime("%d %b"),
            "short": d.strftime("%d") if i % 2 == 0 else "",
            "count": by_day.get(d, 0),
        })

    # Current week / trimester / tips due
    week_counts = {w: 0 for w in range(1, 43)}
    trimesters = {"first": 0, "second": 0, "third": 0}
    tips_due_today = 0

    for start_week, start_date in active_rows:
        elapsed = (today - start_date).days
        day = (start_week * 7) + elapsed          # same formula as get_current_day()
        week = min(42, max(1, start_week + elapsed // 7))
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
        "tips_coverage": min(100, tips_total / TOTAL_TIP_DAYS * 100),
        "retention": (active / total * 100) if total else 0,
        "trimesters": trimesters,
        "weeks": [{"week": w, "count": c} for w, c in week_counts.items()],
        "signups": signups,
    }

def deactivate_mother(lid):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    UPDATE mothers 
                    SET active = FALSE 
                    WHERE lid = %s
                """, (lid,))
                db.conn.commit()
        
    except psycopg2.Error as db_err:
        logger.exception("Database error updating mother: %s", db_err)


def get_active_mothers():
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    SELECT lid, start_week, start_date
                    FROM mothers
                    WHERE start_date IS NOT NULL
                    AND active = TRUE;
                    """
                )
                return cursor.fetchall()
    
    except psycopg2.Error as db_err:
        logger.exception("Database error fetching from db: %s", db_err)
        return None

def get_mother(lid):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    SELECT lid, start_week, start_date
                    FROM mothers
                    WHERE lid = %s;
                    """,
                    (lid,)
                )
                return cursor.fetchone()
    
    except psycopg2.Error as db_err:
        logger.exception("Database error fetching from db: %s", db_err)
        return None      


def create_mother(lid, start_week):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO mothers (lid, start_week, start_date, active)
                    VALUES (%s, %s, %s, TRUE)
                    ON CONFLICT (lid) DO UPDATE
                    SET active = TRUE,
                        start_week = EXCLUDED.start_week,
                        start_date = EXCLUDED.start_date;
                    """,
                    (lid, start_week, date.today())
                )
                db.conn.commit()

    except psycopg2.Error as db_err:
        logger.exception("Database error inserting into db: %s", db_err)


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
                    RETURNING lid, start_week, start_date;
                    """,
                    (new_week, lid)
                )

                mother = cursor.fetchone()
                db.conn.commit()

                return mother

    except psycopg2.Error as db_err:
        logger.exception("Database error updating mother: %s", db_err)
        return None
    
def extract_week(message):
    match = re.search(r'\b(?:weeks?\s*)?(\d{1,2})\b', message.lower())

    if not match:
        return None

    week = int(match.group(1))

    if 1 <= week <= 42:
        return week

    return None


def get_current_day(start_week, start_date):
    elapsed_days = (date.today() - start_date).days
    return (start_week * 7) + elapsed_days


def get_tip(day):
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    SELECT message
                    FROM tips
                    WHERE day = %s;
                    """,
                    (day,)
                )
                return cursor.fetchone()
    
    except psycopg2.Error as db_err:
        logger.exception("Database error fetching from db: %s", db_err)
        return None      
    

def get_tip_for_mother(mother):
    #lid, start_week, start_date
    day = get_current_day(
        mother[1],  # mother["start_week"]
        mother[2]   # mother["start_date"]
    )

    tip = get_tip(day)
    return tip[0] if tip else None


def send_tip_to_mother(mother):
    tip = get_tip_for_mother(mother)

    if tip:
        start_week = mother[1]
        start_date = mother[2]

        days_elapsed = (date.today() - start_date).days
        current_day = (start_week - 1) * 7 + days_elapsed + 1
        current_week = (current_day - 1) // 7 + 1

        message = (
            f"*Day {current_day} · Week {current_week}*\n"
            f"{tip}"
        )

        WAHA().send_text(
            mother[0],
            message
        )