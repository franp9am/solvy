"""One-off: moves a database with the single `users` table to parents and children.

Every child goes to the only parent and gets a login link, which the parent finds on their page.
"""
import sqlite3
from contextlib import closing

from app.database import DATABASE_PATH, SCHEMA
from app.secret_tokens import new_secret_token


def migrate(connection: sqlite3.Connection) -> None:
    parents = connection.execute("SELECT * FROM users WHERE role = 'parent'").fetchall()
    if len(parents) != 1:
        raise SystemExit(f"Čekal jsem právě jednoho rodiče, v databázi je jich {len(parents)}.")
    parent = parents[0]
    children = connection.execute("SELECT * FROM users WHERE role = 'child'").fetchall()

    connection.execute("ALTER TABLE topic_progress RENAME TO topic_progress_of_users")
    connection.execute("ALTER TABLE solved_exercises RENAME TO solved_exercises_of_users")
    connection.executescript(SCHEMA)

    connection.execute(
        "INSERT INTO parents (id, login, password_hash) VALUES (?, ?, ?)",
        (parent["id"], parent["name"], parent["password_hash"]),
    )
    for child in children:
        connection.execute(
            "INSERT INTO children (id, parent_id, name, login_link_token, points) VALUES (?, ?, ?, ?, ?)",
            (child["id"], parent["id"], child["name"], new_secret_token(), child["points"]),
        )
    connection.execute(
        """
        INSERT INTO topic_progress (child_id, topic_id, correct_count, wrong_count)
        SELECT user_id, topic_id, correct_count, wrong_count FROM topic_progress_of_users
        """
    )
    connection.execute(
        """
        INSERT INTO solved_exercises (child_id, topic_id, exercise_id)
        SELECT user_id, topic_id, exercise_id FROM solved_exercises_of_users
        """
    )
    connection.execute("DROP TABLE topic_progress_of_users")
    connection.execute("DROP TABLE solved_exercises_of_users")
    connection.execute("DROP TABLE users")
    connection.commit()
    print(f"Převedeno: rodič {parent['name']}, dětí {len(children)}.")


def main() -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.row_factory = sqlite3.Row
        migrate(connection)


if __name__ == "__main__":
    main()
