"""
Ćwiczenie 3: Interaktywny chatbot RAG z persistence.

To jest wersja "production-like" — loop który obsługuje rozmowę,
zapisuje thread ID i pozwala na wznowienie sesji.

Scenariusz: Platform Engineer korzysta z chatbota podczas troubleshootingu.
"""

import os
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ConnectionType
from azure.ai.agents.models import (
    AzureAISearchTool,
    AzureAISearchQueryType,
    ListSortOrder,
    RunStatus,
)

load_dotenv()

# Plik do przechowywania state sesji (symulacja database)
SESSION_FILE = "session_state.json"

project_client = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)


def load_session() -> dict:
    """Wczytuje zapisaną sesję (agent_id, thread_id)."""
    if Path(SESSION_FILE).exists():
        with open(SESSION_FILE) as f:
            return json.load(f)
    return {}


def save_session(session: dict):
    """Zapisuje sesję do pliku."""
    with open(SESSION_FILE, "w") as f:
        json.dump(session, f, indent=2)


def get_or_create_agent(session: dict) -> tuple:
    """
    Zwraca istniejącego agenta lub tworzy nowego.
    
    W produkcji: agent_id byłby przechowywany w bazie danych.
    Agent nie musi być tworzony przy każdej sesji — to definicja wielorazowa.
    """
    agent_id = session.get("agent_id")
    
    if agent_id:
        try:
            agent = project_client.agents.get_agent(agent_id)
            print(f"♻️  Reużywam agenta: {agent.id}")
            return agent, False
        except Exception:
            print(f"⚠️  Agent {agent_id} nie istnieje — tworzę nowego")
    
    # Pobierz connection
    try:
        ai_search_conn = project_client.connections.get_default(ConnectionType.AZURE_AI_SEARCH)
    except Exception:
        conn_name = os.environ.get("AZURE_SEARCH_CONNECTION_NAME", "ai-search-connection")
        ai_search_conn = project_client.connections.get(conn_name)
    
    ai_search_tool = AzureAISearchTool(
        index_connection_id=ai_search_conn.id,
        index_name=os.environ["AZURE_SEARCH_INDEX_NAME"],
        query_type=AzureAISearchQueryType.SEMANTIC,
        top_k=5,
    )
    
    agent = project_client.agents.create_agent(
        model=os.environ["MODEL_DEPLOYMENT_NAME"],
        name="platform-assistant-interactive",
        instructions="""Jesteś asystentem Platform Engineering.
        
Używaj narzędzia wyszukiwania do odpowiedzi na pytania o platformę Azure.
Cytuj źródła w każdej odpowiedzi.
Pamiętasz kontekst całej rozmowy — nawiązuj do poprzednich pytań gdy relevantne.
Odpowiadaj po polsku, technicznie i konkretnie.
Jeśli pytanie nie jest związane z platformą — powiedz to grzecznie.""",
        tools=ai_search_tool.definitions,
        tool_resources=ai_search_tool.resources,
    )
    
    print(f"✅ Nowy agent: {agent.id}")
    return agent, True


def send_message(agent_id: str, thread_id: str, message: str) -> str:
    """Wysyła wiadomość i zwraca odpowiedź agenta."""
    
    project_client.agents.messages.create(
        thread_id=thread_id,
        role="user",
        content=message
    )
    
    run = project_client.agents.runs.create_and_process(
        thread_id=thread_id,
        agent_id=agent_id
    )
    
    if run.status == RunStatus.FAILED:
        return f"❌ Błąd: {run.last_error}"
    
    messages = project_client.agents.messages.list(
        thread_id=thread_id,
        order=ListSortOrder.DESCENDING
    )
    
    for msg in messages:
        if msg.role == "assistant":
            text = ""
            for block in msg.content:
                if hasattr(block, "text"):
                    text += block.text.value
            return text
    
    return "Brak odpowiedzi"


def print_banner():
    print("\n" + "="*60)
    print("  🧠 PLATFORM ENGINEERING KNOWLEDGE ASSISTANT")
    print("  Oparty na: Microsoft Foundry + Azure AI Search RAG")
    print("="*60)
    print("  Wpisz pytanie lub:")
    print("  'exit'    — zakończ sesję")
    print("  'reset'   — nowa rozmowa (nowy thread)")
    print("  'history' — pokaż ID sesji")
    print("="*60 + "\n")


def main():
    print_banner()
    
    # Wczytaj lub utwórz sesję
    session = load_session()
    agent, is_new = get_or_create_agent(session)
    
    # Thread ID — jedna rozmowa
    thread_id = session.get("thread_id")
    if not thread_id:
        thread = project_client.agents.threads.create()
        thread_id = thread.id
        print(f"📝 Nowa rozmowa: {thread_id}")
    else:
        print(f"♻️  Kontynuuję rozmowę: {thread_id}")
    
    # Zapisz state
    session.update({
        "agent_id": agent.id,
        "thread_id": thread_id
    })
    save_session(session)
    
    print("\nGotowy! Zadaj pytanie:\n")
    
    # Główna pętla
    while True:
        try:
            user_input = input("Ty: ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        
        if not user_input:
            continue
        
        if user_input.lower() == "exit":
            print("\nDo zobaczenia! Sesja zapisana.")
            break
        
        if user_input.lower() == "reset":
            thread = project_client.agents.threads.create()
            thread_id = thread.id
            session["thread_id"] = thread_id
            save_session(session)
            print(f"🔄 Nowa rozmowa: {thread_id}\n")
            continue
        
        if user_input.lower() == "history":
            print(f"📊 Agent ID: {agent.id}")
            print(f"📊 Thread ID: {thread_id}")
            print(f"📊 Session file: {SESSION_FILE}\n")
            continue
        
        # Wyślij wiadomość i czekaj na odpowiedź
        print("⚙️  Szukam w dokumentacji...\n")
        response = send_message(agent.id, thread_id, user_input)
        print(f"🤖 Asystent: {response}\n")
    
    # Nie usuwaj agenta — jest wielorazowy
    print(f"\n💾 Sesja zapisana w {SESSION_FILE}")
    print(f"   Agent ID: {agent.id} — możesz go reużywać")


if __name__ == "__main__":
    main()
# ```

# ---

# ## 🏢 Scenariusz Enterprise — Architektura do portfolio

# To jest architektura którą opisujesz w GitHub README i na rozmowach:
# ```
# ENTERPRISE RAG PLATFORM — DIAGRAM KOMPONENTOWY

# ┌─────────────────────────────────────────────────────────────────┐
# │                     INGESTION PIPELINE                          │
# │                                                                 │
# │  SharePoint / Confluence / Blob Storage                         │
# │          ↓ Azure Data Factory / Logic Apps                      │
# │  Document Chunking (512 tokens, 50 overlap)                     │
# │          ↓                                                      │
# │  Azure OpenAI Embeddings (text-embedding-3-small)               │
# │          ↓                                                      │
# │  Azure AI Search Index (HNSW + Semantic Config)                 │
# └─────────────────────────────────────────────────────────────────┘
#                          ↓ nightly refresh
# ┌─────────────────────────────────────────────────────────────────┐
# │                      QUERY PIPELINE                             │
# │                                                                 │
# │  User Question                                                  │
# │       ↓                                                         │
# │  Foundry Agent Service                                          │
# │       ↓ AzureAISearchTool (Hybrid Search + Semantic Ranking)    │
# │  Top-5 Relevant Chunks + Scores                                 │
# │       ↓                                                         │
# │  GPT-4o-mini (grounded response + citations)                    │
# │       ↓                                                         │
# │  Response with [source†doc] annotations                         │
# └─────────────────────────────────────────────────────────────────┘

# KOSZTY (szacunkowe, środowisko dev):
#   Azure AI Search Basic:        ~75 USD/mies
#   Embeddings (100K docs, raz):  ~5 USD
#   GPT-4o-mini (RAG, 1K Q/dzień): ~30-80 USD/mies
#   ─────────────────────────────────────────────
#   RAZEM:                        ~110-160 USD/mies

# KOSZTY (produkcja, 1000 user/dzień):
#   Azure AI Search Standard S1:  ~250 USD/mies
#   GPT-4o-mini:                  ~200-500 USD/mies
#   ─────────────────────────────────────────────
#   RAZEM:                        ~450-750 USD/mies