import os
from typing import Optional

import psycopg2
from dotenv import load_dotenv


class Db:
    """Simple PostgreSQL connection helper.

    Responsibilities:
    - Load DATABASE_URL from environment (using python-dotenv when available).
    - Lazily create a psycopg2 connection and keep it on the instance.
    - Provide helpers to ensure the connection is usable and to close it.

    Notes:
    - This class intentionally keeps a plain psycopg2 connection (not a pool).
      For production usage with concurrency, consider using a connection pool
      such as psycopg2.pool.SimpleConnectionPool or a higher-level library.
    """

    def __init__(self) -> None:
        load_dotenv()  # safe no-op if no .env present
        self.database_url: Optional[str] = os.getenv("DATABASE_URL")
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is not set in environment")

        # psycopg2 connection object (created lazily)
        self.conn: Optional[psycopg2.extensions.connection] = None

    def _connect(self) -> psycopg2.extensions.connection:
        """Create a new psycopg2 connection.

        Raises RuntimeError when connection cannot be established.
        """
        try:
            return psycopg2.connect(self.database_url)
        except Exception as exc:  # keep broad to bubble auth/network errors
            raise RuntimeError(f"failed to connect to database: {exc}") from exc

    def ensure_connection(self) -> psycopg2.extensions.connection:
        """Return a usable psycopg2 connection, reconnecting if necessary.

        The returned connection is ready for use and will be stored on the
        instance for subsequent calls.
        """
        # Create connection if we don't have one
        if self.conn is None:
            self.conn = self._connect()
            return self.conn

        # If connection was closed (connection.closed is 0 when open)
        try:
            if getattr(self.conn, "closed", 1):
                self.conn = self._connect()
                return self.conn

            # Quick lightweight check to ensure connection is alive
            with self.conn.cursor() as cur:
                cur.execute("SELECT 1")
                _ = cur.fetchone()
        except psycopg2.Error:
            # Recreate connection on any database-related error (cursor execution
            # or connection state). Let non-psycopg2 exceptions propagate.
            self.conn = self._connect()

        return self.conn

    def close(self) -> None:
        """Close the held connection if open."""
        try:
            if self.conn and not getattr(self.conn, "closed", True):
                self.conn.close()
        finally:
            self.conn = None

    # Convenience context manager support so callers can use `with Db() as db:`
    def __enter__(self) -> "Db":
        self.ensure_connection()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

