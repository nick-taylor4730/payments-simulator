"""Tell the settlement-worker about accepted payments, through a Service Bus queue."""

import json
import threading
from functools import lru_cache
from typing import Protocol

from azure.servicebus import ServiceBusClient, ServiceBusMessage

from payments_api.config import get_settings
from payments_api.tables import Payment


class Publisher(Protocol):
    """Anything with a publish() method. Tests swap in a fake that just records calls."""

    def publish(self, payment: Payment) -> None: ...


def accepted_event(payment: Payment) -> dict:
    """What the worker needs to settle the payment. Amounts travel as strings, never floats."""
    return {
        "payment_id": str(payment.id),
        "end_to_end_id": payment.end_to_end_id,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "debtor_account": payment.debtor_account,
        "creditor_account": payment.creditor_account,
    }


class ServiceBusPublisher:
    def __init__(self, connection_string: str, queue_name: str) -> None:
        client = ServiceBusClient.from_connection_string(connection_string)
        # Opening a sender costs several network round trips (~1 s against the emulator).
        # Open it once and reuse it, or every payment pays that cost and the latency SLO suffers.
        self._sender = client.get_queue_sender(queue_name)
        # A sender isn't thread-safe, and FastAPI runs our sync route on a thread pool.
        self._lock = threading.Lock()

    def publish(self, payment: Payment) -> None:
        message = ServiceBusMessage(
            json.dumps(accepted_event(payment)),
            # Same payment, same message_id: Service Bus drops the copy if we send twice.
            message_id=str(payment.id),
            content_type="application/json",
            subject="PaymentAccepted",
        )
        with self._lock:
            self._sender.send_messages(message)


@lru_cache
def get_publisher() -> Publisher:
    settings = get_settings()
    return ServiceBusPublisher(settings.servicebus_connection, settings.settlement_queue)
