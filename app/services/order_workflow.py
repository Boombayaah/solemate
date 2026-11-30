from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.order import Order

STATUS_INTERVAL = timedelta(seconds=15)
AUTOMATIC_ORDER_STATUSES = {
    "paid": "processing",
    "processing": "shipped",
    "shipped": "completed",
}


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def advance_due_order_statuses(
    db: Session, now: datetime | None = None
) -> int:
    current_time = _as_utc(now or datetime.now(timezone.utc))
    orders = (
        db.query(Order)
        .filter(Order.status.in_(AUTOMATIC_ORDER_STATUSES))
        .all()
    )
    advanced = 0

    for order in orders:
        expected_status = order.status
        expected_timestamp = order.status_updated_at
        if expected_timestamp is None:
            raise ValueError(f"Pesanan {order.id} tidak memiliki waktu pembaruan status")
        transition_time = _as_utc(expected_timestamp)

        while (
            expected_status in AUTOMATIC_ORDER_STATUSES
            and current_time - transition_time >= STATUS_INTERVAL
        ):
            next_status = AUTOMATIC_ORDER_STATUSES[expected_status]
            next_timestamp = transition_time + STATUS_INTERVAL
            conditions = [
                Order.id == order.id,
                Order.status == expected_status,
                Order.status_updated_at == expected_timestamp,
            ]
            result = db.execute(
                update(Order)
                .where(*conditions)
                .values(status=next_status, status_updated_at=next_timestamp)
            )
            if result.rowcount != 1:
                db.expire(order)
                break

            order.status = next_status
            order.status_updated_at = next_timestamp
            expected_status = next_status
            expected_timestamp = next_timestamp
            transition_time = next_timestamp
            advanced += 1

    if advanced:
        db.commit()
    return advanced
