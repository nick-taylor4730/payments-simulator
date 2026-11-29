# payments-api

FastAPI service. Accepts a simplified pacs.008 as JSON, validates it with Pydantic,
persists it, publishes accepted payments to the settlement queue, and returns a
pacs.002-style status: `ACSP` (accepted, settlement in process) or `RJCT`
(rejected, with an ISO reason code such as `AM02` or `DUPL`).

Exposes `/healthz` and `/metrics`. Built in Phase 1.
