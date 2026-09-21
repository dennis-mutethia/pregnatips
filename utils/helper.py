


import logging
from datetime import date
import re

import psycopg2

from utils.db import Db

# Configure logging for debugging and monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_active_mothers():
    try:
        with Db() as db:
            with db.conn.cursor() as cursor:
                cursor.execute("""
                    SELECT lid, start_week, start_date
                    FROM mothers
                    WHERE start_date IS NOT NULL
                    AND active = TRUE;
                    """,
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
                    (lid,),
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
                    INSERT INTO mothers (lid, start_week, start_date)
                    VALUES (%s, %s, %s)
                    RETURNING lid;
                    """,
                    (lid, start_week, date.today()),
                )
                return cursor.fetchone()
    
    except psycopg2.Error as db_err:
        logger.exception("Database error inserting into db: %s", db_err)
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
                    (day,),
                )
                return cursor.fetchone()
    
    except psycopg2.Error as db_err:
        logger.exception("Database error fetching from db: %s", db_err)
        return None      
    

def get_tip_for_mother(mother):
    day = get_current_day(
        mother["start_week"],
        mother["start_date"]
    )

    return get_tip(day)