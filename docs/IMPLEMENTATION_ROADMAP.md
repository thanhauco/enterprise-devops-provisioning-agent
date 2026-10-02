# Implementation roadmap

## Phase 1 - Bootstrap
- Configure GitHub App and installation permissions.
- Set up agent runtime identity and secret storage.
- Confirm GitHub organization policies and plan entitlements.
- Replace example configuration values.

## Phase 2 - Repository adapter
- Implement GitHub App JWT + installation token flow.
- Resolve team/reviewer slugs to numeric IDs.
- Create rulesets and environment branch policies.
- Commit scaffold files using Git Data API.
- Add idempotency and drift detection.

## Phase 3 - Azure bootstrap
- Create environment-specific Entra identities.
- Create federated credentials with exact GitHub subject and issuer/audience.
- Assign minimum Azure roles at resource group/resource scope.
- Add Terraform remote state, policy checks, and plan approval.

## Phase 4 - Runtime deployment
Choose one target and implement infra/deploy.sh:
- Azure Container Apps for containerized APIs/agents
- AKS for complex multi-service platforms
- App Service for conventional web APIs
- Azure Machine Learning for managed ML workloads

## Phase 5 - Enterprise controls
- GitHub organization rulesets and required workflows
- Action SHA pinning and allow-list
- Artifact signing and SBOM
- OPA/Azure Policy checks
- Audit export, metrics, alerts, and incident runbooks
- Disaster recovery and rollback validation
