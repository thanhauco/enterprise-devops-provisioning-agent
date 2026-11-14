variable "resource_group_name" {
  type = string
}

variable "acr_name" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{5,50}$", var.acr_name))
    error_message = "ACR name must be 5-50 lowercase alphanumeric characters."
  }
}

variable "create_acr" {
  type    = bool
  default = true
}

variable "acr_resource_group_name" {
  type    = string
  default = ""
}

variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "qa", "staging", "production"], var.environment)
    error_message = "Unsupported environment."
  }
}

variable "container_app_name" {
  type = string
}

variable "ingress_external_enabled" {
  type    = bool
  default = false
}

variable "container_image" {
  type    = string
  default = "mcr.microsoft.com/azuredocs/containerapps-helloworld:latest"
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "tenant_id" {
  type = string
}

variable "subscription_id" {
  type = string
}

variable "client_id" {
  type    = string
  default = null
}

variable "use_oidc" {
  type    = bool
  default = false
}

variable "key_vault_name" {
  type = string
}

data "azurerm_resource_group" "this" {
  name = var.resource_group_name
}

resource "azurerm_container_registry" "this" {
  count               = var.create_acr ? 1 : 0
  name                = var.acr_name
  resource_group_name = data.azurerm_resource_group.this.name
  location            = data.azurerm_resource_group.this.location
  sku                 = "Premium"
  admin_enabled       = false
  tags                = data.azurerm_resource_group.this.tags
}

data "azurerm_container_registry" "existing" {
  count               = var.create_acr ? 0 : 1
  name                = var.acr_name
  resource_group_name = var.acr_resource_group_name
}

locals {
  acr_id           = var.create_acr ? azurerm_container_registry.this[0].id : data.azurerm_container_registry.existing[0].id
  acr_login_server = var.create_acr ? azurerm_container_registry.this[0].login_server : data.azurerm_container_registry.existing[0].login_server
}

resource "azurerm_log_analytics_workspace" "this" {
  name                = "law-${var.container_app_name}"
  location            = data.azurerm_resource_group.this.location
  resource_group_name = data.azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  tags                = data.azurerm_resource_group.this.tags
}

resource "azurerm_application_insights" "this" {
  name                = "appi-${var.container_app_name}"
  location            = data.azurerm_resource_group.this.location
  resource_group_name = data.azurerm_resource_group.this.name
  workspace_id        = azurerm_log_analytics_workspace.this.id
  application_type    = "web"
  tags                = data.azurerm_resource_group.this.tags
}

resource "azurerm_container_app_environment" "this" {
  name                       = "cae-${var.container_app_name}"
  location                   = data.azurerm_resource_group.this.location
  resource_group_name        = data.azurerm_resource_group.this.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id
  tags                       = data.azurerm_resource_group.this.tags
}

resource "azurerm_key_vault" "this" {
  name                       = var.key_vault_name
  location                   = data.azurerm_resource_group.this.location
  resource_group_name        = data.azurerm_resource_group.this.name
  tenant_id                  = var.tenant_id
  sku_name                   = "standard"
  enable_rbac_authorization  = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 90
  tags                       = data.azurerm_resource_group.this.tags
}

resource "azurerm_container_app" "this" {
  name                         = var.container_app_name
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = data.azurerm_resource_group.this.name
  revision_mode                = "Single"

  identity {
    type = "SystemAssigned"
  }

  registry {
    server   = local.acr_login_server
    identity = "system"
  }

  ingress {
    external_enabled = var.ingress_external_enabled
    target_port      = 8000

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    min_replicas = var.environment == "production" ? 2 : 0
    max_replicas = var.environment == "production" ? 10 : 3

    container {
      name   = "api"
      image  = var.container_image
      cpu    = var.environment == "production" ? 1.0 : 0.5
      memory = var.environment == "production" ? "2Gi" : "1Gi"

      env {
        name  = "APP_ENV"
        value = var.environment
      }

      env {
        name        = "APPLICATIONINSIGHTS_CONNECTION_STRING"
        secret_name = "appinsights-connection"
      }
    }
  }

  secret {
    name  = "appinsights-connection"
    value = azurerm_application_insights.this.connection_string
  }

  tags = data.azurerm_resource_group.this.tags
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = local.acr_id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_container_app.this.identity[0].principal_id
}

resource "azurerm_role_assignment" "key_vault_secrets_user" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_container_app.this.identity[0].principal_id
}

output "resource_group_name" {
  value = data.azurerm_resource_group.this.name
}

output "acr_login_server" {
  value = local.acr_login_server
}

output "container_app_fqdn" {
  value = azurerm_container_app.this.ingress[0].fqdn
}

output "key_vault_id" {
  value = azurerm_key_vault.this.id
}

output "application_insights_connection_string" {
  value     = azurerm_application_insights.this.connection_string
  sensitive = true
}
