import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response

from app.accounts import Child, Parent, child_from_row, parent_from_row
from app.secret_tokens import new_secret_token, secret_token_hash

LOGIN_SESSION_COOKIE = "login_session"
LOGIN_SESSION_DAYS = 90


def earliest_valid_creation_time() -> str:
    earliest = datetime.now(timezone.utc) - timedelta(days=LOGIN_SESSION_DAYS)
    return earliest.isoformat(timespec="seconds")


def store_login_session(connection: sqlite3.Connection, parent_id: int | None, child_id: int | None) -> str:
    session_token = new_secret_token()
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection.execute("DELETE FROM sessions WHERE created_at < ?", (earliest_valid_creation_time(),))
    connection.execute(
        "INSERT INTO sessions (token_hash, parent_id, child_id, created_at) VALUES (?, ?, ?, ?)",
        (secret_token_hash(session_token), parent_id, child_id, created_at),
    )
    connection.commit()
    return session_token


def start_login_session_of_parent(connection: sqlite3.Connection, parent_id: int) -> str:
    """Returns the token for the browser's cookie."""
    return store_login_session(connection, parent_id=parent_id, child_id=None)


def start_login_session_of_child(connection: sqlite3.Connection, child_id: int) -> str:
    """Returns the token for the browser's cookie."""
    return store_login_session(connection, parent_id=None, child_id=child_id)


def set_login_session_cookie(response: Response, request: Request, session_token: str) -> None:
    response.set_cookie(
        key=LOGIN_SESSION_COOKIE,
        value=session_token,
        max_age=LOGIN_SESSION_DAYS * 24 * 3600,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
    )


def end_login_session(connection: sqlite3.Connection, request: Request, response: Response) -> None:
    session_token = request.cookies.get(LOGIN_SESSION_COOKIE)
    if session_token:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (secret_token_hash(session_token),))
        connection.commit()
    response.delete_cookie(LOGIN_SESSION_COOKIE)


def parent_of_login_session(connection: sqlite3.Connection, request: Request) -> Parent | None:
    session_token = request.cookies.get(LOGIN_SESSION_COOKIE)
    if not session_token:
        return None
    row = connection.execute(
        """
        SELECT parents.* FROM sessions JOIN parents ON parents.id = sessions.parent_id
        WHERE sessions.token_hash = ? AND sessions.created_at >= ?
        """,
        (secret_token_hash(session_token), earliest_valid_creation_time()),
    ).fetchone()
    return parent_from_row(row) if row else None


def child_of_login_session(connection: sqlite3.Connection, request: Request) -> Child | None:
    session_token = request.cookies.get(LOGIN_SESSION_COOKIE)
    if not session_token:
        return None
    row = connection.execute(
        """
        SELECT children.* FROM sessions JOIN children ON children.id = sessions.child_id
        WHERE sessions.token_hash = ? AND sessions.created_at >= ?
        """,
        (secret_token_hash(session_token), earliest_valid_creation_time()),
    ).fetchone()
    return child_from_row(row) if row else None
