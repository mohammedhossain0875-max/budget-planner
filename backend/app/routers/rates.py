from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.deps import get_rate_service
from app.money import convert_minor, from_minor, to_minor
from app.rates import RateService
from app.schemas import (
    CompareRequest,
    CompareResult,
    ConversionOut,
    Currency,
    PositiveMoney,
    QuoteResult,
    RateHistory,
    RateOut,
    RatePoint,
)

router = APIRouter(prefix="/rates", tags=["rates"])


@router.get("", response_model=RateOut)
def get_rate(
    from_currency: Annotated[Currency, Query(alias="from", examples=["SAR"])],
    to_currency: Annotated[Currency, Query(alias="to", examples=["CAD"])],
    on: date | None = Query(None, description="Defaults to today"),
    rates: RateService = Depends(get_rate_service),
):
    on = min(on or rates.today(), rates.today())
    return RateOut(
        from_currency=from_currency,
        to_currency=to_currency,
        on=on,
        rate=rates.rate(from_currency, to_currency, on),
    )


@router.get("/history", response_model=RateHistory)
def get_history(
    from_currency: Annotated[Currency, Query(alias="from", examples=["SAR"])],
    to_currency: Annotated[Currency, Query(alias="to", examples=["CAD"])],
    days: Annotated[int, Query(ge=7, le=366)] = 90,
    rates: RateService = Depends(get_rate_service),
):
    end = rates.today()
    history = rates.history(from_currency, to_currency, end - timedelta(days=days), end)
    points = [RatePoint(on=day, rate=round(rate, 6)) for day, rate in history]
    return RateHistory(
        from_currency=from_currency,
        to_currency=to_currency,
        latest=points[-1],
        lowest=min(points, key=lambda p: p.rate),
        highest=max(points, key=lambda p: p.rate),
        average=round(sum((rate for _, rate in history), Decimal(0)) / len(history), 6),
        points=points,
    )


@router.get("/convert", response_model=ConversionOut)
def convert(
    amount: Annotated[PositiveMoney, Query()],
    from_currency: Annotated[Currency, Query(alias="from", examples=["SAR"])],
    to_currency: Annotated[Currency, Query(alias="to", examples=["CAD"])],
    on: date | None = Query(None, description="Defaults to today"),
    rates: RateService = Depends(get_rate_service),
):
    on = min(on or rates.today(), rates.today())
    rate = rates.rate(from_currency, to_currency, on)
    return ConversionOut(
        from_currency=from_currency,
        to_currency=to_currency,
        on=on,
        rate=rate,
        amount=from_minor(to_minor(amount)),  # always 2 decimals, e.g. 1000.00
        converted=from_minor(convert_minor(to_minor(amount), rate)),
    )


@router.post("/compare", response_model=CompareResult)
def compare(payload: CompareRequest, rates: RateService = Depends(get_rate_service)):
    """Which provider gets the most money across? You enter what each one shows you."""
    market_rate = rates.rate(payload.from_currency, payload.to_currency, rates.today())
    amount = to_minor(payload.amount)
    market = convert_minor(amount, market_rate)
    received = [(quote, convert_minor(amount - to_minor(quote.fee), quote.rate)) for quote in payload.quotes]
    received.sort(key=lambda row: row[1], reverse=True)
    best = received[0][1]
    return CompareResult(
        from_currency=payload.from_currency,
        to_currency=payload.to_currency,
        amount=from_minor(amount),
        market_rate=round(market_rate, 6),
        market_amount=from_minor(market),
        results=[
            QuoteResult(
                name=quote.name,
                fee=from_minor(to_minor(quote.fee)),
                rate=quote.rate,
                received=from_minor(arrives),
                total_cost=from_minor(market - arrives),
                total_cost_percent=round(Decimal(market - arrives) * 100 / market, 2) if market else Decimal("0.00"),
                less_than_best=from_minor(best - arrives),
            )
            for quote, arrives in received
        ],
    )
