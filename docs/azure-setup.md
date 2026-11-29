# Azure setup (created by hand)

Almost everything in this project is created by Terraform. The few resources below
were made by hand (portal or Azure CLI) during Phase 0, because they have to exist
before Terraform runs or must survive `terraform destroy`. They are tagged
`managedby=manual` so nobody mistakes them for Terraform-managed resources.

Names and tags follow the Microsoft
[Cloud Adoption Framework](https://learn.microsoft.com/azure/cloud-adoption-framework/ready/azure-best-practices/resource-naming)
pattern `<type>-<workload>-<environment>`, with workload `paysim`.

## Resources

| Resource | Name | Purpose |
|----------|------|---------|
| Subscription | `sub-paysim-dev` | Pay-As-You-Go subscription for the dev environment |
| Resource group | `rg-paysim-shared` | Long-lived resources; never destroyed by Terraform |
| Action group | `ag-paysim-cost` | Email and SMS notification target for cost alerts |
| Budget | `bg-paysim-dev` | Monthly budget of $20 on the subscription |

## Budget alerts

| Threshold | Type | Notifies |
|-----------|------|----------|
| 50% | Actual | `ag-paysim-cost` (email + SMS) |
| 80% | Actual | `ag-paysim-cost` (email + SMS) |
| 100% | Actual | `ag-paysim-cost` (email + SMS) |

A budget only warns; it never stops spend, and cost data lags by up to a day.
The real cost control is tearing the environment down after every working session
(from Phase 3 onwards).

## Tags

Every resource and resource group carries:

| Tag | Value |
|-----|-------|
| `workload` | `paysim` |
| `environment` | `dev` |
| `owner` | `nick` |
| `costcenter` | `portfolio` |
| `managedby` | `manual` or `terraform` |

## CI/CD

An Azure DevOps project (`payments-simulator`, private) is linked to this repository
through the Azure Pipelines GitHub App, installed on this repository only. No
pipeline exists yet; that is Phase 2.
