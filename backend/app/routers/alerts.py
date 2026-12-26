"""Rate alerts: "email me when 1 SAR reaches 0.39 CAD". Sent by app/check_alerts.py."""

from datetime import timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.check_alerts import target_reached
from app.database import get_db
from app.deps import get_rate_service, not_found
from app.models import RateAlert, User
from app.rates import PEGGED_TO_USD, RateService
from app.schemas import AlertCreate, AlertOut

router = APIRouter(prefix="/alerts", tags=["alerts"])

MAX_ALERTS = 20


def alert_out(alert: RateAlert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        from_currency=alert.from_currency,
        to_currency=alert.to_currency,
        direction=alert.direction,
        target_rate=Decimal(alert.target_rate),
        active=alert.active,
        # SQLite forgets the timezone. Saying it's UTC lets the browser show the user's own date.
        triggered_at=alert.triggered_at.replace(tzinfo=timezone.utc) if alert.triggered_at else None,
        triggered_rate=alert.triggered_rate,
    )


def get_owned_alert(db: Session, user: User, alert_id: int) -> RateAlert:
    alert = db.get(RateAlert, alert_id)
    if alert is None or alert.user_id != user.id:
        raise not_found("Alert")
    return alert


@router.post("", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
def create_alert(
    payload: AlertCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    fixed = PEGGED_TO_USD.keys() | {"USD"}
    if payload.from_currency in fixed and payload.to_currency in fixed:
        raise HTTPException(status_code=422, detail="This rate is fixed, so it would never reach a target")
    count = db.scalar(select(func.count()).select_from(RateAlert).where(RateAlert.user_id == user.id))
    if count >= MAX_ALERTS:
        raise HTTPException(status_code=422, detail=f"You can have up to {MAX_ALERTS} alerts. Delete one first.")

    # Whether to wait for a rise or a fall follows from where the rate is now.
    current = rates.rate(payload.from_currency, payload.to_currency, rates.today())
    if payload.target_rate == round(current, 6):
        raise HTTPException(status_code=422, detail="The rate is already at your target")
    alert = RateAlert(
        user_id=user.id,
        from_currency=payload.from_currency,
        to_currency=payload.to_currency,
        direction="above" if payload.target_rate > current else "below",
        target_rate=format(payload.target_rate.normalize(), "f"),
    )
    db.add(alert)
    db.commit()
    return alert_out(alert)


@router.get("", response_model=list[AlertOut])
def list_alerts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alerts = db.scalars(
        select(RateAlert).where(RateAlert.user_id == user.id).order_by(RateAlert.active.desc(), RateAlert.id.desc())
    )
    return [alert_out(a) for a in alerts]


@router.post("/{alert_id}/reactivate", response_model=AlertOut)
def reactivate_alert(
    alert_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rates: RateService = Depends(get_rate_service),
):
    alert = get_owned_alert(db, user, alert_id)
    if not alert.active:
        if target_reached(alert, rates.rate(alert.from_currency, alert.to_currency, rates.today())):
            # Otherwise it would just send the same email again tomorrow.
            raise HTTPException(
                status_code=409, detail="The rate is still past this target. Add an alert with a new target instead."
            )
        alert.active, alert.triggered_at, alert.triggered_rate = True, None, None
        db.commit()
    return alert_out(alert)


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(alert_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(get_owned_alert(db, user, alert_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
