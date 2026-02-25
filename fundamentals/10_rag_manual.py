"""
Ćwiczenie 1: Manual RAG Pipeline.

Scenariusz: Platform Engineer pyta o procedury zespołu.
Budujesz pipeline: Search → Format context → Generate answer.

To podejście daje pełną kontrolę — widzisz dokładnie co trafia do modelu.
Użyj tego podejścia gdy potrzebujesz custom filtering, re-ranking, lub audit trail.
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
)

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

MODEL = os.environ["MODEL_DEPLOYMENT_NAME"]
EMBEDDING_MODEL = "text-embedding-3-small"  # Twój deployment


# ─── FUNKCJE RAG ───────────────────────────────────────────────────────────

def get_embedding(text: str) -> list[float]:
    """Generuje embedding zapytania."""
    response = openai_client.embeddings.create(
        input=text,
        model=EMBEDDING_MODEL
    )
    return response.data[0].embedding


def retrieve_documents(query: str, top_k: int = 5, category_filter: str = None) -> list[dict]:
    """
    Retrieval step — Hybrid Search + Semantic Ranking.
    
    To jest najważniejsza funkcja w RAG pipeline.
    Zwraca top_k najbardziej relevantnych dokumentów.
    
    Parametry:
    - query: pytanie użytkownika w języku naturalnym
    - top_k: liczba dokumentów do pobrania (5 to dobry default)
    - category_filter: opcjonalny filtr OData, np. "category eq 'AKS'"
    """
    query_vector = get_embedding(query)
    
    # Hybrid Search (BM25 + Vector) + Semantic Ranking
    # k=50 bo semantic ranker potrzebuje top-50 jako input
    results = search_client.search(
        search_text=query,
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
        filter=f"category eq '{category_filter}'" if category_filter else None,
        select=["id", "title", "content", "category"],
        top=top_k
    )
    
    documents = []
    for r in results:
        doc = {
            "id": r["id"],
            "title": r["title"],
            "content": r["content"],
            "category": r["category"],
            "score": r.get("@search.score", 0),
            "reranker_score": r.get("@search.reranker_score"),
        }
        # Dodaj caption jeśli dostępny (krótki extract odpowiedzi)
        if r.get("@search.captions"):
            caption = r["@search.captions"][0]
            doc["caption"] = caption.text or caption.highlights
        documents.append(doc)
    
    return documents


def format_context(documents: list[dict]) -> str:
    """
    Formatuje dokumenty jako kontekst dla modelu.
    
    Kluczowa decyzja: jak numerować źródła.
    Format [doc1], [doc2]... pozwala modelowi cytować konkretne dokumenty.
    """
    context_parts = []
    for i, doc in enumerate(documents, 1):
        context_parts.append(
            f"[doc{i}] Tytuł: {doc['title']}\n"
            f"Kategoria: {doc['category']}\n"
            f"Treść: {doc['content']}\n"
        )
    return "\n---\n".join(context_parts)


def generate_answer(query: str, context: str) -> str:
    """
    Generation step — GPT-4o-mini generuje odpowiedź na podstawie kontekstu.
    
    System prompt wymusza:
    1. Odpowiadaj TYLKO na podstawie dostarczonego kontekstu
    2. Cytuj źródła formatem [doc1], [doc2]
    3. Jeśli nie ma odpowiedzi w kontekście — powiedz to wprost
    """
    system_prompt = """Jesteś asystentem Platform Engineering zespołu Azure.
    
Odpowiadaj WYŁĄCZNIE na podstawie dostarczonego kontekstu.
Przy każdej informacji dodaj cytat w formacie [doc1], [doc2] itp.
Jeśli kontekst nie zawiera odpowiedzi na pytanie, powiedz wprost: 
"Nie znalazłem tej informacji w dokumentacji platformy."

NIE wymyślaj informacji spoza kontekstu.
Odpowiadaj po polsku. Bądź konkretny i technicznie precyzyjny."""

    user_prompt = f"""Pytanie: {query}

Kontekst z dokumentacji:
{context}

Odpowiedź (z cytatami):"""

    response = openai_client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.1,    # Niska temperatura = bardziej deterministyczne odpowiedzi
        max_tokens=800
    )
    return response.choices[0].message.content


def rag_query(question: str, category_filter: str = None, verbose: bool = False) -> dict:
    """
    Kompletny RAG pipeline: Retrieve → Format → Generate.
    
    Zwraca dict z odpowiedzią i metadanymi (do auditu, debugging).
    """
    print(f"\n🔍 Szukam: '{question}'")
    
    # Step 1: Retrieve
    docs = retrieve_documents(question, top_k=5, category_filter=category_filter)
    
    if verbose:
        print(f"\n📄 Znalezione dokumenty ({len(docs)}):")
        for i, doc in enumerate(docs, 1):
            reranker = f" | reranker={doc['reranker_score']:.3f}" if doc['reranker_score'] else ""
            print(f"  [{i}] {doc['title']} (score={doc['score']:.4f}{reranker})")
    
    if not docs:
        return {
            "question": question,
            "answer": "Nie znalazłem żadnych relevantnych dokumentów.",
            "sources": [],
            "retrieved_count": 0
        }
    
    # Step 2: Format context
    context = format_context(docs)
    
    # Step 3: Generate
    answer = generate_answer(question, context)
    
    return {
        "question": question,
        "answer": answer,
        "sources": [{"id": d["id"], "title": d["title"], "category": d["category"]} for d in docs],
        "retrieved_count": len(docs)
    }


# ─── DEMONSTRACJA ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    
    # Test 1: Pytanie semantyczne — sprawdza vector search
    result1 = rag_query(
        "Jak chronić dane przed utratą w środowisku kontenerowym?",
        verbose=True
    )
    print(f"\n🤖 Odpowiedź:\n{result1['answer']}")
    print(f"\n📎 Źródła: {[s['title'] for s in result1['sources']]}")
    
    print("\n" + "="*60)
    
    # Test 2: Pytanie z filtrem kategorii
    result2 = rag_query(
        "Jak skonfigurować autentykację?",
        category_filter="APIM",
        verbose=False
    )
    print(f"\n🤖 Odpowiedź (tylko APIM):\n{result2['answer']}")
    
    print("\n" + "="*60)
    
    # Test 3: Pytanie spoza bazy wiedzy — sprawdza grounding
    result3 = rag_query(
        "Jaka jest pogoda w Warszawie dzisiaj?"
    )
    print(f"\n🤖 Odpowiedź (spoza bazy):\n{result3['answer']}")