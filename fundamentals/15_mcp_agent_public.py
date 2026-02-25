"""
Ćwiczenie 3: Foundry Agent połączony z publicznym MCP Serverem.

Używamy Microsoft Learn MCP Server — publiczny endpoint który
eksponuje narzędzia do przeszukiwania dokumentacji Microsoft.
URL: https://learn.microsoft.com/api/mcp

Ten serwer nie wymaga autentykacji — idealny do nauki.

W produkcji: Twój serwer z Ćwiczenia 1 musiałby być hostowany
na Azure Container Apps z publicznym HTTPS endpoint.

Wymagania: az login + PROJECT_ENDPOINT w .env
"""

import os
import time
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import (
    McpTool,
    RequiredMcpToolCall,
    SubmitToolApprovalAction,
    ToolApproval,
    ListSortOrder,
)

load_dotenv()

# ─── KLIENT ────────────────────────────────────────────────────────────────

project_client = AgentsClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)


def create_mcp_agent():
    """
    Tworzy agenta z narzędziem MCP podłączonym do Microsoft Learn.
    
    McpTool przyjmuje:
    - server_label: unikalny identyfikator serwera w kontekście agenta
    - server_url: endpoint MCP serwera (musi być HTTPS i publicznie dostępny)
    - allowed_tools: opcjonalna lista narzędzi (None = wszystkie dostępne)
    """
    
    # Konfiguracja narzędzia MCP
    mcp_tool = McpTool(
        server_label="microsoft_learn",
        server_url="https://learn.microsoft.com/api/mcp",
        allowed_tools=["microsoft_docs_search"],  # Tylko to narzędzie
    )
    
    print(f"🔧 MCP Server: {mcp_tool.server_label}")
    print(f"   URL: {mcp_tool.server_url}")
    print(f"   Narzędzia: {mcp_tool.allowed_tools}")
    
    # Utwórz agenta — tools=mcp_tool.definitions rejestruje narzędzia MCP
    agent = project_client.create_agent(
        model=os.environ["MODEL_DEPLOYMENT_NAME"],
        name="azure-docs-assistant",
        instructions="""Jesteś ekspertem od dokumentacji Microsoft Azure.
        
Używaj narzędzia microsoft_docs_search do wyszukiwania aktualnej dokumentacji.
ZAWSZE przeszukaj dokumentację zanim odpiszesz — nie polegaj tylko na swojej wiedzy.
Cytuj źródła: link do docs.microsoft.com lub learn.microsoft.com.
Odpowiadaj po polsku, ale zachowaj angielskie nazwy techniczne (APIM, AKS, MCP).
Bądź konkretny — podawaj przykłady konfiguracji gdy to możliwe.""",
        tools=mcp_tool.definitions,
    )
    
    print(f"\n✅ Agent: {agent.id} ({agent.name})")
    return agent, mcp_tool


def run_with_mcp_approval(agent_id: str, thread_id: str, mcp_tool: McpTool) -> str:
    """
    Uruchamia agenta z obsługą MCP approval workflow.
    
    MCP APPROVAL — ważna koncepcja:
    Domyślnie Foundry wymaga zatwierdzenia każdego wywołania MCP tool.
    Możesz to zmienić przez set_approval_mode("never").
    
    Approval workflow:
    1. Agent chce wywołać MCP tool → run.status = "requires_action"
    2. Twój kod patrzy na tool_calls — jakie narzędzie, jakie argumenty
    3. Zatwierdzasz (approve=True) lub odrzucasz (approve=False)
    4. Agent kontynuuje z wynikiem
    
    W tym przykładzie: auto-approve wszystko (approve=True zawsze).
    W produkcji: mógłbyś np. blokować create_incident bez ręcznego potwierdzenia.
    """
    
    # set_approval_mode("never") — wyłącza wymóg zatwierdzania
    # Zakomentuj żeby zobaczyć approval flow w akcji
    mcp_tool.set_approval_mode("never")
    
    # KLUCZOWE: tool_resources przekazujemy przy każdym run — nie przy tworzeniu agenta
    # Tu przekazujesz headers autentykacyjne (dla Microsoft Learn: brak wymagań)
    run = project_client.runs.create(
        thread_id=thread_id,
        agent_id=agent_id,
        tool_resources=mcp_tool.resources
    )
    
    print(f"   Run ID: {run.id}")
    
    # Polling z obsługą requires_action
    while run.status in ["queued", "in_progress", "requires_action"]:
        time.sleep(1)
        run = project_client.runs.get(
            thread_id=thread_id,
            run_id=run.id
        )
        print(f"   Status: {run.status}")
        
        # Jeśli approval wymagany (gdy approval_mode != "never")
        if run.status == "requires_action" and isinstance(
            run.required_action, SubmitToolApprovalAction
        ):
            tool_calls = run.required_action.submit_tool_approval.tool_calls
            
            approvals = []
            for call in tool_calls:
                if isinstance(call, RequiredMcpToolCall):
                    print(f"   ✋ Approval wymagany: {call.name}({call.arguments[:100]}...)")
                    
                    # Tutaj możesz dodać custom logikę zatwierdzania
                    # np. zawsze odrzucaj "delete_" operations
                    should_approve = not call.name.startswith("delete_")
                    
                    approvals.append(ToolApproval(
                        tool_call_id=call.id,
                        approve=should_approve,
                        headers=mcp_tool.headers,  # Przekaż headers autentykacyjne
                    ))
                    
                    if should_approve:
                        print(f"   ✅ Zatwierdzone: {call.name}")
                    else:
                        print(f"   ❌ Odrzucone: {call.name} (delete operations blocked)")
            
            if approvals:
                run = project_client.runs.submit_tool_outputs(
                    thread_id=thread_id,
                    run_id=run.id,
                    tool_approvals=approvals
                )
    
    if run.status == "failed":
        return f"❌ Run failed: {run.last_error}"
    
    return run.status


def ask_with_mcp(agent, mcp_tool: McpTool, question: str, thread_id: str = None) -> tuple:
    """Zadaje pytanie agentowi używającemu MCP tools."""
    
    if thread_id is None:
        thread = project_client.threads.create()
        thread_id = thread.id
    
    project_client.messages.create(
        thread_id=thread_id,
        role="user",
        content=question
    )
    
    print(f"\n⚙️  Przetwarzam z MCP: '{question[:60]}...'")
    
    status = run_with_mcp_approval(agent.id, thread_id, mcp_tool)
    
    messages = project_client.messages.list(
        thread_id=thread_id,
        order=ListSortOrder.DESCENDING
    )
    
    for msg in messages:
        if msg.role == "assistant":
            text = ""
            for block in msg.content:
                if hasattr(block, "text"):
                    text += block.text.value
            return text, thread_id
    
    return "Brak odpowiedzi", thread_id


# ─── DEMONSTRACJA ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    
    agent, mcp_tool = create_mcp_agent()
    
    print("\n" + "="*60)
    print("🧠 AZURE DOCS ASSISTANT (z MCP: Microsoft Learn)")
    print("="*60)
    
    pytania = [
        "Czym jest Azure API Management i do czego służy rate limiting?",
        "Jakie są najnowsze możliwości Azure AI Search w zakresie vector search?",
        "Jak skonfigurować managed identity dla AKS klastra?",
    ]
    
    thread_id = None
    
    for i, pytanie in enumerate(pytania, 1):
        print(f"\n[{i}/3] Pytanie: {pytanie}")
        print("-" * 50)
        
        odpowiedz, thread_id = ask_with_mcp(agent, mcp_tool, pytanie, thread_id)
        print(f"\n🤖 Odpowiedź:\n{odpowiedz}")
        print()
    
    # Cleanup
    project_client.delete_agent(agent.id)
    print("\n🗑️  Agent usunięty")
    print(f"💾 Thread ID: {thread_id}")
# ```

# ---

# ## 🏢 Scenariusz Enterprise — MCP w architekturze platformy
# ```
# ENTERPRISE MCP ECOSYSTEM — jak to wygląda docelowo:

# ┌─────────────────────────────────────────────────────────────────┐
# │                   FOUNDRY AGENT SERVICE                         │
# │                                                                 │
# │   Platform Engineering Agent                                    │
# │   ┌──────────────────────────────────────────────────────────┐  │
# │   │ tools:                                                   │  │
# │   │  - MCP: platform-tools (Twój serwer → Azure Functions)   │  │
# │   │  - MCP: github (GitHub MCP Server)                       │  │
# │   │  - MCP: microsoft-learn (docs search)                    │  │
# │   │  - AzureAISearchTool (knowledge base)                    │  │
# │   │  - FunctionTool (custom calculations)                    │  │
# │   └──────────────────────────────────────────────────────────┘  │
# └─────────────────────────────────────────────────────────────────┘

# Jeden agent, wiele źródeł wiedzy i możliwości akcji.
# Użytkownik pyta: "Czy mamy jakieś P2 incydenty i co mówi runbook?"
# Agent:
#   1. Sprawdza incydenty → MCP: platform-tools.get_incidents()
#   2. Szuka w knowledge base → AzureAISearchTool (runbook docs)
#   3. Odpowiada z danymi z obu źródeł + cytaty