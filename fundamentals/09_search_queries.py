"""
Ćwiczenie 3: Porównanie Keyword vs Vector vs Hybrid+Semantic Search.

To ćwiczenie pokazuje DLACZEGO hybrid search jest lepszy od pozostałych.
Uruchom i porównaj wyniki — to jest kluczowa wiedza dla architekta.
"""

import os
from dotenv import load_dotenv
from openai import AzureOpenAI
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import (
    VectorizedQuery,
    QueryType,
    QueryCaptionType,
    QueryAnswerType,
)

load_dotenv()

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


def get_embedding(text: str) -> list[float]:
    response = openai_client.embeddings.create(
        input=text,
        model="text-embedding-3-small"
    )
    return response.data[0].embedding


def print_results(results, search_type: str):
    """Wypisuje wyniki w czytelnym formacie."""
    print(f"\n{'='*60}")
    print(f"🔍 {search_type}")
    print(f"{'='*60}")
    
    count = 0
    for r in results:
        count += 1
        score = r.get("@search.score", 0)
        reranker_score = r.get("@search.reranker_score")
        
        score_str = f"score={score:.4f}"
        if reranker_score:
            score_str += f" | reranker={reranker_score:.4f}"
        
        print(f"\n  [{count}] {r['title']}")
        print(f"      Kategoria: {r['category']} | {score_str}")
        
        # Semantic captions — krótkie wyjaśnienie DLACZEGO dokument pasuje
        if hasattr(r, '@search.captions') and r.get("@search.captions"):
            caption = r["@search.captions"][0]
            if caption.highlights:
                print(f"      📌 Caption: {caption.highlights[:150]}...")
    
    if count == 0:
        print("  (brak wyników)")
    
    return count


# ─── QUERY DO TESTÓW ───────────────────────────────────────────────────────

TEST_QUERY = "zabezpieczenie danych przed utratą w Kubernetes"

# Drugi test pokazujący siłę keyword search
KEYWORD_TEST = "JWT validation APIM"

print(f"\n🎯 Query 1: '{TEST_QUERY}'")
print(f"   (semantyczne pytanie — powinien wygrać vector/hybrid)\n")


# ── TEST 1: KEYWORD SEARCH (BM25) ─────────────────────────────────────────
keyword_results = search_client.search(
    search_text=TEST_QUERY,
    select=["id", "title", "category"],
    top=3
)
print_results(keyword_results, "KEYWORD SEARCH (BM25)")
print("   ℹ️  Szuka dosłownie słów 'Kubernetes', 'zabezpieczenie' etc.")


# ── TEST 2: PURE VECTOR SEARCH ────────────────────────────────────────────
query_vector = get_embedding(TEST_QUERY)

vector_results = search_client.search(
    search_text=None,           # brak keyword query
    vector_queries=[
        VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=3,
            fields="content_vector"
        )
    ],
    select=["id", "title", "category"],
    top=3
)
print_results(vector_results, "PURE VECTOR SEARCH")
print("   ℹ️  Szuka semantycznie podobnych znaczeń")


# ── TEST 3: HYBRID SEARCH (BM25 + Vector, RRF fusion) ────────────────────
hybrid_results = search_client.search(
    search_text=TEST_QUERY,         # keyword query
    vector_queries=[
        VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=50, # k=50 bo semantic ranker potrzebuje top-50
            fields="content_vector"
        )
    ],
    select=["id", "title", "category"],
    top=3
)
print_results(hybrid_results, "HYBRID SEARCH (BM25 + Vector, RRF)")
print("   ℹ️  Łączy oba podejścia przez Reciprocal Rank Fusion")


# ── TEST 4: HYBRID + SEMANTIC RANKING (NAJLEPSZA JAKOŚĆ) ─────────────────
semantic_results = search_client.search(
    search_text=TEST_QUERY,
    vector_queries=[
        VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=50,
            fields="content_vector"
        )
    ],
    query_type=QueryType.SEMANTIC,
    semantic_configuration_name="semantic-config",
    query_caption=QueryCaptionType.EXTRACTIVE,
    query_answer=QueryAnswerType.EXTRACTIVE,
    select=["id", "title", "category"],
    top=3
)

result_count = print_results(semantic_results, "HYBRID + SEMANTIC RANKING (RECOMMENDED)")
print("   ℹ️  ML model re-rankuje top-50 wyników, zwraca caption")


# ── TEST 5: FILTER — tylko dokumenty z kategorii AKS ─────────────────────
print(f"\n{'='*60}")
print("🔍 HYBRID + FILTER (category eq 'AKS')")
print(f"{'='*60}")

filtered_results = search_client.search(
    search_text=TEST_QUERY,
    vector_queries=[
        VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=10,
            fields="content_vector"
        )
    ],
    filter="category eq 'AKS'",    # OData filter syntax
    select=["id", "title", "category"],
    top=3
)

count = 0
for r in filtered_results:
    count += 1
    print(f"\n  [{count}] {r['title']} | score={r['@search.score']:.4f}")

print(f"\n  ℹ️  Filter OData — ogranicza do konkretnej kategorii")
print(f"  ℹ️  Użyteczne w RAG gdy agent wie z jakiej domeny pochodzi pytanie")


# ── TEST 6: KEYWORD QUERY — gdzie BM25 wygrywa ────────────────────────────
print(f"\n\n🎯 Query 2: '{KEYWORD_TEST}'")
print("   (precyzyjny keyword — powinien wygrać keyword search)\n")

kw2_vector = get_embedding(KEYWORD_TEST)

kw_results = search_client.search(
    search_text=KEYWORD_TEST,
    select=["id", "title", "category"],
    top=3
)
print_results(kw_results, "KEYWORD dla precyzyjnego query")

vec_results2 = search_client.search(
    search_text=None,
    vector_queries=[VectorizedQuery(
        vector=kw2_vector,
        k_nearest_neighbors=3,
        fields="content_vector"
    )],
    select=["id", "title", "category"],
    top=3
)
print_results(vec_results2, "VECTOR dla precyzyjnego query")

print("\n\n📊 WNIOSKI:")
print("   → Pytania semantyczne: Vector > Keyword")
print("   → Precyzyjne kody/nazwy: Keyword >= Vector")
print("   → Hybrid zawsze bezpieczniejszy niż jeden typ")
print("   → Semantic Ranking poprawia jakość ale kosztuje (billable)")

# ---

# ## 🏢 Scenariusz Enterprise — Rozmowa z zespołem

# Jesteś na spotkaniu z CTO firmy. Pytają Cię:

# > *"Mamy 100,000 dokumentów wewnętrznych. Chcemy chatbota który odpowiada na pytania pracowników. Jak to zbudujesz?"*

# Jako senior architect powinieneś odpowiedzieć mniej więcej tak:
# ```
# Architektura:
# 1. Ingestion Pipeline:
#    - Azure Blob Storage (dokumenty źródłowe)
#    - Azure AI Search Indexer (automatyczne odświeżanie)
#    - Chunking: 512 tokenów, 50 overlap
#    - Embedding: text-embedding-3-small
   
# 2. Query Pipeline:
#    - Hybrid Search (BM25 + Vector) z Semantic Ranking
#    - k=50 dla semantic ranker input
#    - Filter po dziale/kategorii jeśli dostępny
   
# 3. RAG w Foundry Agent:
#    - AI Search Tool wbudowany w agenta
#    - Top-5 chunks → kontekst do GPT-4o
#    - Source citations w odpowiedzi

# 4. Koszt szacunkowy:
#    - AI Search Basic: ~75 USD/mies
#    - Embedding 100K docs (jednorazowo): ~5 USD
#    - GPT-4o-mini dla RAG: ~50-200 USD/mies (zależnie od użycia)