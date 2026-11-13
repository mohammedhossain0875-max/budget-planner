"""Shared FastAPI dependencies and small helpers."""

from datetime import date

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.rates import RateService

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"  # e.g. 2026-11


def get_rate_service(db: Session = Depends(get_db)) -> RateService:
    """Tests replace this with a RateService that uses fake rates."""
    return RateService(db)


def month_range(month: str) -> tuple[date, date]:
    """'2026-11' -> (2026-11-01, 2026-12-01). The end date is exclusive."""
    year, mon = (int(part) for part in month.split("-"))
    start = date(year, mon, 1)
    end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
    return start, end


def not_found(what: str) -> HTTPException:
    # 404 (not 403) for other users' data too, so nobody can probe which IDs exist.
    return HTTPException(status_code=404, detail=f"{what} not found")
