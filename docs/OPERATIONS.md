# Operational runbook

## Safe planning

1. Copy `config/project.example.yaml` and replace every `REPLACE_*` value.
2. Select a supported deployment target and configure its infrastructure adapter.
3. Run `devops-agent plan --config ./project.yaml --out ./plan.json`.
4. Review the plan, policy errors, repository identity, environment order, and permissions.

## Mutation gate

Apply requires both the CLI `--confirm` flag and `PROVISIONING_ALLOW_MUTATIONS=true`.
Use a short-lived GitHub token scoped to the target organization and repository operations.
Do not put tokens in YAML, source control, plans, logs, or CI artifacts.

## Recovery

Repository creation is not transactional. If a run fails after repository creation,
inspect the repository before retrying. The current adapter does not reconcile existing
repositories or roll back external resources. Azure identity, RBAC, Terraform apply,
environment protection, and deployment adapters are not implemented.
