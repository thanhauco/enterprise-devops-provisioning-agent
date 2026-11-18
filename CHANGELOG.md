# Changelog

This repository includes a reconstructed October 2026 commit timeline. The timestamps
are simulated for chronology and are not contemporaneous evidence of development.

## 0.2.0
- Add validated provisioning configuration, policy checks, dry-run planning, and a
  guarded GitHub repository creation adapter.
- Add API, CLI, repository templates, Terraform baseline, and security guidance.

## 1.0.0 - December 2026
- Implement LangGraph intake, optional Azure OpenAI interpretation, deterministic policy, signed approvals, and full plan fingerprinting.
- Add GitHub App authentication, idempotent repository governance, reviewer resolution, rulesets, environment policies, and atomic executable-aware scaffold commits.
- Add Azure OIDC/RBAC bootstrap, Terraform saved-plan adapter, Azure Container Apps infrastructure, digest-based deployment adapters, staged promotion, rollback history, and CI supply-chain workflows.
- Add FastAPI mutation authentication, audit events, optional Azure Monitor telemetry, threat model, architecture docs, operations runbooks, and expanded tests.
- October 2026 commit timestamps in the original 20-commit history remain reconstructed/simulated; this release's commits are dated when implemented.


## Follow-up hardening

- Require bearer authentication for plan and intake API endpoints; add guarded rollback API.
- Exclude generated caches, Terraform state, and local artifacts from GitHub scaffold commits.
- Render Terraform backend/tfvars through a validated Python generator with HCL-safe string escaping instead of interpolated shell heredocs.
- Refresh scanner, CodeQL, Terraform setup, and rollback checkout action references; document SHA-only policy requirements.
- Add regression tests for API authorization and Terraform configuration rendering.
