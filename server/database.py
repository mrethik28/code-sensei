import logging
import os
from pathlib import Path
from sqlite3 import DatabaseError, connect

logger = logging.getLogger(__name__)

# Resolve next to this file, so the database is the same whatever the working directory.
DB_PATH = Path(os.getenv("CODE_SENSEI_DB", Path(__file__).with_name("training_data.db")))


def get_db():
    conn = connect(DB_PATH, check_same_thread=False)
    try:
        yield conn
    finally:
        conn.close()


def create_table():
    """Run this once on startup."""
    try:
        with connect(DB_PATH) as conn:
            # WAL is a persistent property of the database file; setting it once is enough.
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS feedback_loops (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code_hash TEXT,
                    function_name TEXT,
                    code_snippet TEXT,
                    ai_explanation TEXT,
                    upvotes INTEGER DEFAULT 0,
                    downvotes INTEGER DEFAULT 0,
                    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(code_hash, ai_explanation)
                )
            """)
        logger.info("Database initialized at %s", DB_PATH)
    except DatabaseError:
        logger.exception("Database init failed")
