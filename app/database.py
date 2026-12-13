import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing

DATABASE_PATH = os.environ.get("SOLVY_DATABASE_PATH", "solvy.sqlite3")

SCHEMA = """
CREATE TABLE IF NOT EXISTS parents (
    id INTEGER PRIMARY KEY,
    login TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS children (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL REFERENCES parents (id),
    name TEXT NOT NULL,
    login_link_token TEXT NOT NULL UNIQUE,
    points INTEGER NOT NULL DEFAULT 0,
    UNIQUE (parent_id, name)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    parent_id INTEGER REFERENCES parents (id),
    child_id INTEGER REFERENCES children (id),
    created_at TEXT NOT NULL,
    CHECK ((parent_id IS NULL) != (child_id IS NULL))
);

CREATE TABLE IF NOT EXISTS topic_progress (
    child_id INTEGER NOT NULL REFERENCES children (id),
    topic_id TEXT NOT NULL,
    correct_count INTEGER NOT NULL DEFAULT 0,
    wrong_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (child_id, topic_id)
);

CREATE TABLE IF NOT EXISTS solved_exercises (
    child_id INTEGER NOT NULL REFERENCES children (id),
    topic_id TEXT NOT NULL,
    exercise_id TEXT NOT NULL,
    PRIMARY KEY (child_id, topic_id, exercise_id)
);
"""


def open_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_tables() -> None:
    with closing(open_connection()) as connection:
        connection.executescript(SCHEMA)


def database_connection() -> Iterator[sqlite3.Connection]:
    connection = open_connection()
    try:
        yield connection
    finally:
        connection.close()
