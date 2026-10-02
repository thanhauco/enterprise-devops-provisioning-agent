variable "resource_group_name" { type = string }
variable "location" { type = string }
variable "acr_name" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{5,50}$", var.acr_name))
    error_message = "ACR name must be 5-50 lowercase alphanumeric characters."
  }
}
variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "qa", "staging", "production"], var.environment)
    error_message = "Unsupported environment."
  }
}

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags = {
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "azurerm_container_registry" "this" {
  name                = var.acr_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  sku                 = "Basic"
  admin_enabled       = false
  tags                = azurerm_resource_group.this.tags
}

output "resource_group_name" { value = azurerm_resource_group.this.name }
output "acr_login_server" { value = azurerm_container_registry.this.login_server }
