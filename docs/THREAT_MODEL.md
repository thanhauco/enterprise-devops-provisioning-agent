# Threat model

## Assets

GitHub repositories and governance, Azure subscriptions/resource groups, Entra applications and federated credentials, Terraform state, container images and attestations, deployment history, approval secrets, and audit records.

## Adversaries and abuse cases

| Threat | Control | Residual risk |
|---|---|---|
| Prompt injection in requirements | LLM output is advisory; no tool execution; deterministic policy and plan | Human may approve an unsafe but policy-compliant request |
| Malicious or stale plan | Config-bound fingerprint, repo binding, policy revalidation | Compromised config or approval key |
| Unauthorized cloud mutation | Explicit mutation flag, short-lived OIDC, environment identities, RBAC scope | Azure role assignment may still be broader than workload needs |
| Production deployment without review | GitHub environment reviewer gate + single-use operation-bound approval token | HMAC token does not establish approver identity; enforce GitHub/enterprise approval |
| Mutable image/tag substitution | Digest-only image references and same-digest promotion | Registry/attestation verification must be enabled and validated |
| Compromised CI action | Workflow actions pinned to full commit SHAs, Dependabot, org allow-list requirement | Transitive action dependencies and org allow-list policy still require governance review |
| Terraform plan substitution | Saved binary plan hash is checked immediately before apply | State/backend and runner compromise remain critical risks |
| Audit/deployment history tampering | File mode 0600; optional Azure Blob with identity-based access and ETag concurrency | Local JSONL is not tamper-proof; central immutable retention is required for production |
| Secret disclosure | No secrets in YAML/plans; OIDC; Key Vault; minimal logs | Operators can still leak tokens through shell history or CI logs |
| API misuse | Bearer token on all non-health endpoints, constant-time comparison, scoped config/plan paths, sanitized errors, correlation IDs | No built-in SSO, rate limit, network policy, or secret rotation service |

## Security invariants

- LLM output never becomes an executable command or authorization decision.
- A plan is not authorization; every mutation has a separate gate.
- Production approvals cannot be disabled in project configuration.
- No cloud client secret is needed for GitHub Actions when OIDC is configured.
- Artifact promotion uses a single immutable digest.
- Production runtime identity is distinct from DEV/QA/STAGING identities.
- Terraform state and deployment history must be protected independently of source control.

## Required pre-production actions

1. Complete threat-model review with the platform/security owner.
2. Replace local HMAC token approval with SSO-backed multi-party approval if required by policy.
3. Pin all third-party Actions to reviewed full commit SHAs and enforce an action allow-list.
4. Restrict API network ingress; use workload identity and a central secret manager.
5. Add private endpoints, private DNS, network egress controls, and approved ingress/WAF design.
6. Enable immutable audit retention / SIEM export and test incident response.
7. Run integration and penetration tests in a disposable organization and Azure subscription.
