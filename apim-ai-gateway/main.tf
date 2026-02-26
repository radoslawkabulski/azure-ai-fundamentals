# =============================================================================
# APIM AI GATEWAY — main.tf
# Tworzy: Resource Group, Azure OpenAI, APIM z Managed Identity,
#         Backend OpenAI, API Chat Completions, Produkty z tiered TPM limitami,
#         Subskrypcje per tier, Polityki AI Gateway.
# =============================================================================

# --- Resource Group -----------------------------------------------------------

resource "azurerm_resource_group" "rg" {
  name     = var.resource_group_name
  location = var.location

  tags = local.common_tags
}

# --- Azure OpenAI (Primary) --------------------------------------------------

resource "azurerm_cognitive_account" "openai" {
  name                  = "oai-${var.prefix}-${var.environment}"
  location              = var.location
  resource_group_name   = azurerm_resource_group.rg.name
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = "oai-${var.prefix}-${var.environment}"

  # Wymagane dla managed identity auth z APIM
  identity {
    type = "SystemAssigned"
  }

  tags = local.common_tags
}

# --- Model: GPT-4o-mini (chat completions) -----------------------------------

resource "azurerm_cognitive_deployment" "gpt4o_mini" {
  name                 = var.chat_model_deployment_name
  cognitive_account_id = azurerm_cognitive_account.openai.id

  model {
    format  = "OpenAI"
    name    = "gpt-4o-mini"
    version = "2024-07-18"
  }

  scale {
    type     = "Standard"
    capacity = var.openai_tpm_capacity # TPM w tysiącach (10 = 10K TPM)
  }
}

# --- Model: text-embedding-3-small (do semantic cache) -----------------------

resource "azurerm_cognitive_deployment" "embeddings" {
  name                 = var.embeddings_model_deployment_name
  cognitive_account_id = azurerm_cognitive_account.openai.id

  model {
    format  = "OpenAI"
    name    = "text-embedding-3-small"
    version = "1"
  }

  scale {
    type     = "Standard"
    capacity = 10
  }
}

# --- API Management ----------------------------------------------------------

resource "azurerm_api_management" "apim" {
  name                = "apim-${var.prefix}-${var.environment}"
  location            = var.location
  resource_group_name = azurerm_resource_group.rg.name
  publisher_name      = var.publisher_name
  publisher_email     = var.publisher_email

  # Developer: nieprodukcyjny, tańszy, ~$50/mies (brak SLA)
  # Standard/Premium: produkcja (SLA 99.95%)
  sku_name = var.apim_sku

  # SystemAssigned MI — APIM będzie tym uwierzytelniać się do OpenAI
  # Żadnych kluczy API w kodzie ani zmiennych
  identity {
    type = "SystemAssigned"
  }

  tags = local.common_tags
}

# --- Role Assignment: APIM MI → Azure OpenAI ---------------------------------
# Daje APIM uprawnienia do wywołania OpenAI przez Managed Identity.
# Bez tego polityka authentication-managed-identity nie zadziała.

resource "azurerm_role_assignment" "apim_openai_user" {
  scope                = azurerm_cognitive_account.openai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_api_management.apim.identity[0].principal_id
}

# --- Application Insights (logi tokenów) ------------------------------------

resource "azurerm_log_analytics_workspace" "law" {
  name                = "law-${var.prefix}-${var.environment}"
  location            = var.location
  resource_group_name = azurerm_resource_group.rg.name
  sku                 = "PerGB2018"
  retention_in_days   = 30

  tags = local.common_tags
}

resource "azurerm_application_insights" "appinsights" {
  name                = "ai-${var.prefix}-${var.environment}"
  location            = var.location
  resource_group_name = azurerm_resource_group.rg.name
  workspace_id        = azurerm_log_analytics_workspace.law.id
  application_type    = "web"

  tags = local.common_tags
}

# Podłącz Application Insights do APIM (wymagane dla llm-emit-token-metric)
resource "azurerm_api_management_logger" "appinsights" {
  name                = "appinsights-logger"
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name

  application_insights {
    instrumentation_key = azurerm_application_insights.appinsights.instrumentation_key
  }
}

# --- APIM Backend: Azure OpenAI Chat -----------------------------------------
# Backend wskazuje na endpoint OpenAI.
# Managed Identity auth jest konfigurowana w polityce API, nie tutaj.

resource "azurerm_api_management_backend" "openai_chat" {
  name                = "openai-chat-backend"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  protocol            = "http"
  url                 = "${azurerm_cognitive_account.openai.endpoint}openai"

  description = "Azure OpenAI Chat Completions backend"
}

# --- APIM Backend: Embeddings (dla semantic cache) ---------------------------

resource "azurerm_api_management_backend" "openai_embeddings" {
  name                = "openai-embeddings-backend"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  protocol            = "http"
  url                 = "${azurerm_cognitive_account.openai.endpoint}openai/deployments/${var.embeddings_model_deployment_name}"

  description = "Azure OpenAI Embeddings backend — used by semantic cache policy"
}

# --- Named Values (konfiguracja w APIM) --------------------------------------
# Named Values to zmienne APIM — można je używać w politykach.

resource "azurerm_api_management_named_value" "openai_endpoint" {
  name                = "openai-endpoint"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  display_name        = "OpenAI Endpoint"
  value               = azurerm_cognitive_account.openai.endpoint
  secret              = false
}

resource "azurerm_api_management_named_value" "chat_deployment" {
  name                = "chat-deployment-name"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  display_name        = "Chat Model Deployment Name"
  value               = var.chat_model_deployment_name
  secret              = false
}

resource "azurerm_api_management_named_value" "embeddings_backend_id" {
  name                = "embeddings-backend-id"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  display_name        = "Embeddings Backend ID"
  value               = azurerm_api_management_backend.openai_embeddings.name
  secret              = false
}

# --- Produkty APIM (tiery subskrypcji) ---------------------------------------
# Każdy produkt = inny TPM limit.
# Aplikacja dostaje klucz subskrypcji z odpowiedniego produktu.

resource "azurerm_api_management_product" "ai_enterprise" {
  product_id            = "ai-enterprise"
  api_management_name   = azurerm_api_management.apim.name
  resource_group_name   = azurerm_resource_group.rg.name
  display_name          = "AI Enterprise"
  description           = "50 000 TPM — dla krytycznych workloadów produkcyjnych"
  subscription_required = true
  approval_required     = false
  published             = true
}

resource "azurerm_api_management_product" "ai_premium" {
  product_id            = "ai-premium"
  api_management_name   = azurerm_api_management.apim.name
  resource_group_name   = azurerm_resource_group.rg.name
  display_name          = "AI Premium"
  description           = "10 000 TPM — dla aplikacji produkcyjnych"
  subscription_required = true
  approval_required     = false
  published             = true
}

resource "azurerm_api_management_product" "ai_standard" {
  product_id            = "ai-standard"
  api_management_name   = azurerm_api_management.apim.name
  resource_group_name   = azurerm_resource_group.rg.name
  display_name          = "AI Standard"
  description           = "3 000 TPM — dla standardowych aplikacji"
  subscription_required = true
  approval_required     = false
  published             = true
}

resource "azurerm_api_management_product" "ai_dev" {
  product_id            = "ai-dev"
  api_management_name   = azurerm_api_management.apim.name
  resource_group_name   = azurerm_resource_group.rg.name
  display_name          = "AI Dev"
  description           = "500 TPM — dla środowisk developerskich"
  subscription_required = true
  approval_required     = false
  published             = true
}

# --- Subskrypcje per tier (gotowe klucze do testów) --------------------------

resource "azurerm_api_management_subscription" "enterprise_sub" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_enterprise.id
  display_name        = "Enterprise Test Subscription"
  state               = "active"
}

resource "azurerm_api_management_subscription" "standard_sub" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_standard.id
  display_name        = "Standard Test Subscription"
  state               = "active"
}

resource "azurerm_api_management_subscription" "dev_sub" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_dev.id
  display_name        = "Dev Test Subscription"
  state               = "active"
}

# --- API: Azure OpenAI Chat Completions --------------------------------------

resource "azurerm_api_management_api" "openai_chat" {
  name                = "azure-openai-chat"
  resource_group_name = azurerm_resource_group.rg.name
  api_management_name = azurerm_api_management.apim.name
  revision            = "1"
  display_name        = "Azure OpenAI Chat Completions"
  path                = "openai"
  protocols           = ["https"]
  subscription_required = true

  # Importuje OpenAPI spec bezpośrednio z pliku
  # Spec definiuje operację POST /deployments/{deployment-id}/chat/completions
  import {
    content_format = "openapi+json"
    content_value  = file("${path.module}/openai-spec.json")
  }
}

# Podłącz API do wszystkich produktów
resource "azurerm_api_management_product_api" "enterprise_api" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_enterprise.id
  api_name            = azurerm_api_management_api.openai_chat.name
}

resource "azurerm_api_management_product_api" "premium_api" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_premium.id
  api_name            = azurerm_api_management_api.openai_chat.name
}

resource "azurerm_api_management_product_api" "standard_api" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_standard.id
  api_name            = azurerm_api_management_api.openai_chat.name
}

resource "azurerm_api_management_product_api" "dev_api" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_dev.id
  api_name            = azurerm_api_management_api.openai_chat.name
}

# --- Polityka API: Enterprise (50K TPM + pełne metryki) ----------------------
# Polityki są definiowane w osobnych plikach XML w katalogu policies/
# i wczytywane przez templatefile() z podstawionymi zmiennymi.

resource "azurerm_api_management_api_policy" "openai_chat_policy" {
  api_name            = azurerm_api_management_api.openai_chat.name
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name

  xml_content = templatefile("${path.module}/policies/api_policy.xml", {
    openai_backend_id    = azurerm_api_management_backend.openai_chat.name
    embeddings_backend_id = azurerm_api_management_backend.openai_embeddings.name
    deployment_name      = var.chat_model_deployment_name
    api_version          = var.openai_api_version
    environment          = var.environment
  })

  depends_on = [
    azurerm_api_management_backend.openai_chat,
    azurerm_api_management_backend.openai_embeddings,
    azurerm_role_assignment.apim_openai_user,
    azurerm_api_management_logger.appinsights,
  ]
}

# --- Diagnostics: loguj requesty do App Insights ------------------------------

resource "azurerm_api_management_api_diagnostic" "openai_diag" {
  identifier               = "applicationinsights"
  resource_group_name      = azurerm_resource_group.rg.name
  api_management_name      = azurerm_api_management.apim.name
  api_name                 = azurerm_api_management_api.openai_chat.name
  api_management_logger_id = azurerm_api_management_logger.appinsights.id

  sampling_percentage       = 100.0
  always_log_errors         = true
  log_client_ip             = true
  verbosity                 = "information"
  http_correlation_protocol = "W3C"

  frontend_request {
    headers_to_log = ["x-team-id", "x-app-id", "x-user-id", "x-correlation-id"]
    body_bytes     = 0 # Nie loguj body requestu (privacy)
  }

  frontend_response {
    headers_to_log = [
      "x-ratelimit-remaining-tokens",
      "x-tokens-consumed",
      "x-cache-status",
      "x-request-id",
    ]
    body_bytes = 0
  }
}
