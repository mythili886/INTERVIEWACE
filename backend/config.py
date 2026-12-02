
import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
).strip() or "gemini-3.5-flash-lite"


def is_gemini_configured() -> bool:
    """Return True when a Gemini API key is configured."""
    return bool(GEMINI_API_KEY)


def validate_gemini_config() -> None:
    """Raise an error when the Gemini API key is missing."""
    if not GEMINI_API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is missing. Please add it to your .env file."
        )
