# Terraform

- `bootstrap/` creates the storage account that holds Terraform remote state. It is
  applied once, by hand, before anything else (a "chicken and egg" step: the state
  backend has to exist before other configs can use it).
- `modules/` holds one reusable module per component: `network`, `acr`, `aks`,
  `postgres`, `servicebus`, `keyvault`, `monitoring`.
- `envs/dev/` calls the modules with dev-sized settings. Adding `envs/prod/` later
  would reuse the same modules with different inputs.

Built in Phase 3. From then on, run `terraform destroy` (or the pipeline teardown
stage) at the end of every working session to keep costs near zero.
