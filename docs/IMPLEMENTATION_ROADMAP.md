# Implementation phases and acceptance criteria

## Phase 0 - Identity and configuration
- [x] Pydantic configuration model for GitHub, Azure, deployment, approvals, and LLM options.
- [x] Deny-by-default validation for required environments, private repositories, production review, deployment targets, immutable digest promotion, and identity placeholders.
- [ ] Operator creates Entra applications/service principals and configures GitHub App permissions.
- [ ] Replace all sample values and confirm Azure tenant/subscription context.

## Phase 1 - Repository governance
- [x] GitHub App installation token acquisition (PAT fallback for development).
- [x] Idempotent repository creation for organization or authenticated user.
- [x] Default branch, repository ruleset, team/user reviewer resolution, environment branch policy.
- [x] Atomic starter scaffold commit using the Git Data API.
- [ ] Integration test in a disposable GitHub organization and verify plan-specific environment protection behavior.

## Phase 2 - Azure foundation
- [x] Azure CLI tenant/subscription verification.
- [x] Per-environment runtime and Terraform GitHub OIDC federated credentials.
- [x] Resource-group pre-creation with tags; target-specific runtime role assignment; separate Terraform Contributor/RBAC Administrator roles at resource-group scope.
- [x] Separate ACR bootstrap for DEV AcrPush and non-DEV Terraform registry permissions.
- [x] Terraform format/validate/saved-plan/hash-verified-apply adapter.
- [x] ACA Terraform baseline: shared ACR, Log Analytics, App Insights, Key Vault, Container Apps, managed identity roles in bootstrap-created resource groups.
- [ ] Create Entra identities and state backend; test with separate state keys and non-production subscriptions.
- [ ] Complete private endpoints, private DNS, VNet integration, policy assignment, and customer-specific network topology.

## Phase 3 - Runtime and release
- [x] Container Apps, App Service, AKS, and Azure ML deployment command adapters.
- [x] Digest-only image references and sequential DEV -> QA -> STAGING -> PRODUCTION promotion guard.
- [x] Staging/production approval token requirements and rollback selection from deployment history.
- [x] CI quality gates, ACR build/push, Trivy scan, SBOM/provenance, readiness/rollout checks.
- [ ] Integration-test each target runtime. Non-ACA infrastructure modules and workload-specific health checks remain deployment-specific.
- [ ] Verify registry attestation behavior and GH CLI verification in the target GitHub Enterprise environment.

## Phase 4 - Enterprise operations
- [x] FastAPI API with bearer token on all non-health endpoints, guarded rollback, and correlation IDs.
- [x] JSONL audit events and optional Azure Blob deployment history.
- [x] Optional Azure Monitor OpenTelemetry export.
- [x] Dependabot, CodeQL workflow, dependency audit, Trivy image scan, non-root runtime container.
- [x] Pin workflow GitHub Actions to full commit SHAs and enforce `ruff`, `mypy`, `pytest`, and `pip-audit` in CI.
- [ ] Integrate enterprise SSO, centralized approval service, SIEM retention, alert routing, incident management, DR and restore exercises.
- [ ] Enforce an organization-level GitHub Actions allow-list and verify SHA-pinned actions in the target environment.
- [ ] Complete independent threat model, penetration test, and production change approval.

## Definition of done
A phase is operationally complete only after its acceptance tests pass against a real test tenant/organization with least-privilege identities. Unit tests with fakes prove local behavior only; they do not certify a live integration.
