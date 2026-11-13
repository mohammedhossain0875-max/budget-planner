from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.deps import get_rate_service
from app.money import convert_minor, from_minor, to_minor
from app.rates import RateService
from app.schemas import ConversionOut, Currency, PositiveMoney, RateOut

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
