# =============================================================================
# APIM AI GATEWAY — locals.tf
# =============================================================================

locals {
  common_tags = merge(
    {
      environment    = var.environment
      project        = "apim-ai-gateway"
      managed-by     = "terraform"
      created-by     = "platform-engineering"
    },
    var.tags
  )
}
