"""App-wide settings. Override any of these with environment variables."""

import os
import secrets
import warnings
from pathlib import Path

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
_BACKEND_DIR = Path(__file__).resolve().parent.parent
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

# Where the React app will run in development.
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
