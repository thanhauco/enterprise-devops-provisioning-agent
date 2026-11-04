# Enterprise Repository & DevOps Provisioning Agent

A policy-driven Python agent scaffold for provisioning GitHub repositories and Azure CI/CD foundations for Python / AI / ML / LLM projects.

## Scope

- GitHub repository creation and baseline settings
- Branch rulesets and deployment environments
- Python project CI workflow
- Azure deployment workflow using GitHub OIDC
- Terraform starter for Azure Container Registry
- Dry-run-first provisioning plan and approval boundary
- Auditable JSON plan output

**This is a starter implementation, not a turnkey production deployment.** It does not create Azure Entra federated credentials or assign Azure RBAC automatically. Those tenant-level actions need an approved bootstrap identity and organization-specific security review. The deploy workflow deliberately calls a deployment adapter that you must implement for your chosen Azure runtime (Container Apps, AKS, App Service, ML workspace, etc.).

## Architecture

```text
Project request (YAML)
        |
        v
FastAPI / CLI
        |
        v
Provisioning Agent (planner)
        |
        +--> Policy validation (deny unsafe defaults)
        |
        +--> GitHub adapter --> repository / ruleset / environments
        |
        +--> Template renderer --> GitHub Actions / docs
        |
        +--> Azure bootstrap outputs (OIDC + RBAC prerequisites)
        |
        v
Audit report + operator approval
```

## Quick start

Requirements: Python 3.12+, GitHub organization access, and optionally Azure CLI/Terraform for infrastructure work.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Set `GITHUB_TOKEN` to a fine-grained token or GitHub App installation token. Prefer a GitHub App for enterprise automation. Grant only the repository and organization permissions required by your governance model.

Validate and create a plan without making changes:

```bash
devops-agent plan --config config/project.example.yaml --out plan.json
```

Apply only after reviewing the plan:

```bash
devops-agent apply --config config/project.example.yaml --plan plan.json
```

The apply command requires `--confirm` and `PROVISIONING_ALLOW_MUTATIONS=true`. Start with a test organization/repository.

Run the API:

```bash
uvicorn devops_agent.api:app --reload
```

## Project configuration

Edit `config/project.example.yaml`. Important fields:

- `github.owner`: organization or user that owns the repository
- `github.visibility`: private by default
- `github.default_branch`: usually `main`
- `azure.subscription_id`, `azure.tenant_id`, `azure.location`
- `azure.environments`: dev, qa, staging, production
- `deployment.target`: intentionally `manual` until you select a runtime
- `approvals.production_required`: true

Do not put tokens, passwords, private keys, or connection strings in YAML.

## Azure OIDC bootstrap

Create separate federated credentials for each environment identity, with subject values matching:

```text
repo:ORG/REPO:environment:dev
repo:ORG/REPO:environment:qa
repo:ORG/REPO:environment:staging
repo:ORG/REPO:environment:production
```

Use separate Entra applications or user-assigned managed identities per environment where practical. Restrict each identity's Azure RBAC scope. Give production a separately controlled identity and approval boundary. Configure the GitHub Actions environment variables:

- `AZURE_CLIENT_ID`
- `AZURE_TENANT_ID`
- `AZURE_SUBSCRIPTION_ID`

These are identifiers, not secrets. GitHub workflow permissions must include `id-token: write`. No Azure client secret is required when federation is configured.

## GitHub permissions

For repository creation/configuration, use a GitHub App or fine-grained token with the minimum required permissions. Depending on operations, typical permissions include:

- Administration: write (repository settings, rulesets, environments)
- Contents: read/write (initial files, if enabled)
- Metadata: read
- Actions: read/write only if managing Actions settings/secrets
- Members: read only if resolving team access

Organization-level policy and team management may require organization permissions and organization-owner approval. This scaffold does not silently grant team access.

## CI quality gates

The included CI workflow runs Ruff, mypy, pytest, coverage, pip-audit, and CodeQL. Tune thresholds and scanners to your enterprise baseline. For AI/ML projects, add model artifact provenance, dataset lineage, prompt/evaluation regression tests, model-card checks, and ML supply-chain controls as required.

## Production hardening checklist

- [ ] Replace PAT with GitHub App installation authentication
- [ ] Pin third-party Actions to reviewed full commit SHAs
- [ ] Add organization-level rulesets and required reviewers
- [ ] Configure OIDC federated credentials for each environment
- [ ] Scope Azure RBAC to resource groups/resources, not subscription-wide Owner
- [ ] Select and implement the Azure deployment target adapter
- [ ] Add artifact signing / provenance and container SBOM
- [ ] Configure retention, audit export, alerting, and break-glass process
- [ ] Review GitHub plan feature availability for private environment protection
- [ ] Run threat modeling and security review before production use


## Operational status

This is a starter implementation, not a production-ready provisioning service. The only
external mutation currently implemented is GitHub organization repository creation. Rulesets,
environment protection, Azure Entra federation/RBAC, Terraform apply, and deployment require
additional adapters. `apply` checks a plan fingerprint and requires both `--confirm` and
`PROVISIONING_ALLOW_MUTATIONS=true`. See [the operations runbook](docs/OPERATIONS.md).

## Reconstructed commit history

The October 2026 Git timestamps in this archive are simulated to represent a requested
20-step development sequence. They do not establish that the work occurred on those dates.
