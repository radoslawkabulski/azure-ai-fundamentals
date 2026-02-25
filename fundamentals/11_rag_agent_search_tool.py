"""
Ćwiczenie 2: Foundry Agent z AzureAISearchTool.

Scenariusz enterprise: Budujesz knowledge assistant dla Platform Engineering.
Agent automatycznie decyduje kiedy wyszukać w bazie wiedzy.
Odpowiedzi zawierają automatyczne cytaty do źródeł.

Wymaga: Connection "ai-search-connection" w Foundry Portal.
"""

import os
import time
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

# ─── KLIENT PROJEKTU (potrzebny do obsługi connections) ───────────────────
# AIProjectClient używamy żeby: pobrać connection ID, zarządzać agentem
# AgentsClient (z azure-ai-agents) jest dostępny przez project_client.agents

project_client = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)


def setup_knowledge_assistant():
    """
    Tworzy agenta z AzureAISearchTool podłączonym do naszego indeksu.
    
    Kluczowy krok: connection ID pobieramy z projektu — nie hardcodujemy.
    To jest enterprise best practice: credentials w jednym miejscu.
    """
    
    # Pobierz connection ID dla AI Search z projektu Foundry
    # Połączenie musi być skonfigurowane w Foundry Portal wcześniej
    try:
        # Sposób 1: Pobierz domyślne połączenie AI Search
        ai_search_conn = project_client.connections.get_default(
            ConnectionType.AZURE_AI_SEARCH
        )
        connection_id = ai_search_conn.id
        print(f"✅ Connection ID: {connection_id}")
        
    except Exception:
        # Sposób 2: Pobierz po nazwie jeśli default nie istnieje
        conn_name = os.environ.get("AZURE_SEARCH_CONNECTION_NAME", "ai-search-connection")
        ai_search_conn = project_client.connections.get(conn_name)
        connection_id = ai_search_conn.id
        print(f"✅ Connection '{conn_name}' ID: {connection_id}")
    
    # Konfiguruj AzureAISearchTool
    # query_type=SEMANTIC: najlepsza jakość, użyj SIMPLE dla szybkości
    # top_k=5: 5 dokumentów wystarczy dla większości pytań
    ai_search_tool = AzureAISearchTool(
        index_connection_id=connection_id,
        index_name=os.environ["AZURE_SEARCH_INDEX_NAME"],
        query_type=AzureAISearchQueryType.SEMANTIC,
        top_k=5,
        filter="",  # Brak filtra — szukaj po wszystkich kategoriach
    )
    
    # Utwórz agenta z narzędziem
    agent = project_client.agents.create_agent(
        model=os.environ["MODEL_DEPLOYMENT_NAME"],
        name="platform-knowledge-assistant",
        instructions="""Jesteś asystentem Platform Engineering zespołu Azure.
        
Twoja rola:
- Odpowiadasz na pytania dotyczące wewnętrznej dokumentacji platformy
- ZAWSZE używasz narzędzia wyszukiwania przed odpowiedzią
- Przy każdej informacji podajesz źródło [message_idx:search_idx†source]
- Jeśli dokumentacja nie zawiera odpowiedzi — mówisz to wprost
- Jesteś technicznie precyzyjny i konkretny
- Odpowiadasz po polsku

Nigdy nie wymyślaj informacji spoza dokumentacji platformy.""",
        tools=ai_search_tool.definitions,
        tool_resources=ai_search_tool.resources,
    )
    
    print(f"✅ Agent utworzony: {agent.id} ({agent.name})")
    return agent


def ask_assistant(agent, question: str, thread_id: str = None):
    """
    Zadaje pytanie agentowi i zwraca odpowiedź z cytatami.
    
    Jeśli podasz thread_id — kontynuujesz istniejącą rozmowę.
    Jeśli nie — tworzona jest nowa konwersacja.
    """
    
    # Utwórz nowy thread lub użyj istniejącego
    if thread_id is None:
        thread = project_client.agents.threads.create()
        thread_id = thread.id
        print(f"📝 Nowy thread: {thread_id}")
    
    # Dodaj wiadomość użytkownika
    project_client.agents.messages.create(
        thread_id=thread_id,
        role="user",
        content=question
    )
    
    # Uruchom agenta — create_and_process obsługuje tool calls automatycznie
    print(f"⚙️  Agent przetwarza pytanie...")
    run = project_client.agents.runs.create_and_process(
        thread_id=thread_id,
        agent_id=agent.id
    )
    
    if run.status == RunStatus.FAILED:
        print(f"❌ Run failed: {run.last_error}")
        return None, thread_id
    
    print(f"✅ Run zakończony: {run.status}")
    
    # Pobierz ostatnią odpowiedź agenta
    messages = project_client.agents.messages.list(
        thread_id=thread_id,
        order=ListSortOrder.DESCENDING
    )
    
    for msg in messages:
        if msg.role == "assistant":
            # Zbierz pełną odpowiedź tekstową
            full_text = ""
            annotations = []
            
            for content_block in msg.content:
                if hasattr(content_block, "text"):
                    full_text += content_block.text.value
                    
                    # Pobierz cytaty/adnotacje
                    if hasattr(content_block.text, "annotations"):
                        for ann in content_block.text.annotations:
                            annotations.append(ann)
            
            return {
                "answer": full_text,
                "thread_id": thread_id,
                "annotations": annotations,
                "run_id": run.id
            }, thread_id
    
    return None, thread_id


# ─── DEMONSTRACJA ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    
    # Utwórz agenta
    agent = setup_knowledge_assistant()
    
    print("\n" + "="*60)
    print("🧠 PLATFORM KNOWLEDGE ASSISTANT")
    print("="*60)
    
    # Pytania do testu — sprawdzają różne aspekty bazy wiedzy
    test_questions = [
        "Jakie są wymagania dotyczące tagowania zasobów Azure w naszym środowisku?",
        "Jak skonfigurować rate limiting w APIM? Podaj konkretne wartości.",
        "Co to jest RPO i RTO dla naszego środowiska AKS?",
    ]
    
    thread_id = None  # Thread będzie reużywany — to jest jedna sesja rozmowy
    
    for i, question in enumerate(test_questions, 1):
        print(f"\n[{i}/3] Pytanie: {question}")
        print("-" * 50)
        
        result, thread_id = ask_assistant(agent, question, thread_id)
        
        if result:
            print(f"🤖 Odpowiedź:\n{result['answer']}")
            
            # Pokaż cytaty jeśli są
            if result.get("annotations"):
                print(f"\n📎 Cytaty ({len(result['annotations'])}):")
                for ann in result["annotations"]:
                    if hasattr(ann, "url_citation"):
                        print(f"  → {ann.url_citation.title}: {ann.url_citation.url}")
        
        print()
    
    print(f"\n💾 Thread ID (zapisz dla kolejnej sesji): {thread_id}")
    
    # Cleanup
    project_client.agents.delete_agent(agent.id)
    print("🗑️  Agent usunięty")