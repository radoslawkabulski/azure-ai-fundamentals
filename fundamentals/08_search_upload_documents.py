"""
Ćwiczenie 2: Generuj embeddingi i wgraj dokumenty do indeksu.

Scenariusz enterprise: Wgrywasz wewnętrzną dokumentację Platform Engineering.
W produkcji te dokumenty przyszłyby z Blob Storage / SharePoint / Confluence.
"""

import os
import json
from dotenv import load_dotenv
from openai import AzureOpenAI
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

load_dotenv()

# ─── KLIENCI ───────────────────────────────────────────────────────────────

openai_client = AzureOpenAI(
    azure_endpoint=os.environ["AZURE_ENDPOINT"],
    api_key=os.environ["SUBSCRIPTION_KEY"],
    api_version="2024-12-01-preview"
)

search_client = SearchClient(
    endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
    index_name=os.environ["AZURE_SEARCH_INDEX_NAME"],
    credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"])
)

# ─── DANE — wewnętrzna dokumentacja Platform Engineering ──────────────────

DOCUMENTS = [
    {
        "id": "doc-001",
        "title": "Azure APIM — Polityka Rate Limiting",
        "category": "APIM",
        "content": """Azure API Management Rate Limiting pozwala kontrolować 
        liczbę żądań do API. Polityka rate-limit-by-key ogranicza wywołania 
        na podstawie klucza subskrypcji. Zalecana konfiguracja dla środowisk 
        produkcyjnych: 1000 żądań na minutę dla tier Standard, 5000 dla Premium.
        Implementacja używa sliding window algorithm. Przy przekroczeniu limitu 
        API zwraca HTTP 429 Too Many Requests z nagłówkiem Retry-After."""
    },
    {
        "id": "doc-002", 
        "title": "AKS — Strategia Backup i Disaster Recovery",
        "category": "AKS",
        "content": """Azure Kubernetes Service backup strategy wymaga uwzględnienia 
        trzech warstw: etcd (control plane state), persistent volumes (dane aplikacji),
        oraz konfiguracji workloadów (manifesty YAML). Zalecane narzędzia: 
        Azure Backup for AKS dla PV, Velero dla full cluster backup. 
        RPO dla środowisk krytycznych: 1 godzina. RTO: 4 godziny.
        Backup powinien być przechowywany w innym regionie (GRS storage)."""
    },
    {
        "id": "doc-003",
        "title": "Microsoft Foundry — Model Deployment Best Practices",
        "category": "AI",
        "content": """Wdrażanie modeli w Microsoft Foundry wymaga wyboru między 
        Standard (pay-per-token) a Provisioned (PTU). Standard deployment jest 
        odpowiedni dla development i małego ruchu (<100K tokenów dziennie). 
        PTU deployment zapewnia gwarantowaną przepustowość i przewidywalne koszty — 
        rekomendowany dla produkcji. Zawsze konfiguruj Content Safety.
        Monitoruj TPM (tokens per minute) i ustawiaj alerty przy 80% limitu."""
    },
    {
        "id": "doc-004",
        "title": "Azure APIM — JWT Validation i OAuth 2.0",
        "category": "APIM",
        "content": """Walidacja JWT w Azure APIM odbywa się przez politykę validate-jwt.
        Konfiguracja wymaga podania openid-config-url lub jwks-uri dla weryfikacji
        podpisu tokenu. Obsługiwane algorytmy: RS256, RS384, RS512.
        Dla integracji z Entra ID użyj: openid-config-url="https://login.microsoftonline.com/
        {tenant-id}/v2.0/.well-known/openid-configuration". 
        Zawsze weryfikuj claim 'aud' (audience) aby zapobiec token reuse attacks.
        Politykę umieszczaj w sekcji <inbound> przed innymi politykami."""
    },
    {
        "id": "doc-005",
        "title": "AKS — Konfiguracja Network Policies",
        "category": "AKS",
        "content": """Network Policies w AKS kontrolują ruch sieciowy między podami.
        Domyślnie wszystkie pody mogą komunikować się ze sobą — to naruszenie 
        zasady least privilege. Zalecana konfiguracja: default deny all ingress/egress,
        następnie whitelist wymaganych połączeń. Wspierane implementacje: 
        Azure Network Policy (CNI) i Calico (open source). 
        Dla nowych klastrów zawsze używaj Azure CNI Overlay z Network Policies enabled.
        Testuj polityki w środowisku staging przed produkcją."""
    },
    {
        "id": "doc-006",
        "title": "Azure AI Search — Tuning Relevance dla RAG",
        "category": "AI",
        "content": """Optymalizacja Azure AI Search dla RAG pipeline wymaga 
        Hybrid Search (BM25 + Vector) z Semantic Ranking. Konfiguracja k=50 
        w vector query zapewnia semantic rankerowi wystarczający input.
        Chunking strategia: 512 tokenów per chunk z 50-tokenowym overlap.
        Dla długich dokumentów technicznych użyj sentence-aware chunking.
        Semantic ranker zwraca @search.rerankerScore (0-4) — 
        filtruj wyniki poniżej 1.5 dla zachowania jakości kontekstu."""
    },
    {
        "id": "doc-007",
        "title": "Governance — Tagging Strategy dla Azure Resources",
        "category": "Governance",
        "content": """Mandatory tagi dla wszystkich zasobów Azure w środowisku enterprise:
        Environment: dev/staging/prod, Team: nazwa-zespołu, CostCenter: kod-centrum,
        Application: nazwa-aplikacji, Owner: email właściciela.
        Egzekwowanie przez Azure Policy z effect 'Deny' dla zasobów bez wymaganych tagów.
        Tagi są kluczowe dla cost allocation i chargeback do business units.
        Automatyzacja przez Terraform — moduł tagging jako standardowy komponent."""
    },
    {
        "id": "doc-008",
        "title": "Incident Response — Procedura P1/P2 dla Platform",
        "category": "Operations",
        "content": """Procedura response dla incydentów P1 (krytycznych):
        T+0: Automatyczny alert (Azure Monitor), tworzenie bridge call, 
        notyfikacja on-call engineer. T+15min: Initial assessment i komunikacja 
        do stakeholders. T+30min: War room z team lead. T+2h: Status update 
        co 30 minut do resolution. Post-mortem obowiązkowy w ciągu 48h.
        Dla P2: SLA resolution 4h, post-mortem opcjonalny przy powtórzeniu.
        Narzędzia: PagerDuty (alerting), Teams (komunikacja), ADO (ticket)."""
    },
]


def get_embedding(text: str) -> list[float]:
    """Generuje embedding dla tekstu używając Azure OpenAI."""
    # WAŻNE: model embedding musi pasować do dimensions w indeksie (1536)
    # text-embedding-3-small = 1536 dim, text-embedding-3-large = 3072 dim
    response = openai_client.embeddings.create(
        input=text,
        model="text-embedding-3-small"   # zmień na nazwę swojego deployment
    )
    return response.data[0].embedding


def upload_documents():
    """Generuje embeddingi i wgrywa dokumenty do indeksu."""
    
    print(f"📤 Przetwarzam {len(DOCUMENTS)} dokumentów...")
    
    documents_to_upload = []
    
    for i, doc in enumerate(DOCUMENTS):
        print(f"   [{i+1}/{len(DOCUMENTS)}] Embedding dla: {doc['title'][:50]}...")
        
        # Generuj embedding z połączenia tytułu i treści
        # Łączenie title+content daje lepszy embedding niż samo content
        embedding_text = f"{doc['title']}\n\n{doc['content']}"
        embedding = get_embedding(embedding_text)
        
        documents_to_upload.append({
            **doc,
            "content_vector": embedding
        })
    
    # Batch upload — efektywniejszy niż jeden po jednym
    result = search_client.upload_documents(documents=documents_to_upload)
    
    succeeded = sum(1 for r in result if r.succeeded)
    failed = sum(1 for r in result if not r.succeeded)
    
    print(f"\n✅ Upload zakończony:")
    print(f"   Sukces: {succeeded}/{len(documents_to_upload)}")
    if failed > 0:
        print(f"   ❌ Błędy: {failed}")
        for r in result:
            if not r.succeeded:
                print(f"      - {r.key}: {r.error_message}")


if __name__ == "__main__":
    upload_documents()