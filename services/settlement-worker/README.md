# settlement-worker

Consumes accepted payments from the queue (Redis or a Service Bus emulator locally,
Azure Service Bus in the cloud) and marks them settled in the ledger. Messages that
fail repeatedly go to the dead-letter queue. Built in Phase 1.
