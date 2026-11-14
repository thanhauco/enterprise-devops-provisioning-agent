# Azure Container Apps infrastructure

This Terraform root provisions resources inside a resource group pre-created by `devops-agent bootstrap-azure`: Container Apps environment/app, Log Analytics, Application Insights, Key Vault, system-assigned app identity, and ACR Pull / Key Vault Secrets User role assignments.

## Shared ACR model

Create the Premium ACR once in the DEV/platform state with `create_acr=true`. After DEV Terraform succeeds, run `devops-agent bootstrap-acr` to grant the DEV builder identity AcrPush and the non-DEV Terraform identities the ACR permissions needed for their app identity role assignments. For QA, STAGING, and PRODUCTION, set `create_acr=false` and set `acr_resource_group_name` to the resource group containing that central ACR. Each environment uses a distinct backend state key and unique Container App / Key Vault names.

## Backend

The root declares an `azurerm` backend. Copy `backend.hcl.example`, configure the storage account and a unique environment state key, then run:

```bash
terraform fmt -check -recursive
terraform init -backend-config=backend.hcl
terraform validate
terraform plan -var-file=terraform.tfvars -out=tfplan
terraform show tfplan
```

Use the agent's saved-plan apply command after approval; do not apply an unreviewed plan directly. The backend uses Azure AD authentication (`use_azuread_auth=true`). The Terraform execution identity needs Storage Blob Data Contributor on its environment state container.

## Authentication

For an operator workstation, set the configured subscription/tenant and use Azure CLI authentication (`use_oidc=false`). For GitHub Actions, use the separate environment Terraform app client ID, set `use_oidc=true`, and use the GitHub OIDC token environment variables. Do not use the runtime deployment identity for Terraform.

## Network posture

Ingress is private by default (`ingress_external_enabled=false`). For public access, set it true only behind the organization's approved Front Door/WAF/ingress pattern. For private ingress, run health checks from a runner with network connectivity to the Container Apps environment and set the environment-specific `HEALTH_CHECK_URL`.

The sample does not create VNet integration, private endpoints, private DNS, NAT, firewall rules, or a private ACR endpoint. Add those according to the Azure landing zone before production.
