import unicodedata
from pathlib import Path

from zxcvbn import zxcvbn

MIN_PASSWORD_CHARS = 8
MAX_PASSWORD_CHARS = 64
MIN_PASSWORD_GUESSES = 10**7
APP_NAME = "solvy"


def without_diacritics(word: str) -> str:
    return unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()


def load_czech_words() -> list[str]:
    """zxcvbn knows English words only; these are the Czech ones, each also without diacritics."""
    lines = Path(__file__).with_name("czech_words.txt").read_text(encoding="utf-8").splitlines()
    words = [word for line in lines if not line.startswith("#") for word in line.split()]
    words_with_plain_forms = []
    for word in words:
        words_with_plain_forms.append(word)
        words_with_plain_forms.append(without_diacritics(word))
    return list(dict.fromkeys(words_with_plain_forms))


CZECH_WORDS = load_czech_words()


def password_fault(password: str, login: str) -> str | None:
    """Why this password will not do for this parent, as a Czech sentence, or None when it will."""
    if len(password) < MIN_PASSWORD_CHARS:
        return f"Heslo musí mít aspoň {MIN_PASSWORD_CHARS} znaků."
    if len(password) > MAX_PASSWORD_CHARS:
        return f"Heslo je moc dlouhé, nejvýš {MAX_PASSWORD_CHARS} znaků."
    guesses_needed = zxcvbn(password, user_inputs=[login, APP_NAME] + CZECH_WORDS)["guesses"]
    if guesses_needed < MIN_PASSWORD_GUESSES:
        return "Heslo je moc jednoduché, robot by ho uhodl. Zkuste tři nesouvisející slova nebo krátkou větu."
    return None
