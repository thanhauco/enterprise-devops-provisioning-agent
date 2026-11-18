# Security model

## Trust boundaries

- YAML, CLI arguments, requirements text, and LLM output are untrusted inputs.
- The planner is read-only and fingerprints the action set.
- Deterministic policy is the only local policy authority; LLM output cannot change it.
- Mutations require `PROVISIONING_ALLOW_MUTATIONS=true`, explicit CLI confirmation, a valid current plan where applicable, and an operation-bound signed approval token for provisioning/Terraform apply/STAGING/PRODUCTION deployment. Every API endpoint except `/health` requires a bearer token.
- GitHub credentials are read from environment or a private key file and are never serialized into plans.
- Azure uses GitHub OIDC and environment-specific identities; no client secrets are stored in GitHub Actions.

## Required controls

- Prefer GitHub App installation tokens over PATs.
- Scope environment identities to their resource groups and target-specific roles; grant ACR push only to the builder identity.
- Protect STAGING and PRODUCTION with GitHub environment reviewers, prevent self-review, and protected branches.
- Keep Terraform state in a dedicated private Storage Account with Azure AD authentication and separate environment keys.
- Use Key Vault RBAC and managed identities. The sample ACA workload has system identity and ACR Pull / Key Vault Secrets User role assignments.
- Promote only a verified immutable image digest.
- Store approval keys and API bearer tokens in a secret manager. Never commit `.env` or approval tokens.
- Enable audit retention, telemetry, alerts, and SIEM integration before production.

## Approval semantics

The HMAC token proves possession of a shared secret and binds a token to a specific operation/plan hash. It does **not** identify a human approver, provide separation of duties, or replace GitHub environment protection. In production, the authoritative approval must be performed by the configured GitHub environment reviewers or an enterprise approval service.

## Known limitations

- Entra application/service-principal creation and organization-level consent are manual prerequisites.
- The included Terraform infrastructure baseline is Azure Container Apps. App Service, AKS, and Azure ML deployment adapters expect pre-provisioned targets.
- The example ACA baseline is not a complete private-network architecture. Configure VNet integration/private endpoints/private DNS and Front Door/WAF as required.
- The API does not include SSO, rate limiting, a centralized authorization service, or a secret rotation workflow.
- Local audit JSONL is not tamper-proof; use central immutable retention/SIEM export.
