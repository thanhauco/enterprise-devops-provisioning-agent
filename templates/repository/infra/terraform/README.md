# Terraform bootstrap

Run from a secured operator workstation or approved infrastructure pipeline:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
# Apply only after environment-specific approval:
terraform apply tfplan
```

This starter creates a resource group and ACR. It intentionally does not create Entra identities, federated credentials, role assignments, network rules, private endpoints, or runtime compute. Add these through reviewed modules that comply with your landing-zone policy. Use remote state with locking and encryption; never commit state files.
