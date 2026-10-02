# Security model

## Trust boundaries
- Requester: can request a project but cannot self-approve privileged actions.
- Agent runtime: receives short-lived GitHub credentials and emits plans.
- GitHub App: installation-scoped repository access.
- GitHub Actions: OIDC token scoped to repository + environment.
- Entra identity: federated trust restricted to exact subject.
- Azure resource: RBAC scoped to resource group/resource.

## Required controls
- Private by default.
- Read-only workflow permissions unless a job requires more.
- Full-SHA pinning of third-party Actions before production.
- Required PR reviews and status checks.
- Production environment reviewers.
- No stored Azure client secrets.
- Separate identities and RBAC for each environment.
- Secret scanning, dependency scanning, SAST, container scan, SBOM.
- Immutable artifact promotion.
- Centralized audit logs and alerting.

## Threats to address
Prompt injection in project descriptions, malicious workflow changes, dependency confusion, compromised Actions, token exfiltration, untrusted pull-request code, overly broad OIDC subjects, privilege escalation, and Terraform state exposure.

Treat project metadata and README content as untrusted input. The LLM must never be able to override policy checks.
