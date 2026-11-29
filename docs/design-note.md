# Design note: Payments Simulator

*Draft v0.1, Nov 29, 2026. One page on what this service does, how we'll know it is
healthy, and what it deliberately does not do.*

## 1. What it is

A mock real-time payment rail, loosely modelled on Canada's Real-Time Rail (RTR).
A participant sends a credit transfer as a simplified ISO 20022 **pacs.008**; the
rail validates it, answers synchronously with a **pacs.002** status, then settles it
asynchronously. A reconciliation job checks that the ledger and settlement records
agree. The service exists to be *operated*: every component emits the signals the
SLOs below need.

## 2. Payment flow

```mermaid
sequenceDiagram
    participant P as Participant (client)
    participant A as payments-api
    participant DB as PostgreSQL (ledger)
    participant Q as Service Bus queue
    participant W as settlement-worker
    participant R as recon-job (CronJob)

    P->>A: POST /payments (pacs.008 JSON)
    A->>A: Validate schema + business rules
    alt invalid or duplicate
        A-->>P: pacs.002 RJCT + reason code
    else valid
        A->>DB: Insert payment (status ACSP)
        A->>Q: Publish payment id
        A-->>P: pacs.002 ACSP
    end
    Q->>W: Deliver message
    W->>DB: Settle: status ACSC, write settlement record
    Note over Q,W: After N failed attempts, message goes to the dead-letter queue
    R->>DB: Compare ledger vs settlement records
    R-->>R: Emit mismatch count (metric + log)
```

**Statuses** (real ISO 20022 codes, so the vocabulary matches a production rail):
`ACSP` accepted, settlement in process · `ACSC` accepted, settlement completed ·
`RJCT` rejected.

**Simplified pacs.008 fields:** `msg_id`, `creation_datetime`, `end_to_end_id`,
`amount` + `currency` (CAD only), debtor name/account/agent, creditor
name/account/agent, optional remittance info.

**Reject reasons we will simulate:** `FF01` invalid format, `AM02` amount over
limit, `AC01` unknown account, `DUPL` duplicate `msg_id`.

**Two production-grade rules from day one:**
- **Idempotency.** Resubmitting the same `msg_id` never creates a second payment;
  it returns the original status (or `DUPL`). Clients retry on timeouts, so this is
  what stops a network blip from becoming a double payment.
- **Accept fast, settle async.** The API only does validation and one database
  write before answering. Settlement runs behind a queue, so a slow settlement path
  degrades settlement time, not the customer-facing response.

## 3. Planned SLOs (implemented in Phase 5)

All windows are rolling **28 days**. Each SLI is a ratio of good events to valid
events, which makes error budgets easy to compute and explain.

| # | SLI (good / valid) | Target | Error budget |
|---|--------------------|--------|--------------|
| 1 | **Acceptance latency:** pacs.008 requests answered in under 500 ms / all pacs.008 requests | 99% (i.e. p99 < 500 ms) | 1% of requests may be slower |
| 2 | **Acceptance success:** requests that get a valid pacs.002 (ACSP *or* RJCT) / all well-formed requests | 99.5% | 0.5% may fail (5xx, timeout) |
| 3 | **Settlement timeliness:** ACSP payments reaching ACSC within 60 s / all ACSP payments | 99.5% | 0.5% may settle late or not at all |
| 4 | **Reconciliation integrity:** recon runs completing on schedule with zero unexplained mismatches / all scheduled runs | 99.5% | about 1 bad run in 200 |

Notes on the choices:
- **A business reject is a success.** Rejecting an over-limit payment with `AM02`
  means the rail worked correctly. Only server-side failures burn the SLO 2 budget.
- **Why 99.5%, not 99.9%?** It is a single-region, single-node dev environment that
  gets torn down between sessions. An SLO should match what the system can
  honestly deliver; tightening it later is a deliberate decision, not a default.
- **Any reconciliation mismatch also alerts directly**, regardless of budget. In
  payments, money-out-of-balance is an integrity problem, not a performance one.
- **What 0.5% means in practice:** over 28 days, 0.5% is roughly 3 h 22 min of full
  outage, or 5,000 failed requests out of a million. Phase 5 alerts on how fast that
  budget is burning (multi-window burn-rate), not on single errors.
- SLIs are measured where the client sees them (API response time and status), with
  queue depth and dead-letter count as supporting signals on the dashboard.

## 4. Out of scope

- Real money, real participants, real ISO 20022 XML or schema validation. Messages
  are JSON shaped like pacs.008/pacs.002.
- Fraud, sanctions and AML screening; authentication beyond a basic API key.
- Multi-currency, FX, returns (pacs.004) and payment recalls (camt.056).
- High availability and multi-region failover (noted as "what I'd do next").
- A UI. Clients are curl, tests and a Locust load generator.
- Production-grade security hardening and compliance (PCI, SOC 2).

## 5. Key decisions and open questions

- **Decided:** AKS over Container Apps (more realistic for SRE roles, more to
  operate); in-cluster Prometheus/Grafana over managed (cost); Basic Service Bus
  tier unless topics are needed.
- **Open:** Redis or a Service Bus emulator for the local queue in Phase 1.
- **Open:** whether Azure Pipelines free hosted minutes need a request (check in
  Phase 2).
