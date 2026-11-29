# Build and validation record

This record describes local validation of the repository archive. It is not a claim of a live Azure or GitHub deployment.

## Passed locally

- `.venv/bin/pytest -q`: 40 tests passed.
- `.venv/bin/ruff check .`: passed.
- `.venv/bin/mypy devops_agent`: passed (20 source files).
- `.venv/bin/pip-audit`: passed (no known vulnerabilities found).
- YAML parsing: all repository YAML/YML workflow files parsed successfully.

## Not executed / requires external tooling or credentials

- Terraform `fmt`, `init`, `validate`, `plan`, and `apply`: Terraform CLI was unavailable.
- Azure CLI and live Entra/OIDC/RBAC, ACR, Key Vault, Container Apps, App Service, AKS, and Azure ML integration tests: no tenant credentials/resources were available.
- GitHub App, repository rulesets, environment protection, GitHub Actions, attestations, and registry operations: no GitHub organization credentials were available.
- Container build, Trivy scan, SBOM/provenance verification, and runtime health checks: not run in a live CI environment.

## Remaining enterprise rollout gates

- Create the required Entra applications/service principals and grant reviewed permissions.
- Configure GitHub App permissions, repository/environment variables, and protected reviewers.
- Create the remote Terraform state backend and grant container-scoped Blob Data Contributor to each Terraform identity.
- Generate and commit `.terraform.lock.hcl` for the provider/platform used by the target environment.
- Resolve all remaining GitHub Action version tags to reviewed full SHAs if required by organizational policy.
- Implement/approve private endpoints, private DNS, VNet topology, WAF/ingress, centralized SSO/approval, SIEM retention, alerts, DR, and incident response.
- Run integration, penetration, and recovery tests in a disposable GitHub organization and non-production Azure subscription.

A local unit-test pass is not production certification.
