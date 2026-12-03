import base64
import binascii
import hashlib
import hmac
import secrets
import sqlite3

from backend import database


PBKDF2_ALGORITHM = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 600_000
PBKDF2_MIN_ITERATIONS = 600_000
PBKDF2_MAX_ITERATIONS = 2_000_000
SALT_BYTES = 16
DIGEST_BYTES = 32
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 32
MAX_STORED_HASH_LENGTH = 256

_USERNAME_ALLOWED = frozenset(
    "abcdefghijklmnopqrstuvwxyz0123456789_.-"
)
_DUMMY_SALT = b"\x00" * SALT_BYTES


class AuthError(Exception):
    """Base class for authentication errors."""


class DuplicateUserError(AuthError):
    """Raised when a username is already registered."""


class AuthStorageError(AuthError):
    """Raised when user storage fails."""


def _validate_password(password):
    """Validate a password without modifying it."""
    if not isinstance(password, str):
        raise ValueError("Password must be a string.")

    if not password.strip():
        raise ValueError("Password cannot be empty.")

    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
        )

    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(
            f"Password must be at most {PASSWORD_MAX_LENGTH} characters."
        )


def _is_valid_password(password):
    """Return whether a password can be used for verification."""
    return (
        isinstance(password, str)
        and bool(password.strip())
        and PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
    )


def _normalize_username(username):
    """Trim, lowercase, and validate a username."""
    if not isinstance(username, str):
        raise ValueError("Username must be a string.")

    normalized = username.strip().lower()

    if not USERNAME_MIN_LENGTH <= len(normalized) <= USERNAME_MAX_LENGTH:
        raise ValueError(
            "Username must be between "
            f"{USERNAME_MIN_LENGTH} and {USERNAME_MAX_LENGTH} characters."
        )

    if any(character not in _USERNAME_ALLOWED for character in normalized):
        raise ValueError(
            "Username may only contain letters, numbers, underscores, "
            "hyphens, and periods."
        )

    return normalized


def _derive_key(password, salt, iterations):
    """Derive a PBKDF2-HMAC-SHA256 key from a password and salt."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=DIGEST_BYTES,
    )


def _encode(value):
    return base64.b64encode(value).decode("ascii")


def _decode(value):
    return base64.b64decode(value, validate=True)


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256."""
    _validate_password(password)

    salt = secrets.token_bytes(SALT_BYTES)
    digest = _derive_key(password, salt, PBKDF2_ITERATIONS)

    return (
        f"{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}$"
        f"{_encode(salt)}${_encode(digest)}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored versioned hash."""
    if not _is_valid_password(password) or not isinstance(stored_hash, str):
        return False

    if len(stored_hash) > MAX_STORED_HASH_LENGTH:
        return False

    parts = stored_hash.split("$")

    if len(parts) != 4:
        return False

    algorithm, iterations_text, salt_text, digest_text = parts

    if algorithm != PBKDF2_ALGORITHM:
        return False

    if (
        not iterations_text
        or not iterations_text.isascii()
        or not iterations_text.isdigit()
    ):
        return False

    iterations = int(iterations_text)

    if not PBKDF2_MIN_ITERATIONS <= iterations <= PBKDF2_MAX_ITERATIONS:
        return False

    try:
        salt = _decode(salt_text)
        expected_digest = _decode(digest_text)
    except (binascii.Error, ValueError, TypeError):
        return False

    if len(salt) != SALT_BYTES or len(expected_digest) != DIGEST_BYTES:
        return False

    try:
        actual_digest = _derive_key(password, salt, iterations)
    except (UnicodeError, ValueError, OverflowError):
        return False

    return hmac.compare_digest(actual_digest, expected_digest)


def _public_user(record):
    """Return the public fields of a user record."""
    return {
        "id": record["id"],
        "username": record["username"],
        "created_at": record["created_at"],
    }


def _is_duplicate_username_error(error):
    """Return whether an integrity error is the users.username conflict."""
    message = str(error).lower()
    return (
        "unique constraint failed" in message
        and "users.username" in message
    )


def _perform_dummy_verification(password):
    """Perform comparable work for unknown users to reduce timing leaks."""
    try:
        _derive_key(password, _DUMMY_SALT, PBKDF2_ITERATIONS)
    except (UnicodeError, ValueError, OverflowError):
        pass


def register_user(username: str, password: str) -> dict:
    """Register a user and return its public record."""
    normalized_username = _normalize_username(username)
    _validate_password(password)
    password_hash = hash_password(password)

    try:
        database.create_user(normalized_username, password_hash)
    except sqlite3.IntegrityError as error:
        if _is_duplicate_username_error(error):
            raise DuplicateUserError(
                "Username is already registered."
            ) from error
        raise AuthStorageError("Could not create user.") from error
    except (sqlite3.Error, OSError) as error:
        raise AuthStorageError("Could not create user.") from error

    try:
        user = database.get_user_by_username(normalized_username)
    except (sqlite3.Error, OSError) as error:
        raise AuthStorageError("Could not load created user.") from error

    if user is None:
        raise AuthStorageError("Could not load created user.")

    return _public_user(user)


def authenticate_user(username: str, password: str) -> dict | None:
    """Authenticate a user by normalized username and password."""
    try:
        normalized_username = _normalize_username(username)
    except ValueError:
        return None

    if not _is_valid_password(password):
        return None

    try:
        user = database.get_user_by_username(normalized_username)
    except (sqlite3.Error, OSError) as error:
        raise AuthStorageError("Could not authenticate user.") from error

    if user is None:
        _perform_dummy_verification(password)
        return None

    if not verify_password(password, user["password_hash"]):
        return None

    return _public_user(user)


def get_user_by_id(user_id: int) -> dict | None:
    """Return a public user record by ID, or None when it does not exist."""
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        return None

    if user_id <= 0:
        return None

    try:
        with database.get_connection() as connection:
            row = connection.execute(
                """
                SELECT id, username, created_at
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
    except (sqlite3.Error, OSError) as error:
        raise AuthStorageError("Could not load user.") from error

    if row is None:
        return None

    return _public_user(row)
