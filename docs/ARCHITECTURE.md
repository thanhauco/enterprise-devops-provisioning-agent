# Architecture and component contracts

## Control plane

1. **Intake** accepts requirements as untrusted text. LangGraph orchestrates interpret, validate, plan, and finish nodes. Azure OpenAI is optional and emits advisory JSON only.
2. **Configuration** uses Pydantic v2 to validate GitHub, Azure, deployment, approval, and LLM settings.
3. **Policy** evaluates deterministic invariants. Policy errors block plan application.
4. **Planner** serializes the intended action set and fingerprints it with SHA-256. `generated_at` is informational and excluded from the fingerprint.
5. **Approval** creates a short-lived HMAC token bound to one operation subject. The key must be protected by an operator secret manager. This token is not a user identity assertion.
6. **Orchestrator** verifies mutation flag, repository, plan fingerprint, policy, and approval before calling the GitHub adapter.

## GitHub adapter

- Preferred authentication is GitHub App JWT -> installation access token. PAT is a local-development fallback.
- Repository creation is idempotent and supports org-owned or authenticated-user repositories.
- Default branch and repository ruleset are applied through REST APIs.
- Reviewer values are `user:login` or `team:slug` and are resolved to numeric GitHub IDs.
- Environment branch policy is created per configured pattern.
- Initial scaffold is committed as one atomic Git tree/commit/ref update.

## Azure adapter

- Azure CLI context is explicitly set and checked against configured tenant/subscription; environment resource groups are pre-created with cost-center and data-classification tags.
- Runtime and Terraform identities are separate Entra applications per environment. Federated credential subject format is `repo:ORG/REPO:environment:ENV` with GitHub issuer and Azure token-exchange audience.
- Runtime deployment role is scoped to the environment resource group; Terraform identities receive Contributor + RBAC Administrator only at their environment resource group. DEV gets ACR push on the shared registry; non-DEV Terraform identities receive scoped registry rights to attach ACR Pull.
- Existing Entra app/service principal objects are prerequisites. Identity creation and tenant-wide consent are intentionally outside the automated mutation path.

## Infrastructure adapter

Terraform validates HCL, initializes the selected backend, writes a binary saved plan, records SHA-256, and applies only when the supplied hash matches. `-auto-approve` is used only with the exact saved binary plan after a separate signed approval token and explicit mutation flag in the CLI path, or a protected GitHub environment approval in the Actions path. A destroy plan is generated separately and is never applied automatically.

## Release adapter

A release is identified by `sha256:<64 lowercase hex>`. The registry image reference is always `registry/repository@digest`. Promotion is sequential and stores successful deployment events. For durable cross-process history, set `DEPLOYMENT_HISTORY_BLOB_URL` to a pre-created Azure Blob container and grant the agent identity Blob Data Contributor. Local JSONL is for development only.

## Observability

- Every HTTP request receives or propagates a correlation ID.
- Mutation events are appended to a local JSONL audit file with restrictive file permissions.
- When `APPLICATIONINSIGHTS_CONNECTION_STRING` is present and `.[azure]` is installed, Azure Monitor OpenTelemetry is configured.
- Never put secrets, access tokens, prompts containing personal data, or connection strings in event details.
