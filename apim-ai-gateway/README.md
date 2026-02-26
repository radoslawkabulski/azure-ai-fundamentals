# APIM AI Gateway — Terraform

Terraform do postawienia Azure API Management jako AI Gateway nad Azure OpenAI. Obejmuje tiered token rate limiting, token metrics do Application Insights i strukturę polityk AI Gateway.

## Co zostaje stworzone

```
Azure Resource Group
├── Azure OpenAI (S0)
│   ├── Deployment: gpt-4o-mini
│   └── Deployment: text-embedding-3-small (semantic cache)
├── API Management (Developer_1 domyślnie)
│   ├── SystemAssigned Managed Identity → role: Cognitive Services OpenAI User
│   ├── Backend: openai-chat-backend
│   ├── Backend: openai-embeddings-backend
│   ├── API: Azure OpenAI Chat Completions (/openai/...)
│   ├── Polityka AI Gateway (token limit + metrics + cache lookup/store)
│   ├── Produkty (4 tiery TPM):
│   │   ├── ai-enterprise  → 50 000 TPM
│   │   ├── ai-premium     → 10 000 TPM
│   │   ├── ai-standard    →  3 000 TPM
│   │   └── ai-dev         →    500 TPM
│   └── Subskrypcje testowe (enterprise / standard / dev)
├── Log Analytics Workspace
├── Application Insights
└── APIM Diagnostics → App Insights (logi tokenów)
```

## Wymagania

| Narzędzie | Minimalna wersja |
|---|---|
| Terraform | >= 1.5 |
| Azure CLI | >= 2.50 |
| Azure subscription | z uprawnieniami Contributor |

```bash
# Sprawdź wersje
terraform version
az version
```

## Szybki start

### 1. Zaloguj się do Azure

```bash
az login
az account show                          # sprawdź aktywną subskrypcję
az account set --subscription "<ID>"     # zmień jeśli potrzeba
```

### 2. Sklonuj/przejdź do katalogu projektu

```bash
cd day06-apim-ai-gateway
```

### 3. Skonfiguruj zmienne

```bash
cp terraform.tfvars terraform.tfvars.local   # opcjonalnie, nie commituj .local
```

Edytuj `terraform.tfvars` — zmień co najmniej:

```hcl
publisher_email = "twoj@email.com"    # WYMAGANE przez Azure
prefix          = "platform"          # prefix nazw zasobów
environment     = "dev"
```

### 4. Inicjalizuj Terraform

```bash
terraform init
```

### 5. Zaplanuj deployment

```bash
terraform plan -out=tfplan
```

Sprawdź output — zweryfikuj jakie zasoby zostaną stworzone. APIM w Developer tier zajmuje **30–40 minut**.

### 6. Zastosuj

```bash
terraform apply tfplan
```

Możesz też pominąć `-out` i potwierdzić interaktywnie:

```bash
terraform apply
# wpisz: yes
```

### 7. Pobierz outputy

```bash
# Pokaż wszystkie outputy (bez sensitive)
terraform output

# Pobierz URL gateway
terraform output apim_gateway_url

# Pobierz klucze subskrypcji (sensitive)
terraform output -raw subscription_key_dev
terraform output -raw subscription_key_standard
terraform output -raw subscription_key_enterprise

# Zbuduj URL do testów
terraform output chat_completions_url
```

---

## Testowanie gateway

### Curl — szybki test

```bash
GATEWAY_URL=$(terraform output -raw apim_gateway_url)
DEPLOYMENT=$(terraform output -raw chat_completions_url | grep -o 'deployments/[^/]*' | cut -d/ -f2)
API_VERSION="2024-10-21"
SUB_KEY=$(terraform output -raw subscription_key_dev)

curl -s -X POST \
  "${GATEWAY_URL}/openai/deployments/${DEPLOYMENT}/chat/completions?api-version=${API_VERSION}" \
  -H "Content-Type: application/json" \
  -H "Ocp-Apim-Subscription-Key: ${SUB_KEY}" \
  -H "x-team-id: platform-engineering" \
  -H "x-app-id: test-script" \
  -H "x-user-id: developer" \
  -d '{
    "messages": [{"role": "user", "content": "Czym jest Azure APIM? Odpowiedz w 1 zdaniu."}],
    "max_tokens": 100
  }' | python3 -m json.tool
```

### Sprawdź nagłówki odpowiedzi (diagnostyczne)

```bash
curl -s -I -X POST \
  "${GATEWAY_URL}/openai/deployments/${DEPLOYMENT}/chat/completions?api-version=${API_VERSION}" \
  -H "Ocp-Apim-Subscription-Key: ${SUB_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"test"}],"max_tokens":10}'
```

Szukaj w odpowiedzi:
- `x-ratelimit-remaining-tokens` — ile tokenów pozostało w oknie
- `x-tokens-consumed` — ile tokenów zużył ten request
- `x-tier` — jaki tier wykrył gateway (dev/standard/enterprise)
- `x-request-id` — ID do korelacji w logach
- `x-cache-status` — HIT lub MISS (po włączeniu Redis)

### Python — test z `16_test_gateway.py`

```bash
# Ustaw zmienne przed uruchomieniem skryptu
export APIM_ENDPOINT=$(terraform output -raw apim_gateway_url)
export APIM_SUB_KEY=$(terraform output -raw subscription_key_dev)

python 16_test_gateway.py
```

---

## Zarządzanie po deployment

### Zaktualizuj politykę bez pełnego apply

Zmień plik `policies/api_policy.xml`, następnie:

```bash
# Zastosuj tylko zmiany w polityce (szybsze niż pełny apply)
terraform apply -target=azurerm_api_management_api_policy.openai_chat_policy
```

### Zmień TPM limit w polityce

Limity TPM per tier są zakodowane bezpośrednio w `policies/api_policy.xml` (blok `tpmLimit`). Zmień wartości i zastosuj jak wyżej.

### Dodaj nową subskrypcję dla aplikacji

```bash
# Przez CLI
az apim subscriptions create \
  --resource-group $(terraform output -raw resource_group_name) \
  --service-name $(terraform output -raw apim_name) \
  --display-name "Moja Aplikacja" \
  --scope "/products/ai-standard"
```

Lub dodaj do `main.tf`:

```hcl
resource "azurerm_api_management_subscription" "my_app" {
  api_management_name = azurerm_api_management.apim.name
  resource_group_name = azurerm_resource_group.rg.name
  product_id          = azurerm_api_management_product.ai_standard.id
  display_name        = "Moja Aplikacja"
  state               = "active"
}
```

### Sprawdź logi tokenów w App Insights

```bash
APP_INSIGHTS_ID=$(terraform output -raw log_analytics_workspace_id)

# KQL — zużycie tokenów per team (ostatnie 7 dni)
az monitor log-analytics query \
  --workspace "$APP_INSIGHTS_ID" \
  --analytics-query "
    customMetrics
    | where name == 'ai-gateway'
    | where timestamp > ago(7d)
    | extend team = tostring(customDimensions['team'])
    | summarize TotalTokens = sum(valueSum), Requests = count() by team
    | order by TotalTokens desc
  " \
  --timespan P7D
```

---

## Włączenie Semantic Cache (opcjonalne)

Semantic cache wymaga Azure Managed Redis z RediSearch. Polityka jest już napisana w `api_policy.xml` — po prostu Redis nie jest aktywny dla tieru dev.

### 1. Dodaj Redis do Terraform (odkomentuj w `main.tf`)

```hcl
resource "azurerm_redis_enterprise_cluster" "cache" {
  name                = "redis-${var.prefix}-${var.environment}"
  resource_group_name = azurerm_resource_group.rg.name
  location            = var.location
  sku_name            = "EnterpriseFlash_F300_3"   # min dla RediSearch

  tags = local.common_tags
}

resource "azurerm_redis_enterprise_database" "cache_db" {
  cluster_id    = azurerm_redis_enterprise_cluster.cache.id
  client_protocol = "Encrypted"

  module {
    name = "RediSearch"
  }
}
```

> **Koszt**: Redis Enterprise to ~$700+/mies. Do nauki używaj mock lub pomiń.

### 2. Podłącz do APIM

```bash
az apim apim-cache create \
  --resource-group $(terraform output -raw resource_group_name) \
  --service-name $(terraform output -raw apim_name) \
  --cache-id "default" \
  --connection-string "<redis-connection-string>" \
  --use-from-location "default"
```

### 3. Zmień tier w polityce

Semantic cache działa dla wszystkich tierów `!= dev`. Żeby włączyć dla dev podczas testów, zmień w `api_policy.xml`:

```xml
<!-- Zamiast: -->
<when condition="@(context.Variables.GetValueOrDefault<string>("tokenTier", "dev") != "dev")">

<!-- Na: -->
<when condition="@(true)">
```

---

## Zmiana SKU APIM

| SKU | Koszt/mies | Deployment | Kiedy |
|---|---|---|---|
| `Developer_1` | ~$50 | 30-40 min | Nauka, dev |
| `BasicV2_1` | ~$150 | ~10 min | Testy integracyjne |
| `StandardV2_1` | ~$300 | ~10 min | Produkcja SMB |
| `Premium_1` | ~$3000 | ~45 min | Enterprise, multi-region |

```bash
# Zmień SKU przez zmienną
terraform apply -var="apim_sku=BasicV2_1"
```

> **Uwaga**: Zmiana SKU wymaga redeploymentu APIM (~30 min przestoju).

---

## Destroy — usunięcie zasobów

```bash
# Usuń wszystkie zasoby
terraform destroy

# Lub usuń tylko APIM (zachowaj OpenAI)
terraform destroy -target=azurerm_api_management.apim
```

> **Uwaga**: Azure OpenAI modele wymagają kilku minut na deletion. Jeśli `apply` po `destroy` się nie powiódł z powodu istniejącego zasobu — poczekaj 5 min.

---

## Struktura plików

```
day06-apim-ai-gateway/
├── providers.tf          # Konfiguracja providera azurerm ~> 4.0
├── variables.tf          # Wszystkie zmienne z opisami i walidacją
├── locals.tf             # Tagi i wartości obliczane
├── main.tf               # Główne zasoby (APIM, OpenAI, backends, produkty)
├── outputs.tf            # URLs, klucze, IDs
├── terraform.tfvars      # Twoje wartości (nie commituj kluczy!)
├── openai-spec.json      # OpenAPI spec importowany do APIM
└── policies/
    └── api_policy.xml    # Polityka AI Gateway (templatefile z Terraform)
```

---

## Troubleshooting

**`Error: A resource with the ID already exists`**
APIM ma soft-delete. Jeśli niedawno usunąłeś instancję:
```bash
az apim deletedservice list
az apim deletedservice purge --service-name "apim-platform-dev" --location "swedencentral"
```

**`403 Forbidden` z OpenAI przez APIM**
Role assignment dla Managed Identity może potrzebować do 5 minut. Poczekaj i spróbuj ponownie.

**`Policy evaluation error` w APIM**
Sprawdź logi w APIM Portal → APIs → Trace. Błędy w policy expression są widoczne w trace.

**`429 Too Many Requests` od razu**
TPM limit 500 (dev tier) jest niski. Zmień `tpmLimit` w `policies/api_policy.xml` dla celów testów.

**Deployment utknął >45 min**
APIM Developer tier potrafi trwać długo. Sprawdź status w Azure Portal → API Management Services.
