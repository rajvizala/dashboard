"""Database connection utility.

Provides a centralized interface for obtaining SQLite database connections
with consistent configuration across the application.
"""

import os
import sqlite3

DEFAULT_DB_NAME = "teiko.db"


def get_db_path():
    """Return the absolute path to the SQLite database file.

    The database is stored in the project root directory, determined
    relative to this utility module's location.
    """
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    return os.path.join(project_root, DEFAULT_DB_NAME)


def get_connection(db_path=None):
    """Create and return a new SQLite database connection.

    Args:
        db_path: Optional explicit path to the database file.
            Defaults to the standard project-root location.

    Returns:
        sqlite3.Connection configured with foreign key enforcement
        and row factory for dict-style access.
    """
    if db_path is None:
        db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn
