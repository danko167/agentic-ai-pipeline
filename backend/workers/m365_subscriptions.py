import logging
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.integrations.m365.subscriptions import list_subscriptions, renew_subscription

log = logging.getLogger("worker.subscriptions")


def check_and_renew_subscriptions() -> None:
    """
    Check active subscriptions and renew any expiring within threshold hours.
    """
    try:
        subs = list_subscriptions()
        now = datetime.now(timezone.utc)
        renewal_threshold = now + timedelta(hours=settings.SUBSCRIPTION_RENEW_THRESHOLD_HOURS)

        for sub in subs:
            exp = sub.get("expiration_utc")
            if not exp:
                continue

            # Convert to datetime if it's a string
            if isinstance(exp, str):
                exp = datetime.fromisoformat(exp.replace("Z", "+00:00"))

            if exp < renewal_threshold:
                sub_id = sub.get("subscription_id")
                log.info("Renewing subscription %s (expires: %s)", sub_id, exp)
                renew_subscription(sub_id)
                log.info("Renewed subscription %s", sub_id)
    except Exception:
        log.exception("Failed to check/renew subscriptions")
