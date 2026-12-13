import hashlib
import secrets


def new_secret_token() -> str:
    return secrets.token_urlsafe(32)


def secret_token_hash(token: str) -> str:
    """A token is 256 random bits, so a plain fast hash is enough to keep a session unreadable in the database."""
    return hashlib.sha256(token.encode()).hexdigest()
