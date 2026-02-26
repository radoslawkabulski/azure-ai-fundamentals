# =============================================================================
# APIM AI GATEWAY — providers.tf
# =============================================================================

terraform {
  required_version = ">= 1.5"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # Opcjonalnie: backend zdalny (odkomentuj dla zespołowej pracy)
  # backend "azurerm" {
  #   resource_group_name  = "rg-terraform-state"
  #   storage_account_name = "sttfstate<unikalna-nazwa>"
  #   container_name       = "tfstate"
  #   key                  = "apim-ai-gateway/terraform.tfstate"
  # }
}

provider "azurerm" {
  features {
    resource_group {
      # Zapobiega przypadkowemu zniszczeniu RG z zasobami
      prevent_deletion_if_contains_resources = true
    }
    api_management {
      # Trwałe usunięcie APIM przy destroy (bez soft-delete)
      purge_soft_delete_on_destroy = true
      recover_soft_deleted         = false
    }
  }

  # Autentykacja: az login wystarczy dla dev
  # W CI/CD: użyj ARM_CLIENT_ID, ARM_CLIENT_SECRET, ARM_TENANT_ID, ARM_SUBSCRIPTION_ID
}
