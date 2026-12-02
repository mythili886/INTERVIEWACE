import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from backend import database

PBKDF2_ITERATIONS = 200_000
SESSION_TTL_DAYS = 7
RESET_TOKEN_TTL_MINUTES = 30

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")

SECURITY_QUESTIONS = [
    "What was the name of your first school?",
    "What is your favorite programming language?",
    "What city were you born in?",
    "What was the name of your first pet?",
]


def hash_secret(secret_text: str) -> str:
    """Hash a password or security answer with PBKDF2-HMAC-SHA256 and a random salt."""
    if not secret_text:
        raise ValueError("Secret value cannot be empty.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        secret_text.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_secret(secret_text: str, stored_hash: str) -> bool:
    """Verify a plaintext password or security answer against its PBKDF2 hash."""
    if not secret_text or not stored_hash:
        return False
    try:
        algorithm, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        computed = hashlib.pbkdf2_hmac(
            "sha256",
            secret_text.encode("utf-8"),
            salt,
            iterations,
        ).hex()
        return hmac.compare_digest(computed, expected_hex)
    except Exception:
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _sanitize_user(user: dict | None) -> dict | None:
    if not user:
        return None
    sanitized = dict(user)
    sanitized.pop("password_hash", None)
    sanitized.pop("security_answer_hash", None)
    return sanitized


def validate_registration_inputs(username: str, email: str, password: str, full_name: str = "") -> None:
    if not username or not USERNAME_REGEX.match(username.strip()):
        raise ValueError(
            "Username must be 3-30 characters and use only letters, numbers, '.', '-', or '_'."
        )
    if not email or not EMAIL_REGEX.match(email.strip()):
        raise ValueError("Please enter a valid email address.")
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    if full_name and len(full_name.strip()) > 100:
        raise ValueError("Full name must be 100 characters or fewer.")


def register_user(
    username: str,
    email: str,
    password: str,
    full_name: str = "",
    target_role: str = "Python Developer",
    experience_level: str = "Beginner",
    security_question: str = "",
    security_answer: str = "",
) -> dict:
    """Register a new user with hashed credentials and return the sanitized user dict."""
    database.initialize_database()
    validate_registration_inputs(username, email, password, full_name)

    if database.get_user_by_username(username):
        raise ValueError("That username is already taken.")
    if database.get_user_by_email(email):
        raise ValueError("An account with this email already exists.")

    sec_q = security_question.strip() if security_question else ""
    sec_a_norm = security_answer.strip().lower() if security_answer else ""
    sec_a_hash = hash_secret(sec_a_norm) if sec_a_norm else ""

    user_id = database.create_user(
        username=username,
        email=email,
        password_hash=hash_secret(password),
        full_name=full_name or username,
        target_role=target_role,
        experience_level=experience_level,
        security_question=sec_q,
        security_answer_hash=sec_a_hash,
    )
    return _sanitize_user(database.get_user_by_id(user_id))


def login_user(identifier: str, password: str) -> tuple[dict, str]:
    """Authenticate a user by email or username and return (user, session_token)."""
    database.initialize_database()
    if not identifier or not identifier.strip() or not password:
        raise ValueError("Please enter both your email/username and password.")

    ident = identifier.strip().lower()
    user = database.get_user_by_email(ident) or database.get_user_by_username(ident)
    if not user or not verify_secret(password, user["password_hash"]):
        raise ValueError("Invalid email/username or password.")

    raw_token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)).isoformat()
    database.save_auth_session(_hash_token(raw_token), user["id"], expires_at)

    return _sanitize_user(user), raw_token


def verify_session(token: str) -> dict | None:
    """Validate a session token and return the sanitized user if active."""
    if not token:
        return None
    database.initialize_database()
    session_row = database.get_auth_session(_hash_token(token))
    if not session_row:
        return None

    try:
        expires_at = datetime.fromisoformat(session_row["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            database.delete_auth_session(_hash_token(token))
            return None
    except Exception:
        return None

    return _sanitize_user(database.get_user_by_id(session_row["user_id"]))


def logout_user(token: str) -> None:
    """Invalidate an existing session token."""
    if token:
        database.delete_auth_session(_hash_token(token))


def get_recovery_question(email: str) -> str:
    """Return the configured security question for a registered email."""
    if not email or not email.strip():
        raise ValueError("Please enter your registered email address.")
    user = database.get_user_by_email(email)
    if not user:
        raise ValueError("No account found with that email address.")
    if not user.get("security_question") or not user.get("security_answer_hash"):
        raise ValueError(
            "This account does not have a security question configured. "
            "You can still request a local reset code."
        )
    return user["security_question"]


def issue_password_reset_code(email: str) -> str:
    """Create a short-lived local password reset code for the account."""
    if not email or not email.strip():
        raise ValueError("Please enter your email address.")
    user = database.get_user_by_email(email)
    if not user:
        raise ValueError("No account found with that email address.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = (
        datetime.now(timezone.utc) + timedelta(minutes=RESET_TOKEN_TTL_MINUTES)
    ).isoformat()
    database.save_password_reset_token(user["id"], _hash_token(code), expires_at)
    return code


def reset_password_with_code(email: str, code: str, new_password: str) -> None:
    """Verify a local reset code and update the user's password."""
    if not new_password or len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters long.")
    user = database.get_user_by_email(email)
    if not user:
        raise ValueError("No account found with that email address.")

    token_row = database.get_valid_password_reset_token(
        user["id"], _hash_token((code or "").strip())
    )
    if not token_row:
        raise ValueError("Invalid or expired reset code.")

    expires_at = datetime.fromisoformat(token_row["expires_at"])
    if datetime.now(timezone.utc) > expires_at:
        raise ValueError("This reset code has expired. Please request a new one.")

    database.update_user_password(user["id"], hash_secret(new_password))
    database.mark_password_reset_token_used(token_row["id"])


def reset_password_with_security_answer(email: str, security_answer: str, new_password: str) -> None:
    """Verify the security question answer and update the user's password."""
    if not new_password or len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters long.")
    user = database.get_user_by_email(email)
    if not user:
        raise ValueError("No account found with that email address.")
    if not user.get("security_answer_hash"):
        raise ValueError("No security question is configured for this account.")
    if not verify_secret((security_answer or "").strip().lower(), user["security_answer_hash"]):
        raise ValueError("Incorrect security answer.")

    database.update_user_password(user["id"], hash_secret(new_password))


def change_password(user_id: int, current_password: str, new_password: str) -> None:
    """Change password for an authenticated user after verifying current password."""
    if not new_password or len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters long.")
    user = database.get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found.")
    if not verify_secret(current_password, user["password_hash"]):
        raise ValueError("Current password is incorrect.")
    database.update_user_password(user_id, hash_secret(new_password))
