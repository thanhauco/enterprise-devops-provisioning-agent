# Operations runbook

## 1. Validate before mutation

1. Copy the example YAML and replace every `REPLACE_*` value.
2. Confirm all four Azure environment records have separate runtime and Terraform Entra app/client/service-principal IDs.
3. Ensure the one-time bootstrap operator has resource-group creation, federated credential, and scoped role-assignment permissions; do not give these permissions to runtime identities.
4. Confirm target runtime names, registry login server, and reviewer `user:` / `team:` values.
5. Run `devops-agent plan` and inspect the entire JSON plan and policy errors.
6. Confirm GitHub App installation permissions and Azure CLI tenant/subscription.

## 2. Apply repository governance

- Set `PROVISIONING_ALLOW_MUTATIONS=true` only in the command environment performing the approved change.
- Issue an operation-bound approval token with `devops-agent issue-approval`.
- Run `devops-agent apply --confirm` with the reviewed plan.
- Inspect repository settings, ruleset, environment protection, and scaffold commit in GitHub.
- If a partial failure occurs, inspect the external resource before retrying; the adapter is idempotent for repository, ruleset, and environment operations, but external APIs are not one transaction.

## 3. Terraform

- Bootstrap the remote state storage account and container.
- Use Azure AD backend auth; grant Storage Blob Data Contributor at the state container scope.
- Use separate backend keys per environment.
- Review `terraform plan` output, saved binary plan, and SHA-256. Approval token subject must be `terraform-apply:<sha256>`.
- Apply only the same saved plan. If the file changes, regenerate and re-approve.
- For destruction, generate and review a destroy plan separately. Never automate destroy approval.

## 4. Azure identity

- `bootstrap-azure` checks active tenant/subscription, pre-creates the resource groups, creates runtime and Terraform exact environment subjects, and assigns scoped roles.
- After DEV Terraform creates the shared ACR, run `bootstrap-acr` before building images or applying non-DEV environment states.
- Confirm issuer is `https://token.actions.githubusercontent.com` and audience is `api://AzureADTokenExchange`.
- Verify runtime and Terraform identities are distinct; runtime roles and Terraform Contributor/RBAC Administrator are scoped to each resource group. DEV runtime identity receives ACR push on the shared registry.
- Test each workflow using the correct GitHub environment. Do not reuse production identity in lower environments.

## 5. Release / rollback

- Build once, scan, publish SBOM/provenance, and capture the resulting digest.
- Verify provenance before deployment.
- Promote the same digest DEV -> QA -> STAGING -> PRODUCTION. QA/STAGING/PRODUCTION are blocked if the preceding environment has not recorded that digest.
- STAGING and PRODUCTION require signed operation tokens in the CLI path and GitHub environment reviewer approval in Actions.
- Rollback by redeploying a previously approved digest. Verify application health and record the incident/change reference.
- For multi-run history, configure Azure Blob history and restrict the blob to the agent's managed identity.

## 6. Failure handling

- **GitHub 403:** check App installation access and repository/organization permission scopes; team reviewer lookup requires organization team read.
- **GitHub environment API unavailable:** verify GitHub plan/feature availability for private repositories and environment protection.
- **Azure OIDC login failure:** verify app client ID, federated credential issuer/audience/subject, GitHub environment name, and tenant/subscription values.
- **ACR push/pull failure:** verify DEV identity has AcrPush, Container App managed identity has AcrPull, and the registry is correct.
- **Terraform state lock:** do not force-unlock without confirming no active run. Preserve lock information and coordinate with the state owner.
- **Terraform plan hash mismatch:** discard old approval, regenerate and review a new plan.
- **Deployment unhealthy:** stop promotion, inspect revision/rollout logs, and roll back to the last known-good digest.
- **Audit/history unavailable:** stop production promotion if durable history is required by policy.

## 7. Incident and recovery

Preserve plan files, hashes, GitHub run IDs, Azure activity log correlation IDs, deployment digest, and audit records. Rotate GitHub App private keys, HMAC approval secret, and API bearer token after suspected exposure. Restore Terraform state only from approved backups and validate the state lineage before applying.
