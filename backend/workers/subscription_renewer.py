import logging
import signal
from threading import Event

from app.core.logging import setup_logging
from app.core.config import settings
from workers.m365_subscriptions import check_and_renew_subscriptions

log = logging.getLogger("subscription_renewer")
stop_event = Event()


def _handle_shutdown(signum, frame):
    stop_event.set()


def main():
    setup_logging()
    log.info("Subscription renewer started")

    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)

    renew_interval = max(60, settings.SUBSCRIPTION_RENEW_INTERVAL_SECONDS)
    while not stop_event.is_set():
        check_and_renew_subscriptions()

        if stop_event.wait(renew_interval):
            break

    log.info("Subscription renewer stopped")


if __name__ == "__main__":
    main()
