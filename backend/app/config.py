"""App-wide settings. Override any of these with environment variables."""

import os
import secrets
import warnings
from pathlib import Path

from dotenv import load_dotenv

_BACKEND_DIR = Path(__file__).resolve().parent.parent
# Private settings (see .env.example). Real environment variables win over the file.
load_dotenv(_BACKEND_DIR / ".env")

# Defaults offered at sign-up (each user picks their own).
DEFAULT_HOME_CURRENCY = "SAR"
DEFAULT_LOCAL_CURRENCY = "CAD"

# Only currencies with 2 decimal places (100 sub-units), because money.py assumes that.
# All of these come from the Frankfurter API, except the ones pegged to the USD (see rates.py).
# Left out for now: JPY, KRW, ISK (0 decimals) and BHD, OMR, JOD, KWD (3 decimals).
SUPPORTED_CURRENCIES = {
    # pegged to USD
    "SAR", "AED", "QAR",
    # from Frankfurter
    "USD", "CAD", "EUR", "GBP", "AUD", "NZD", "CHF", "CNY", "HKD", "SGD", "INR",
    "IDR", "MYR", "PHP", "THB", "TRY", "ZAR", "BRL", "MXN", "ILS",
    "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN",
}

# Expense/income categories (fixed list for now; custom categories later).
# Moving money between your own accounts is NOT a category: it's a transfer (see routers/transfers.py).
CATEGORIES = [
    "rent", "utilities", "groceries", "dining", "transit", "phone",
    "tuition", "books", "health", "clothing", "entertainment", "fees",
    "family support", "salary", "other",
]

MONTH_PATTERN = r"^20\d{2}-(0[1-9]|1[0-2])$"  # e.g. 2026-11

# A budget is flagged as "near" its limit from this percentage on.
BUDGET_WARNING_PERCENT = 80

# Default: backend/budget.db, no matter which folder the server is started from.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(_BACKEND_DIR / 'budget.db').as_posix()}")

# Secret used to sign login tokens. MUST be set in production.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(32)
    warnings.warn(
        "SECRET_KEY is not set: using a random one, so logins reset when the server restarts.",
        stacklevel=1,
    )
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))

# How long a "Forgot password?" link works, and how soon another can be requested.
RESET_EXPIRE_MINUTES = 30
RESET_COOLDOWN_MINUTES = 2

# Email (see mail.py). Without SMTP_HOST, emails are saved in OUTBOX_DIR instead of being sent.
APP_URL = os.getenv("APP_URL", "http://localhost:5173").rstrip("/")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
MAIL_FROM = os.getenv("MAIL_FROM") or "Budget Planner <no-reply@example.com>"
OUTBOX_DIR = _BACKEND_DIR / "outbox"

# Where the React app will run in development.
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
