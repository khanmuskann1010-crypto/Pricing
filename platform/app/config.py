"""Application configuration, read from the environment (see .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

def normalize_database_url(url: str) -> str:
    """
    Render, Heroku, and similar hosts hand out connection strings starting
    "postgres://" -- SQLAlchemy 1.4+ only recognizes "postgresql://" and
    raises NoSuchModuleError on the old scheme. Normalize rather than make
    every deploy re-discover this the hard way.
    """
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'pricing_platform.db'}")
)

# Gates /admin/*. No default -- an unset password disables admin login
# entirely rather than falling back to something guessable.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")

# Lead-notification email (Section 14). SMTP_PASSWORD has no default and
# is required to actually send anything -- without it, email sending is
# silently skipped (see email_utils.py) rather than the app crashing or
# refusing to accept leads. Defaults below assume Gmail SMTP with an App
# Password; see .env.example / README for setup.
NOTIFY_EMAIL = os.environ.get("NOTIFY_EMAIL", "khanmuskann1010@gmail.com")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USERNAME = os.environ.get("SMTP_USERNAME", NOTIFY_EMAIL)
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USERNAME)
