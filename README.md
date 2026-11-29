# Payments Simulator

A mock real-time payment rail, built and operated like a production service.

Clients submit a simplified ISO 20022 **pacs.008** (credit transfer) and get back a
**pacs.002** (payment status report). Behind the API, a settlement worker settles
accepted payments and a reconciliation job checks the ledger against settlement
records. The point of the project is the operations layer: SLOs, error budgets,
burn-rate alerts, fault injection, runbooks and postmortems.

> **Status:** Phase 0 (setup) complete. Nothing runs yet; Phase 1 builds the services
> locally. See the [design note](docs/design-note.md) for what is being built and why,
> and [Azure setup](docs/azure-setup.md) for the few resources created by hand.

## Stack

| Area | Choice |
|------|--------|
| Services | Python 3.12+, FastAPI, Pydantic, SQLAlchemy + Alembic, pytest, Ruff |
| Infrastructure | Terraform (`azurerm`), remote state in Azure Storage |
| Platform | AKS, ACR, Service Bus, PostgreSQL Flexible Server, Key Vault, Application Insights |
| CI/CD | Azure Pipelines (YAML), workload identity federation (no client secrets) |
| Observability | Prometheus + Grafana in-cluster (kube-prometheus-stack), OpenTelemetry |

## Repository layout

```
services/
  payments-api/        FastAPI: accepts pacs.008, returns pacs.002
  settlement-worker/   Consumes accepted payments from the queue, settles them
  recon-job/           Scheduled ledger vs settlement reconciliation
infra/terraform/
  bootstrap/           One-off: creates the Terraform state storage account
  modules/             One module per component (network, aks, postgres, ...)
  envs/dev/            The dev environment that wires the modules together
docs/
  design-note.md       Payment flow, planned SLOs, scope
  runbooks/            One runbook per alert (Phase 6)
  postmortems/         Blameless postmortems (Phase 6)
```

## Roadmap

| Phase | What | Status |
|-------|------|--------|
| 0 | Setup: accounts, tools, budget alerts, this repo, design note | Done |
| 1 | Services running locally with Docker Compose | Not started |
| 2 | CI on every pull request (Azure Pipelines) | Not started |
| 3 | Terraform foundation for all Azure resources | Not started |
| 4 | Deploy to AKS with Helm | Not started |
| 5 | Observability and SLOs | Not started |
| 6 | Reliability engineering: chaos, runbooks, postmortems | Not started |
| 7 | Polish and publish | Not started |

## Licence

[MIT](LICENSE)
