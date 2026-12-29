
from utils.db import Db


class AIConversation:

    def get_history(self, lid, limit=10):
        query = """
            SELECT role, content
            FROM ai_conversations
            WHERE lid = %s
            ORDER BY created_at DESC
            LIMIT %s
        """

        try:
            with Db() as db:
                with db.conn.cursor() as cursor:
                    cursor.execute(query, (lid, limit))
                    rows = cursor.fetchall()

            return [
                {"role": row[0], "content": row[1]}
                for row in reversed(rows)
            ]

        except Exception as exc:
            print(f"AI history retrieval error: {exc}")
            return []

    def save_message(self, lid, role, content):
        query = """
            INSERT INTO ai_conversations (lid, role, content)
            VALUES (%s, %s, %s)
        """

        try:
            with Db() as db:
                with db.conn.cursor() as cursor:
                    cursor.execute(query, (lid, role, content))
                db.conn.commit()

        except Exception as exc:
            print(f"AI message saving error: {exc}")

    def clear_history(self, lid):
        query = """
            DELETE FROM ai_conversations
            WHERE lid = %s
        """

        try:
            with Db() as db:
                with db.conn.cursor() as cursor:
                    cursor.execute(query, (lid,))
                db.conn.commit()

        except Exception as exc:
            print(f"AI history clearing error: {exc}")


_conversation = AIConversation()


def get_history(lid, limit=10):
    return _conversation.get_history(lid, limit)


def save_message(lid, role, content):
    _conversation.save_message(lid, role, content)


def clear_history(lid):
    _conversation.clear_history(lid)
