"""
Ćwiczenie 1: Tworzenie indeksu Azure AI Search z vector search.

Scenariusz enterprise: Budujesz knowledge base dla zespołu Platform Engineering.
Dokumenty to wewnętrzne procedury i best practices dotyczące Azure.
"""

import os
from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    SemanticConfiguration,
    SemanticSearch,
    SemanticPrioritizedFields,
    SemanticField,
)

load_dotenv()

# ─── KLIENT ────────────────────────────────────────────────────────────────

index_client = SearchIndexClient(
    endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
    credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"])
)

INDEX_NAME = os.environ["AZURE_SEARCH_INDEX_NAME"]

# ─── SCHEMAT INDEKSU ───────────────────────────────────────────────────────

def create_index():
    """
    Tworzy indeks z polami tekstowymi + vector field + semantic config.
    
    Ważne decyzje architektoniczne:
    - dimensions=1536: musi pasować do modelu embedding (text-embedding-3-small = 1536)
    - algorithm HNSW: Hierarchical Navigable Small World, szybki ANN dla produkcji
    - efConstruction=400: im wyżej, tym lepszy recall przy indexowaniu (wolniej)
    - efSearch=500: im wyżej, tym lepszy recall przy querach (wolniej)
    - m=4: liczba połączeń per węzeł — kompromis pamięć/jakość
    """
    
    fields = [
        # Pole klucz — obowiązkowe, unikatowe ID dokumentu
        SimpleField(
            name="id",
            type=SearchFieldDataType.String,
            key=True,
            filterable=True
        ),
        # Pola tekstowe — searchable = wchodzą do BM25 index
        SearchableField(
            name="title",
            type=SearchFieldDataType.String,
            filterable=True,
            sortable=True
        ),
        SearchableField(
            name="content",
            type=SearchFieldDataType.String,
        ),
        # Pole kategorii — do filtrowania i facets (nawigacja po kategoriach)
        SimpleField(
            name="category",
            type=SearchFieldDataType.String,
            filterable=True,
            facetable=True
        ),
        # POLE WEKTOROWE — serce vector search
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=1536,          # text-embedding-3-small
            vector_search_profile_name="hnsw-profile"
        ),
    ]
    
    # Konfiguracja algorytmu HNSW dla vector search
    vector_search = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(
                name="hnsw-config",
                parameters={
                    "m": 4,
                    "efConstruction": 400,
                    "efSearch": 500,
                    "metric": "cosine"       # cosine similarity dla text embeddings
                }
            )
        ],
        profiles=[
            VectorSearchProfile(
                name="hnsw-profile",
                algorithm_configuration_name="hnsw-config"
            )
        ]
    )
    
    # Semantic Search — ML model re-rankuje top-50 wyników
    # WAŻNE: semantic ranker czyta 'title' i 'content' żeby rozumieć kontekst
    semantic_config = SemanticConfiguration(
        name="semantic-config",
        prioritized_fields=SemanticPrioritizedFields(
            title_field=SemanticField(field_name="title"),
            content_fields=[SemanticField(field_name="content")]
        )
    )
    
    index = SearchIndex(
        name=INDEX_NAME,
        fields=fields,
        vector_search=vector_search,
        semantic_search=SemanticSearch(configurations=[semantic_config])
    )
    
    # Utwórz lub zaktualizuj indeks
    result = index_client.create_or_update_index(index)
    print(f"✅ Indeks '{result.name}' utworzony/zaktualizowany")
    print(f"   Pola: {[f.name for f in result.fields]}")
    return result


if __name__ == "__main__":
    create_index()