"""settlement-worker: receive accepted payments from Service Bus and settle them."""

import logging
import signal
from types import FrameType

from azure.servicebus import ServiceBusClient, ServiceBusReceivedMessage, ServiceBusReceiver
from sqlalchemy import Engine, create_engine

from settlement_worker.config import get_settings
from settlement_worker.settle import Outcome, handle, settle

log = logging.getLogger("settlement_worker")


class Shutdown:
    """Kubernetes stops a pod with SIGTERM (Ctrl+C sends SIGINT). Finish the current
    message, then exit, instead of dying halfway through."""

    def __init__(self) -> None:
        self.requested = False
        signal.signal(signal.SIGTERM, self._request)
        signal.signal(signal.SIGINT, self._request)

    def _request(self, signum: int, frame: FrameType | None) -> None:
        log.info("shutdown requested (signal %s)", signum)
        self.requested = True


def process(
    receiver: ServiceBusReceiver, message: ServiceBusReceivedMessage, engine: Engine
) -> None:
    body = b"".join(message.body)
    try:
        outcome = handle(body, lambda payment_id: settle(engine, payment_id))
    except Exception:
        # Probably temporary (database down?). Give the message back; Service Bus
        # redelivers it, and after MaxDeliveryCount tries moves it to the dead-letter queue.
        log.exception("settlement failed, abandoning message %s", message.message_id)
        receiver.abandon_message(message)
        return

    if outcome is Outcome.POISON:
        log.error("unreadable message %s, dead-lettering", message.message_id)
        receiver.dead_letter_message(
            message, reason="UnreadableBody", error_description="no valid payment_id"
        )
    else:
        log.info("payment %s: %s", message.message_id, outcome)
        receiver.complete_message(message)  # only now is it removed from the queue


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)  # the SDK is chatty at INFO
    settings = get_settings()
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    shutdown = Shutdown()

    with (
        ServiceBusClient.from_connection_string(settings.servicebus_connection) as client,
        client.get_queue_receiver(settings.queue_name) as receiver,
    ):
        log.info("listening on %s", settings.queue_name)
        while not shutdown.requested:
            batch = receiver.receive_messages(
                max_message_count=settings.batch_size, max_wait_time=settings.max_wait_seconds
            )
            for message in batch:
                process(receiver, message, engine)
    log.info("stopped")


if __name__ == "__main__":
    run()
