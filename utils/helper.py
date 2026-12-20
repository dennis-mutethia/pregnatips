


import logging
from datetime import date
import re

import psycopg2

from utils.db import Db
from utils.waha import WAHA

# Configure logging for debugging and monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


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
    match = re.search(r'\b(?:week\s*)?(\d{1,2})\b', message.lower())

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
        print(
            mother[0],  # mother["lid"]
            tip
        )
        
        WAHA().send_text(
            mother[0],  # mother["lid"]
            tip
        )