# Build and validation record

This record describes local validation of the repository archive. It is not a claim of a live Azure or GitHub deployment.

## Passed locally

- `python -m pytest -q`: 34 tests passed.
- `python -m compileall -q devops_agent templates/repository/infra/terraform/scripts`: passed.
- YAML parsing: all 9 repository YAML/YML files parsed successfully.
- `python -m devops_agent.cli --help`: CLI command registration/startup passed.
- Git working tree was committed before archive creation.

## Not executed / requires external tooling or credentials

- Ruff and mypy: executables were unavailable; installing from PyPI was blocked by network/DNS restrictions.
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
