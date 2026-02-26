# =============================================================================
# APIM AI GATEWAY — terraform.tfvars
# Domyślne wartości dla środowiska dev.
# SKOPIUJ do terraform.tfvars i wypełnij swoimi wartościami.
# NIE commituj tego pliku z rzeczywistymi wartościami do repozytorium!
# =============================================================================

prefix              = "platform"
environment         = "dev"
location            = "swedencentral"
resource_group_name = "rg-apim-ai-gateway-dev"
publisher_name      = "Platform Engineering"
publisher_email     = "platform@example.com"   # ZMIEŃ na swój email

# Developer_1 — do nauki, ~$50/mies, ~30-40 min deployment
# BasicV2_1   — do testów, ~$150/mies, ~10 min deployment
apim_sku = "Developer_1"

# Modele
chat_model_deployment_name       = "gpt-4o-mini"
embeddings_model_deployment_name = "text-embedding-3-small"

# Capacity: 10 = 10 000 TPM dla całego OpenAI zasobu
# APIM polityki dalej limitują per subskrypcja
openai_tpm_capacity = 10

openai_api_version = "2024-10-21"

tags = {
  team       = "platform-engineering"
  cost-center = "CC-001"
}
