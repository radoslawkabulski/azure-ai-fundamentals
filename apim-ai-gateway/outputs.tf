# =============================================================================
# APIM AI GATEWAY — outputs.tf
# =============================================================================

output "resource_group_name" {
  description = "Nazwa Resource Group"
  value       = azurerm_resource_group.rg.name
}

output "apim_name" {
  description = "Nazwa instancji APIM"
  value       = azurerm_api_management.apim.name
}

output "apim_gateway_url" {
  description = "URL gateway APIM — baza dla requestów API"
  value       = azurerm_api_management.apim.gateway_url
}

output "apim_portal_url" {
  description = "URL portalu developerskiego APIM"
  value       = azurerm_api_management.apim.developer_portal_url
}

output "apim_management_api_url" {
  description = "URL Management API APIM"
  value       = azurerm_api_management.apim.management_api_url
}

output "openai_endpoint" {
  description = "Endpoint Azure OpenAI"
  value       = azurerm_cognitive_account.openai.endpoint
}

output "openai_name" {
  description = "Nazwa zasobu Azure OpenAI"
  value       = azurerm_cognitive_account.openai.name
}

output "chat_completions_url" {
  description = "Pełny URL do Chat Completions przez APIM Gateway"
  value       = "${azurerm_api_management.apim.gateway_url}/openai/deployments/${var.chat_model_deployment_name}/chat/completions?api-version=${var.openai_api_version}"
}

output "application_insights_connection_string" {
  description = "Connection string Application Insights (do konfiguracji SDK)"
  value       = azurerm_application_insights.appinsights.connection_string
  sensitive   = true
}

output "application_insights_instrumentation_key" {
  description = "Instrumentation Key Application Insights"
  value       = azurerm_application_insights.appinsights.instrumentation_key
  sensitive   = true
}

# Klucze subskrypcji (sensitive — trzymaj bezpiecznie!)
output "subscription_key_enterprise" {
  description = "Klucz subskrypcji Enterprise (50K TPM)"
  value       = azurerm_api_management_subscription.enterprise_sub.primary_key
  sensitive   = true
}

output "subscription_key_standard" {
  description = "Klucz subskrypcji Standard (3K TPM)"
  value       = azurerm_api_management_subscription.standard_sub.primary_key
  sensitive   = true
}

output "subscription_key_dev" {
  description = "Klucz subskrypcji Dev (500 TPM)"
  value       = azurerm_api_management_subscription.dev_sub.primary_key
  sensitive   = true
}

output "apim_managed_identity_principal_id" {
  description = "Principal ID Managed Identity APIM — do dodatkowych role assignments"
  value       = azurerm_api_management.apim.identity[0].principal_id
}

output "log_analytics_workspace_id" {
  description = "ID Log Analytics Workspace"
  value       = azurerm_log_analytics_workspace.law.id
}
