from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional, Tuple

from azure.storage.queue import QueueClient

from app.core.config import settings

log = logging.getLogger("queue.azure")


@dataclass(frozen=True)
class QueueReceipt:
    """
    Receipt required to delete a message from Azure Storage Queue.
    Azure uses (message_id, pop_receipt).
    """
    message_id: str
    pop_receipt: str


class PipelineQueue:
    """
    Concrete Azure Storage Queue wrapper for this app.

    - enqueue(payload) -> sends JSON payload
    - dequeue() -> returns (receipt, payload) or None
    - delete(receipt) -> deletes message after successful processing
    """

    def __init__(self, conn_str: str, queue_name: str) -> None:
        if not conn_str:
            raise RuntimeError("AZURE_QUEUE_CONN is empty. Set it in .env")

        self.queue_name = queue_name
        self.client = QueueClient.from_connection_string(conn_str, queue_name)

        # Ensure queue exists
        try:
            self.client.create_queue()
        except Exception:
            # create_queue can throw if it already exists; safe to ignore for demo
            pass

        log.info("Queue ready: %s", queue_name)

    def enqueue(self, payload: dict) -> None:
        msg = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        self.client.send_message(msg)

    def dequeue(self) -> Optional[Tuple[QueueReceipt, dict]]:
        """
        Receive ONE message (if available).

        Returns:
            (QueueReceipt, payload_dict) or None if empty
        """
        pager = self.client.receive_messages(messages_per_page=1)
        page = next(pager.by_page(), None)
        if not page:
            return None

        msg = next(iter(page), None)
        if not msg:
            return None

        try:
            payload = json.loads(msg.content)
            if not isinstance(payload, dict):
                payload = {"type": "invalid_payload", "raw": msg.content}
        except Exception:
            payload = {"type": "invalid_json", "raw": msg.content}

        receipt = QueueReceipt(message_id=msg.id, pop_receipt=msg.pop_receipt)
        return receipt, payload

    def delete(self, receipt: QueueReceipt) -> None:
        self.client.delete_message(receipt.message_id, receipt.pop_receipt)


# Singleton instance used by the app/worker
queue = PipelineQueue(
    conn_str=settings.AZURE_QUEUE_CONN,
    queue_name=settings.AZURE_QUEUE_NAME,
)
