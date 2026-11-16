# Azure bootstrap checklist

## Prerequisites

- Azure CLI installed and logged in as a one-time bootstrap operator.
- Four runtime Entra applications/service principals and four separate Terraform applications/service principals exist.
- The operator can create resource groups, federated credentials, and scoped role assignments. Use a time-bound bootstrap operator with `Resource Group Contributor` at subscription scope, `Role Based Access Control Administrator` at the required scopes, and `Application Administrator` (or app ownership) to configure app federated credentials. Do not grant those roles to runtime identities.
- Terraform state storage is bootstrapped separately.
- GitHub repository and four GitHub environments already exist.
- The shared ACR login server name is selected in config before bootstrap; the registry itself is created by DEV Terraform.

## OIDC subject map

Both the runtime identity and Terraform identity for an environment trust the same GitHub environment subject, but they are separate Entra applications:

| Environment | GitHub OIDC subject |
|---|---|
| DEV | `repo:ORG/REPO:environment:dev` |
| QA | `repo:ORG/REPO:environment:qa` |
| STAGING | `repo:ORG/REPO:environment:staging` |
| PRODUCTION | `repo:ORG/REPO:environment:production` |

Issuer: `https://token.actions.githubusercontent.com`

Audience: `api://AzureADTokenExchange`

## Bootstrap sequence

1. `bootstrap-azure` pre-creates the four resource groups, creates runtime and Terraform federated credentials, assigns the runtime target role, and grants each Terraform identity Contributor + Role Based Access Control Administrator at its own resource-group scope.
2. Apply DEV Terraform to create the shared Premium ACR and DEV application resources.
3. Run `bootstrap-acr`: DEV runtime identity receives AcrPush; QA/STAGING/PRODUCTION Terraform identities receive Reader and Role Based Access Control Administrator on the shared ACR so they can create their own app identities' AcrPull assignments.
4. Apply QA, STAGING, and PRODUCTION Terraform using separate state keys and environment identities.
5. Grant each Terraform identity Storage Blob Data Contributor on its environment state container. Keep state permissions separate from runtime permissions.

## Role assignments

Runtime role by target:

- Container Apps: `Container Apps Contributor` at the environment resource group.
- App Service: `Website Contributor` at the environment resource group.
- AKS: `Azure Kubernetes Service Cluster User Role` and `Azure Kubernetes Service RBAC Writer` at the configured cluster resource ID.
- Azure ML: `AzureML Data Scientist` at the environment resource group.

Terraform identity per environment:

- `Contributor` at its environment resource group.
- `Role Based Access Control Administrator` at its environment resource group, required to assign the Container App system identity ACR Pull and Key Vault Secrets User roles.
- `Reader` + `Role Based Access Control Administrator` on the shared ACR for QA/STAGING/PRODUCTION Terraform identities.
- `Storage Blob Data Contributor` at its own Terraform state container (operator-assigned as a separate step).

DEV runtime identity:

- Runtime target role at DEV resource group (or AKS cluster scope for AKS).
- `AcrPush` at the shared ACR scope.

The Container Apps Terraform baseline assigns `AcrPull` and Key Vault Secrets User to the app's system identity.

These are starting roles, not universal least-privilege proof. Validate the required Azure control-plane and data-plane permissions in a test subscription. For high-assurance environments, use custom roles scoped to individual resources and separate Terraform identities per workspace.

## Validation

After bootstrap, inspect:

```bash
az ad app federated-credential list --id RUNTIME_APP_OBJECT_ID
az ad app federated-credential list --id TERRAFORM_APP_OBJECT_ID
az role assignment list --assignee-object-id RUNTIME_SERVICE_PRINCIPAL_ID --all --output table
az role assignment list --assignee-object-id TERRAFORM_SERVICE_PRINCIPAL_ID --all --output table
az account show --output table
```

Confirm no runtime identity has subscription-wide Owner/Contributor. Confirm each OIDC subject matches the GitHub environment name exactly and each Terraform state container has only its environment's identity.
