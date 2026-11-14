#!/usr/bin/env bash
set -euo pipefail
: "${STATE_RESOURCE_GROUP:?Set STATE_RESOURCE_GROUP}"
: "${STATE_STORAGE_ACCOUNT:?Set globally unique STATE_STORAGE_ACCOUNT}"
: "${AZURE_LOCATION:=westus2}"
az group create --name "$STATE_RESOURCE_GROUP" --location "$AZURE_LOCATION" --output none
az storage account create --name "$STATE_STORAGE_ACCOUNT" --resource-group "$STATE_RESOURCE_GROUP" \
  --location "$AZURE_LOCATION" --sku Standard_GRS --kind StorageV2 --min-tls-version TLS1_2 \
  --allow-blob-public-access false --allow-shared-key-access false --https-only true --output none
az storage container create --name tfstate --account-name "$STATE_STORAGE_ACCOUNT" \
  --auth-mode login --output none
printf 'Terraform state backend bootstrapped. Assign Storage Blob Data Contributor to each CI identity at container scope.\n'
