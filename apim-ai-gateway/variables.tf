# =============================================================================
# APIM AI GATEWAY — variables.tf
# =============================================================================

variable "prefix" {
  description = "Prefix zasobów (np. 'platform'). Używany w nazwach: apim-platform-dev"
  type        = string
  default     = "platform"

  validation {
    condition     = length(var.prefix) >= 2 && length(var.prefix) <= 10
    error_message = "Prefix musi mieć od 2 do 10 znaków."
  }
}

variable "environment" {
  description = "Środowisko: dev | staging | prod"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Środowisko musi być: dev, staging lub prod."
  }
}

variable "location" {
  description = "Region Azure"
  type        = string
  default     = "swedencentral"
}

variable "resource_group_name" {
  description = "Nazwa Resource Group"
  type        = string
  default     = "rg-apim-ai-gateway-dev"
}

variable "publisher_name" {
  description = "Nazwa publishera APIM (wymagane przez Azure)"
  type        = string
  default     = "Platform Engineering"
}

variable "publisher_email" {
  description = "Email publishera APIM (wymagane przez Azure)"
  type        = string
  default     = "platform@example.com"
}

variable "apim_sku" {
  description = <<-EOT
    SKU dla APIM:
    - Developer_1    : ~$50/mies, brak SLA — do nauki/dev
    - BasicV2_1      : ~$150/mies, SLA 99.95% — do testów
    - StandardV2_1   : ~$300/mies, SLA 99.95% — produkcja
    - Premium_1      : ~$3000/mies, multi-region, VNet — enterprise
  EOT
  type        = string
  default     = "Developer_1"

  validation {
    condition     = can(regex("^(Developer|Consumption|Basic|BasicV2|Standard|StandardV2|Premium)_[0-9]+$", var.apim_sku))
    error_message = "Nieprawidłowy format SKU. Przykład: Developer_1, StandardV2_1"
  }
}

variable "chat_model_deployment_name" {
  description = "Nazwa deploymentu modelu chat w Azure OpenAI"
  type        = string
  default     = "gpt-4o-mini"
}

variable "embeddings_model_deployment_name" {
  description = "Nazwa deploymentu modelu embeddings (używanego przez semantic cache)"
  type        = string
  default     = "text-embedding-3-small"
}

variable "openai_tpm_capacity" {
  description = "Capacity dla Azure OpenAI w tysiącach TPM (10 = 10K TPM)"
  type        = number
  default     = 10

  validation {
    condition     = var.openai_tpm_capacity >= 1 && var.openai_tpm_capacity <= 500
    error_message = "Capacity musi być między 1 a 500 (tysiące TPM)."
  }
}

variable "openai_api_version" {
  description = "Wersja API Azure OpenAI"
  type        = string
  default     = "2024-10-21"
}

variable "tags" {
  description = "Dodatkowe tagi dla zasobów"
  type        = map(string)
  default     = {}
}
