# Enterprise DevOps Provisioning Agent

A policy-driven provisioning and release automation service for Python, AI/ML, and LLM projects on **GitHub + Microsoft Azure**. It plans repository governance, configures GitHub environments and branch rules, bootstraps Azure GitHub OIDC trust, runs saved Terraform plans, builds signed container artifacts, and promotes the same immutable digest through **DEV → QA → STAGING → PRODUCTION**.

> **Execution boundary:** this repository contains working local adapters and cloud automation code, but it does not contain your cloud credentials, create your Entra applications, approve production on your behalf, or prove that a deployment succeeded in your Azure tenant. Start with dry-run and test subscriptions. Review the target-specific limitations below before production use.

## Architecture

```text
Requirements
    |
    v
LangGraph intake ---- optional Azure OpenAI interpreter (advisory only)
    |
    v
Deterministic config + policy validation
    |
    v
Fingerprint-bound plan ---- human review / signed approval
    |
    +---- GitHub App / REST adapter
    |       repository, ruleset, environments, atomic scaffold commit
    |
    +---- Azure CLI adapter
    |       Entra federated credentials + resource-group-scoped RBAC
    |
    +---- Terraform adapter
    |       validate -> saved plan -> hash check -> approved apply
    |
    v
CI quality + container build + Trivy scan + SBOM/provenance
    |
    v
ACR immutable image digest
    |
    v
DEV -> QA -> STAGING -> PRODUCTION (same digest; production gate)
    |
    v
Health check + deployment history + JSONL audit + Azure Monitor OTel
```

The LLM never executes shell commands, changes policy, chooses cloud scopes, or grants approval. It only returns a structured interpretation of untrusted requirements. The deterministic planner and policy engine control whether an action is eligible to run.

## Implemented capabilities

| Area | Implementation |
|---|---|
| Requirements intake | LangGraph state graph; deterministic fallback; optional Azure OpenAI JSON interpretation |
| Policy | Private-by-default, four ordered environments, required CI checks, code-owner review, production reviewer, immutable digest |
| Plan integrity | Stable SHA-256 fingerprint; apply rejects a stale plan or mismatched repository |
| Approval | HMAC-signed, expiring, operation-bound token; explicit mutation flag; separate STAGING/PRODUCTION approval |
| GitHub | GitHub App installation-token flow (preferred), PAT fallback, idempotent repository creation, default branch, repository ruleset, environment reviewers/branch policies, atomic Git Data API scaffold commit |
| Azure identity | Separate runtime and Terraform Entra app federation per environment; tenant/subscription context check; target-specific runtime roles; Terraform Contributor/RBAC Administrator scoped to its resource group; DEV ACR push |
| Terraform | Format/validate, remote backend config, saved binary plan, SHA-256 verification before apply, destroy-plan generation |
| Runtime | Azure Container Apps, App Service, AKS, and Azure ML deployment adapters; digest-only deployment |
| Release | DEV → QA → STAGING → PRODUCTION predecessor check; same digest; STAGING/PRODUCTION approval; rollback to previous recorded digest |
| Security | OIDC, no stored cloud client secrets, non-root app container, ACR admin disabled, Key Vault RBAC, ACR pull managed identity, CodeQL, Dependabot, Trivy, SBOM and provenance |
| Operations | FastAPI endpoints, CLI, correlation IDs, JSONL audit, optional Azure Blob deployment history, optional Azure Monitor OpenTelemetry |

### Runtime and infrastructure scope

The Azure bootstrap creates tagged environment resource groups and federated identities. The included Terraform baseline provisions an **Azure Container Apps** stack inside those groups: shared ACR (DEV state), Log Analytics, Application Insights, Container Apps environment/app, Key Vault, system-assigned identity, and ACR Pull / Key Vault Secrets User role assignments.

The App Service, AKS, and Azure ML adapters implement image/deployment update calls against **pre-existing target resources**. Their complete target-specific Terraform infrastructure modules, private network topologies, ingress/WAF configuration, and cluster/workspace bootstrapping are not included in this baseline. Do not treat those three targets as turnkey infrastructure provisioning.

## Repository structure

```text
.
├── devops_agent/
│   ├── adapters/              # Azure CLI and Terraform adapters
│   ├── api.py                 # FastAPI API with bearer protection on mutations
│   ├── approvals.py           # Signed, expiring approval tokens
│   ├── audit.py               # Append-only local audit events
│   ├── azure_bootstrap.py     # Entra OIDC trust + scoped RBAC
│   ├── deployment.py          # Digest promotion, history, rollback
│   ├── github_client.py       # GitHub App / REST operations
│   ├── llm.py                 # Optional Azure OpenAI interpreter
│   ├── orchestrator.py        # Guarded GitHub provisioning
│   ├── planner.py             # Deterministic fingerprinted plan
│   ├── policy.py              # Deny-by-default policy checks
│   └── workflow.py            # LangGraph requirements intake
├── config/project.example.yaml
├── templates/repository/      # App scaffold, Dockerfile, CI/CD, Terraform, state bootstrap
├── docs/                      # Architecture, threat model, operations
└── tests/
```

## Quick start

Requirements: Python 3.12+, Git, Terraform 1.7+, Azure CLI, `kubectl` for AKS, and a GitHub organization where you can test repository administration.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev,azure]"
cp .env.example .env
```

Populate `config/project.example.yaml` with real values. Do not put secrets in YAML. For GitHub App authentication, configure `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and `GITHUB_APP_PRIVATE_KEY_PATH`. PAT fallback is intended for local development only.

Create and inspect a plan (no external mutations):

```bash
devops-agent plan --config config/project.example.yaml --out artifacts/plan.json
```

The example config intentionally contains placeholders and therefore fails policy validation until completed.

Optional requirements interpretation:

```bash
devops-agent intake --config config/project.example.yaml \
  --requirements "Create a Python FastAPI RAG service with private networking and four environments" \
  --use-llm
```

Set a high-entropy approval key in `APPROVAL_HMAC_SECRET` (32+ characters). The approval subject must match the exact operation and plan fingerprint. For a provisioning plan:

```bash
# subject format: provision:ORG/REPO:PLAN_SHA256
APPROVAL_TOKEN="$(devops-agent issue-approval --subject "provision:ORG/REPO:PLAN_SHA256")"
PROVISIONING_ALLOW_MUTATIONS=true devops-agent apply \
  --config config/project.example.yaml --plan artifacts/plan.json \
  --confirm --approval-token "$APPROVAL_TOKEN"
```

The CLI prints the token; capture it securely in a secret manager or shell variable. Do not store approval tokens in source control or CI logs.

## Phased deployment sequence

### Phase 0 - Configure identities and secrets

1. Create separate runtime and Terraform Entra application/service-principal identities for each environment (eight identities total). This separates application deployment from infrastructure administration.
2. Record each runtime app/client ID, application object ID, and service-principal object ID, plus the equivalent Terraform identity values, in the YAML config.
3. Configure GitHub App permissions: repository administration, contents read/write, metadata read, and organization team read for team reviewer resolution.
4. Configure GitHub environment variables: runtime `AZURE_CLIENT_ID`, Terraform `TF_AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `TF_STATE_RESOURCE_GROUP`, `TF_STATE_STORAGE_ACCOUNT`, `TF_STATE_CONTAINER`, `ACR_NAME`, `ACR_LOGIN_SERVER`, `SHARED_ACR_RESOURCE_GROUP`, `IMAGE_NAME`, `CONTAINER_APP_NAME`, `KEY_VAULT_NAME`, `COST_CENTER`, `DATA_CLASSIFICATION`, and any target-specific runtime names.
5. Create `APPROVAL_HMAC_SECRET` and `API_BEARER_TOKEN` in a secret manager. HMAC approval is a local workflow control, not a substitute for an enterprise identity approval system.

### Phase 1 - GitHub repository governance

```bash
PROVISIONING_ALLOW_MUTATIONS=true devops-agent apply \
  --config config/project.example.yaml --plan artifacts/plan.json \
  --confirm --approval-token "$APPROVAL_TOKEN"
```

This operation ensures the repository exists, sets the default branch, applies the main branch ruleset, configures the four GitHub environments, and commits the starter scaffold in one Git commit. Reviewer entries use `user:login` or `team:slug` notation. STAGING and PRODUCTION require reviewers and prevent self-review. GitHub environment protection capabilities may depend on the organization's GitHub plan.

### Phase 2 - Terraform remote state and Azure foundation

Bootstrap a dedicated state storage account with an operator identity that has the required permissions:

```bash
STATE_RESOURCE_GROUP=rg-terraform-state \
STATE_STORAGE_ACCOUNT=UNIQUESTORAGEACCOUNT \
AZURE_LOCATION=westus2 ./templates/repository/infra/bootstrap-state.sh
```

Assign Storage Blob Data Contributor to each Terraform identity at the state container scope. Copy `backend.hcl.example`, replace the storage account, and use a unique environment-specific state key.

First create the four resource groups and configure the runtime + Terraform GitHub OIDC identities:

```bash
PROVISIONING_ALLOW_MUTATIONS=true devops-agent bootstrap-azure \
  --config config/project.example.yaml --owner ORG --repository REPO --confirm
```

This requires a one-time bootstrap operator with permission to create resource groups, federated credentials, and scoped role assignments. The command gives each Terraform identity Contributor + Role Based Access Control Administrator at its own resource-group scope; runtime identities receive target-specific deployment roles. It does not grant subscription-wide Owner/Contributor to the CI identities.

Now run Terraform separately for each environment using a distinct backend key and tfvars file. The Terraform root uses the resource group created above. For a local operator run, use `use_oidc=false` and Azure CLI authentication; for a GitHub-hosted Terraform job, use the matching Terraform app client ID and `use_oidc=true`. Generate and commit `.terraform.lock.hcl` after provider initialization; the GitHub workflow uses `-lockfile=readonly` so it cannot silently upgrade provider versions.

```bash
devops-agent terraform-plan --terraform-dir templates/repository/infra/terraform \
  --var-file templates/repository/infra/terraform/terraform.tfvars \
  --backend-config templates/repository/infra/terraform/backend.hcl \
  --out artifacts/dev.tfplan
```

The command prints the plan SHA-256. Obtain an approval token with subject `terraform-apply:PLAN_SHA256`, then apply only the saved binary plan:

```bash
TF_APPROVAL="$(devops-agent issue-approval --subject "terraform-apply:PLAN_SHA256")"
PROVISIONING_ALLOW_MUTATIONS=true devops-agent terraform-apply \
  --terraform-dir templates/repository/infra/terraform \
  --plan-file artifacts/dev.tfplan --sha256 PLAN_SHA256 \
  --backend-config templates/repository/infra/terraform/backend.hcl \
  --approval-token "$TF_APPROVAL" --confirm
```

Create the shared Premium ACR once in the DEV/platform state (`create_acr=true`). After DEV Terraform has created it, grant the builder and other Terraform identities their ACR-scoped roles:

```bash
PROVISIONING_ALLOW_MUTATIONS=true devops-agent bootstrap-acr \
  --config config/project.example.yaml --confirm
```

For QA, STAGING, and PRODUCTION set `create_acr=false` and `acr_resource_group_name` to the shared registry resource group. Each environment state creates its own Container Apps environment/app, Log Analytics, Application Insights, Key Vault, and managed-identity role assignments while reusing the central ACR. Do not share Terraform state between environments. The generated `terraform.yml` workflow runs plan and apply as separate jobs, transfers the saved binary plan as a short-lived artifact, verifies its SHA-256, and uses the environment's Terraform OIDC identity. STAGING/PRODUCTION environment approvals protect both jobs.

### Phase 3 - Validate Azure OIDC and scoped role assignments

The `bootstrap-azure` command creates exact federated credential subjects `repo:ORG/REPO:environment:ENV` for both runtime and Terraform identities, pre-creates environment resource groups with cost/classification tags, and assigns scoped roles. `bootstrap-acr` is a separate post-ACR step: DEV runtime identity receives `AcrPush`; QA/STAGING/PRODUCTION Terraform identities receive Reader and RBAC Administrator on the shared registry so they can attach ACR Pull to their app identities.

The bootstrap assumes Entra applications/service principals already exist. It does not create identities, grant subscription-wide Owner, or store client secrets.

### Phase 4 - Build, scan, attest, and publish

The generated repository includes `build-publish.yml`: it authenticates with GitHub OIDC, builds a commit-tagged image, pushes to ACR, scans the immutable digest with Trivy, and publishes SBOM/provenance attestations. The image is deployed by digest, never by a mutable tag.

Configure the GitHub environment variables and enable required reviewers for STAGING and PRODUCTION. `deploy.yml` verifies the image digest and signed build provenance before deploying. The `deploy.sh` adapter performs a readiness check for public ACA/App Service endpoints and a Kubernetes rollout check for AKS.

### Phase 5 - Promote and rollback

Promote the exact same `sha256:...` digest in order:

```bash
PROVISIONING_ALLOW_MUTATIONS=true devops-agent deploy \
  --config config/project.example.yaml --environment dev --digest sha256:... --confirm
# QA follows DEV and does not require an additional reviewer token.
PROVISIONING_ALLOW_MUTATIONS=true devops-agent deploy \
  --config config/project.example.yaml --environment qa --digest sha256:... --confirm
# STAGING and PRODUCTION require operation-bound reviewer tokens.
STAGING_APPROVAL="$(devops-agent issue-approval --subject "deploy:sample-ai-platform:staging:sha256:...")"
PROVISIONING_ALLOW_MUTATIONS=true devops-agent deploy \
  --config config/project.example.yaml --environment staging --digest sha256:... \
  --approval-token "$STAGING_APPROVAL" --confirm
PROD_APPROVAL="$(devops-agent issue-approval --subject "deploy:sample-ai-platform:production:sha256:...")"
PROVISIONING_ALLOW_MUTATIONS=true devops-agent deploy \
  --config config/project.example.yaml --environment production --digest sha256:... \
  --approval-token "$PROD_APPROVAL" --confirm
```

The agent blocks QA without DEV, STAGING without QA, and PRODUCTION without STAGING. STAGING and PRODUCTION require reviewer-bound approval tokens in the CLI path; GitHub Actions additionally enforces the configured GitHub environment reviewers. Use `DEPLOYMENT_HISTORY_BLOB_URL` for durable cross-run history (pre-create the container and grant the agent identity Blob Data Contributor); otherwise history is local JSONL and is not suitable for multi-run production operation. `rollback.yml` redeploys a previously approved digest supplied by the operator; the CLI `rollback` command selects the previous local/remote history entry.

## API

```bash
export API_BEARER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn devops_agent.api:app --host 127.0.0.1 --port 8000
```

- `GET /health` - liveness
- `POST /plan` - dry-run plan and policy errors (bearer token)
- `POST /intake` - requirements interpretation and plan (bearer token)
- `POST /apply` - guarded GitHub provisioning (bearer token + signed approval)
- `POST /deploy` - guarded digest deployment (bearer token; STAGING/PRODUCTION signed approval)
- `POST /rollback` - guarded rollback to the prior recorded digest (bearer token; environment approval rules still apply)

Only `/health` is public; all other endpoints require `Authorization: Bearer <API_BEARER_TOKEN>`. Do not expose the API publicly without TLS, network restrictions, centralized identity, rate limiting, and secret-manager integration.

## Tests and quality

```bash
pytest
ruff check devops_agent tests
mypy devops_agent
pip-audit
```

The test suite uses fake cloud adapters and validates the Terraform GitHub-variable renderer; it does not validate a real GitHub organization, Azure subscription, Terraform provider plan, image registry, or runtime. Run a controlled integration test before production.

## Known constraints / production acceptance gates

- No real GitHub or Azure credentials are bundled. GitHub App and Entra applications/service principals must be created and permissioned by an administrator.
- HMAC approvals are cryptographic operation-bound acknowledgements, not user identity or multi-party approval. Use GitHub environment reviewers / your enterprise approval service as the authoritative production gate.
- The Terraform baseline is for Azure Container Apps. Other deployment adapters expect pre-provisioned App Service, AKS, or Azure ML resources.
- The included Terraform sample uses a public ingress option only when explicitly enabled in its variables; production ingress should be private behind Front Door/WAF or an approved private network design.
- The default state backend example is a shared Azure Blob backend with Azure AD auth; create it before Terraform init and restrict each environment's state key.
- GitHub Actions references are maintained with Dependabot. Several actions use version tags rather than immutable commit SHAs; organizations with a SHA-only policy must resolve and pin every action to a reviewed full commit SHA before rollout. Enforce an organization action allow-list.
- Azure ML CLI deployment updates the image field on an existing online deployment; endpoint creation, model registration, scoring contract, and traffic-split validation remain workload-specific.
- Azure Monitor export is optional and activates only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is present and the Azure optional dependencies are installed.
- No live deployment is claimed by this repository archive.

See [Architecture](docs/ARCHITECTURE.md), [Security model](docs/SECURITY_MODEL.md), [Threat model](docs/THREAT_MODEL.md), and [Operations runbook](docs/OPERATIONS.md).
