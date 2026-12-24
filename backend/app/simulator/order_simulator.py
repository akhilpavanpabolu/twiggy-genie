"""Background order lifecycle simulator."""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.config import get_settings
from app.database.session import SessionLocal
from app.models.commerce import Order

logger = logging.getLogger("order_simulator")

STATUS_TRANSITIONS = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}


def advance_orders_once() -> int:
    """Advance active orders by one lifecycle step. Returns number of updated orders."""
    updated = 0
    with SessionLocal() as db:
        active_orders = db.scalars(
            select(Order).where(Order.status.in_(list(STATUS_TRANSITIONS.keys())))
        ).all()
        now = datetime.now(timezone.utc)
        for order in active_orders:
            next_status = STATUS_TRANSITIONS.get(order.status)
            if next_status:
                order.status = next_status
                order.updated_at = now
                updated += 1
        if updated:
            db.commit()
    return updated


async def run_order_simulator_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    interval = settings.ORDER_SIMULATOR_INTERVAL_SECONDS
    logger.info("Order simulator started (interval=%.1fs)", interval)
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            try:
                advance_orders_once()
            except Exception as exc:
                logger.warning("Order simulator tick error: %s", exc)
