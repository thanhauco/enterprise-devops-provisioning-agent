# Security model

## Trust boundaries

- The YAML project file is untrusted input and is schema-validated before planning.
- The planner is read-only. It describes intended changes but cannot authorize them.
- The policy layer is deterministic and rejects unsafe configurations.
- The apply path requires explicit CLI confirmation and a separate environment mutation flag.
- GitHub credentials are read from the process environment and never serialized into plans.

## Required production controls

- Prefer GitHub App installation tokens or short-lived fine-grained tokens over PATs.
- Use Entra workload identity federation/OIDC; do not store Azure client secrets in GitHub.
- Scope each environment identity to its own resource group and required data-plane actions.
- Require production environment reviewers and protected deployment branches.
- Promote the same immutable image digest from DEV through PRODUCTION.
- Store secrets in Key Vault; redact credentials and personal data from logs.

## Current limitations

The starter does not yet implement GitHub ruleset payload generation, reviewer slug resolution,
Azure federated credential creation, RBAC assignment, Terraform execution, or deployment.
A successful repository creation is reported as `partially_provisioned`, not complete.
