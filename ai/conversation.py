
from utils.db import Db


class AIConversation:

    def get_history(self, lid, limit=10):
        query = """
            SELECT m.role, m.content
            FROM ai_messages m
            JOIN ai_conversations c
                ON c.id = m.conversation_id
            WHERE c.lid = %s
            ORDER BY m.created_at DESC
            LIMIT %s;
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
        try:
            with Db() as db:
                with db.conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO ai_conversations (lid)
                        VALUES (%s)
                        ON CONFLICT (lid)
                        DO UPDATE SET updated_at = NOW()
                        RETURNING id;
                        """,
                        (lid,),
                    )

                    conversation_id = cursor.fetchone()[0]

                    cursor.execute(
                        """
                        INSERT INTO ai_messages
                            (conversation_id, role, content)
                        VALUES (%s, %s, %s);
                        """,
                        (conversation_id, role, content),
                    )

                db.conn.commit()

        except Exception as exc:
            print(f"AI message saving error: {exc}")

    def clear_history(self, lid):
        try:
            with Db() as db:
                with db.conn.cursor() as cursor:
                    cursor.execute(
                        """
                        DELETE FROM ai_conversations
                        WHERE lid = %s;
                        """,
                        (lid,),
                    )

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
