"""
config.py

Central configuration module for the AI Interview Assistant.

Loads environment variables and defines constants used across the
application (roles, difficulty levels, interview types, etc.).

NOTE: This project uses Google's Gemini API (via the `google-genai` SDK),
not OpenAI. The relevant environment variable is GEMINI_API_KEY.
"""

import os
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load environment variables from .env
#
# IMPORTANT: load_dotenv() with no arguments only searches the *current
# working directory*. If Streamlit is launched from a different folder
# (e.g. `streamlit run app.py` from a parent directory, or via an IDE
# "Run" button with a different cwd), the .env file is silently never
# found and every value below falls back to "". We fix this by resolving
# the .env path explicitly, relative to this file's location.
# ---------------------------------------------------------------------------
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
_ENV_PATH = os.path.join(_PROJECT_ROOT, ".env")
load_dotenv(dotenv_path=_ENV_PATH)


def _clean_env(value: str) -> str:
    """
    Strip whitespace and accidental surrounding quotes from an env value.

    Common source of authentication errors: a key copy-pasted as
    GEMINI_API_KEY="AIzaSyXXXX" (quotes kept) or with a trailing
    space/newline.
    """
    return value.strip().strip('"').strip("'").strip()


# ---------------------------------------------------------------------------
# LLM / API configuration (Google Gemini)
# ---------------------------------------------------------------------------
GEMINI_API_KEY: str = _clean_env(os.getenv("GEMINI_API_KEY", ""))

# Gemini 2.5 Flash: latest stable, fast Gemini model suitable for this app.
# Override via .env if you want to point at a different Gemini model.
GEMINI_MODEL: str = _clean_env(os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

REQUEST_TIMEOUT_SECONDS: int = int(_clean_env(os.getenv("REQUEST_TIMEOUT_SECONDS", "60")))


def debug_api_key_status() -> str:
    """
    Return a SAFE, human-readable status string about the loaded API key.

    Never exposes the full key. Only shows: whether it's set, its length,
    and a masked prefix/suffix (e.g. "AIzaS...ab12") so a person can sanity
    check they copied the right key without leaking it in logs/screenshots.
    """
    if not GEMINI_API_KEY:
        return (
            f"GEMINI_API_KEY: NOT SET (looked for .env at {_ENV_PATH}). "
            "Check that a .env file exists there with GEMINI_API_KEY=..."
        )

    key = GEMINI_API_KEY
    if len(key) <= 10:
        masked = "*" * len(key)
    else:
        masked = f"{key[:5]}...{key[-4:]}"

    return (
        f"GEMINI_API_KEY: loaded ({len(key)} chars), masked: {masked}, "
        f"from: {_ENV_PATH}"
    )


# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
DB_DIR: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH: str = os.path.join(DB_DIR, "interview_assistant.db")

# ---------------------------------------------------------------------------
# Application constants
# ---------------------------------------------------------------------------
APP_TITLE: str = "AI Interview Assistant"
APP_DESCRIPTION: str = (
    "Practice technical and behavioral interviews with an AI interviewer. "
    "Pick a role, choose a difficulty, answer questions, and get instant "
    "AI-generated feedback, scores, and an improvement plan."
)

JOB_ROLES: list[str] = [
    "AI Developer",
    "Python Developer",
    "Data Analyst",
    "Machine Learning Engineer",
    "Generative AI Engineer",
    "Backend Python Developer",
]

DIFFICULTY_LEVELS: list[str] = ["Easy", "Medium", "Hard"]

QUESTION_COUNT_OPTIONS: list[int] = [5, 10, 15]

INTERVIEW_TYPES: list[str] = ["Technical", "Behavioral", "Mixed"]

# Score categories used throughout evaluation and reporting.
SCORE_CATEGORIES: list[str] = [
    "technical_knowledge",
    "problem_solving",
    "communication",
    "confidence",
]

# Human-readable labels for score categories (used in the UI).
SCORE_CATEGORY_LABELS: dict[str, str] = {
    "technical_knowledge": "Technical Knowledge",
    "problem_solving": "Problem Solving",
    "communication": "Communication",
    "confidence": "Confidence",
}
