import hashlib
import hmac
import secrets
import sqlite3
from dataclasses import dataclass

from app.password_rules import password_fault

MAX_LOGIN_CHARS = 64
MAX_CHILD_NAME_CHARS = 64


@dataclass(frozen=True)
class Parent:
    id: int
    login: str


@dataclass(frozen=True)
class Child:
    id: int
    parent_id: int
    name: str
    login_link_token: str
    points: int


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def encode_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hash_password(password, salt).hex()}"


def password_matches(password: str, encoded_password: str) -> bool:
    salt_hex, expected_hash_hex = encoded_password.split("$")
    actual_hash = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(actual_hash, bytes.fromhex(expected_hash_hex))


def parent_from_row(row: sqlite3.Row) -> Parent:
    return Parent(id=row["id"], login=row["login"])


def child_from_row(row: sqlite3.Row) -> Child:
    return Child(
        id=row["id"],
        parent_id=row["parent_id"],
        name=row["name"],
        login_link_token=row["login_link_token"],
        points=row["points"],
    )


def login_is_taken(connection: sqlite3.Connection, login: str) -> bool:
    return connection.execute("SELECT 1 FROM parents WHERE login = ?", (login,)).fetchone() is not None


def registration_faults(
    connection: sqlite3.Connection, login: str, password: str, password_again: str
) -> list[str]:
    """Everything wrong with the registration form at once, as Czech sentences, the login first."""
    faults = []
    if not login:
        faults.append("Vyplňte přihlašovací jméno.")
    elif len(login) > MAX_LOGIN_CHARS:
        faults.append(f"Přihlašovací jméno je moc dlouhé, nejvýš {MAX_LOGIN_CHARS} znaků.")
    elif login_is_taken(connection, login):
        faults.append(f"Jméno {login} už někdo používá.")
    if password != password_again:
        faults.append("Hesla se liší.")
    fault_of_password = password_fault(password, login)
    if fault_of_password:
        faults.append(fault_of_password)
    return faults


def create_parent(connection: sqlite3.Connection, login: str, password: str) -> int:
    """Returns the new parent's id; sqlite3.IntegrityError when the login is taken."""
    cursor = connection.execute(
        "INSERT INTO parents (login, password_hash) VALUES (?, ?)", (login, encode_password(password))
    )
    connection.commit()
    return cursor.lastrowid


def find_parent_by_credentials(connection: sqlite3.Connection, login: str, password: str) -> Parent | None:
    row = connection.execute("SELECT * FROM parents WHERE login = ?", (login,)).fetchone()
    if row is None or not password_matches(password, row["password_hash"]):
        return None
    return parent_from_row(row)


def child_name_fault(connection: sqlite3.Connection, parent_id: int, name: str) -> str | None:
    """Why the parent cannot add a child of this name, as a Czech sentence, or None when they can."""
    if not name:
        return "Vyplňte jméno dítěte."
    if len(name) > MAX_CHILD_NAME_CHARS:
        return f"Jméno je moc dlouhé, nejvýš {MAX_CHILD_NAME_CHARS} znaků."
    same_name = connection.execute(
        "SELECT 1 FROM children WHERE parent_id = ? AND name = ?", (parent_id, name)
    ).fetchone()
    if same_name:
        return f"Dítě se jménem {name} už máte."
    return None


def add_child(connection: sqlite3.Connection, parent_id: int, name: str, login_link_token: str) -> None:
    connection.execute(
        "INSERT INTO children (parent_id, name, login_link_token) VALUES (?, ?, ?)",
        (parent_id, name, login_link_token),
    )
    connection.commit()


def replace_login_link_token(connection: sqlite3.Connection, child_id: int, login_link_token: str) -> None:
    """The child's previous login link stops working; browsers already logged in stay logged in."""
    connection.execute(
        "UPDATE children SET login_link_token = ? WHERE id = ?",
        (login_link_token, child_id),
    )
    connection.commit()


def find_child_by_login_link_token(connection: sqlite3.Connection, login_link_token: str) -> Child | None:
    row = connection.execute(
        "SELECT * FROM children WHERE login_link_token = ?", (login_link_token,)
    ).fetchone()
    return child_from_row(row) if row else None


def find_child_of_parent(connection: sqlite3.Connection, child_id: int, parent_id: int) -> Child | None:
    row = connection.execute(
        "SELECT * FROM children WHERE id = ? AND parent_id = ?", (child_id, parent_id)
    ).fetchone()
    return child_from_row(row) if row else None


def find_child_by_id(connection: sqlite3.Connection, child_id: int) -> Child | None:
    row = connection.execute("SELECT * FROM children WHERE id = ?", (child_id,)).fetchone()
    return child_from_row(row) if row else None


def children_of_parent(connection: sqlite3.Connection, parent_id: int) -> list[Child]:
    rows = connection.execute(
        "SELECT * FROM children WHERE parent_id = ? ORDER BY name", (parent_id,)
    ).fetchall()
    return [child_from_row(row) for row in rows]


def reset_points(connection: sqlite3.Connection, child_id: int) -> None:
    """Solved exercises stay solved, so the child earns new points only for new exercises."""
    connection.execute("UPDATE children SET points = 0 WHERE id = ?", (child_id,))
    connection.commit()
