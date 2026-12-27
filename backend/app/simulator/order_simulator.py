"""
Order lifecycle simulator.
Advances PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
at configurable intervals using APScheduler.
Cancelled orders are skipped. Every transition is persisted.
"""
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.database.base import SessionLocal
from app.models.order import Order, OrderStatusHistory
from app.core.config import settings

logger = logging.getLogger("simulator")

TRANSITION_MAP = {
    "PLACED":           ("ACCEPTED",          settings.SIM_ACCEPTED_AFTER),
    "ACCEPTED":         ("PREPARING",         settings.SIM_PREPARING_AFTER),
    "PREPARING":        ("OUT_FOR_DELIVERY",   settings.SIM_OUT_FOR_DELIVERY_AFTER),
    "OUT_FOR_DELIVERY": ("DELIVERED",          settings.SIM_DELIVERED_AFTER),
}


def _advance_orders():
    """Called by the scheduler — advances all eligible orders one step."""
    db: Session = SessionLocal()
    try:
        active = db.query(Order).filter(
            Order.status.in_(list(TRANSITION_MAP.keys()))
        ).all()

        now = datetime.now(timezone.utc)
        for order in active:
            next_status, delay_seconds = TRANSITION_MAP[order.status]

            # Find when the current status was set
            last_history = (
                db.query(OrderStatusHistory)
                .filter(
                    OrderStatusHistory.order_id == order.id,
                    OrderStatusHistory.status == order.status,
                )
                .order_by(OrderStatusHistory.changed_at.desc())
                .first()
            )
            if not last_history:
                continue

            elapsed = (now - last_history.changed_at.replace(tzinfo=timezone.utc)).total_seconds()
            if elapsed >= delay_seconds:
                order.status = next_status
                h = OrderStatusHistory(
                    order_id=order.id,
                    status=next_status,
                    note=f"Simulator: auto-advanced after {int(elapsed)}s",
                )
                db.add(h)
                logger.info("Order %d advanced to %s", order.id, next_status)

        db.commit()
    except Exception as e:
        logger.error("Simulator error: %s", e)
        db.rollback()
    finally:
        db.close()


def start_simulator(app=None):
    """Start the APScheduler background job."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(_advance_orders, "interval", seconds=10, id="order_sim")
        scheduler.start()
        logger.info("Order simulator started (interval=10s)")
        return scheduler
    except Exception as e:
        logger.warning("Could not start simulator: %s", e)
        return None
