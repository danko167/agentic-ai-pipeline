import logging
import signal
from datetime import datetime, timezone
from threading import Event

from app.core.logging import setup_logging
from app.queue.azure import queue
from workers.m365_processing import process_m365_notification
from workers.m365_subscriptions import check_and_renew_subscriptions

log = logging.getLogger("worker")
stop_event = Event()


def _handle_shutdown(signum, frame):
    stop_event.set()


def main():
    setup_logging()
    log.info("Email worker started. Polling queue...")

    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)

    empty_backoff = 0.5
    max_backoff = 5.0
    last_subscription_check = datetime.now(timezone.utc)

    while not stop_event.is_set():
        # Check and renew subscriptions every 3 hours
        now = datetime.now(timezone.utc)
        if (now - last_subscription_check).total_seconds() > 3 * 3600:
            check_and_renew_subscriptions()
            last_subscription_check = now
        
        try:
            item = queue.dequeue()
        except Exception:
            log.exception("Queue dequeue failed; backing off.")
            if stop_event.wait(2):
                break
            continue

        if not item:
            if stop_event.wait(empty_backoff):
                break
            empty_backoff = min(max_backoff, empty_backoff * 1.5)
            continue

        empty_backoff = 0.5
        receipt, job = item

        try:
            if job.get("type") != "process_m365_notification":
                log.warning("Unknown job type: %s", job.get("type"))
                queue.delete(receipt)
                continue

            process_m365_notification(job)
            queue.delete(receipt)

        except Exception:
            log.exception("Job failed (will retry): %s", job)
            if stop_event.wait(1):
                break

    log.info("Email worker stopped")


if __name__ == "__main__":
    main()
