import os
import time
import json
from azure.ai.agents import AgentsClient
from azure.identity import DefaultAzureCredential
from azure.ai.agents.models import (
    FunctionTool,
    ToolSet,
    ListSortOrder,
    RunStatus
)
from dotenv import load_dotenv

load_dotenv()

# ─── 1. ZDEFINIUJ FUNKCJE (to są "narzędzia" agenta) ───────────────────────

def get_azure_service_info(service_name: str) -> str:
    """
    Zwraca informacje o serwisie Azure.

    :param service_name: Nazwa serwisu Azure (np. 'APIM', 'AKS', 'Foundry')
    :return: JSON z informacjami o serwisie
    """
    # W prawdziwym scenariuszu: zapytanie do API, bazy danych, itd.
    services = {
        "APIM": {
            "full_name": "Azure API Management",
            "category": "Integration",
            "pricing_tier": "Developer, Basic, Standard, Premium",
            "sla": "99.95% (Standard+)",
            "use_case": "Centralny gateway dla API"
        },
        "AKS": {
            "full_name": "Azure Kubernetes Service",
            "category": "Containers",
            "pricing_tier": "Free control plane, pay for nodes",
            "sla": "99.95% (Uptime SLA)",
            "use_case": "Zarządzany Kubernetes"
        },
        "Foundry": {
            "full_name": "Microsoft Foundry",
            "category": "AI Platform",
            "pricing_tier": "Pay-per-token (Standard) lub PTU",
            "sla": "99.9%",
            "use_case": "Enterprise AI development platform"
        }
    }

    service_key = service_name.upper()
    if service_key in services:
        return json.dumps(services[service_key], ensure_ascii=False)
    return json.dumps({"error": f"Serwis '{service_name}' nie znaleziony"})


def calculate_monthly_cost(service_name: str, usage_amount: float, unit: str) -> str:
    """
    Kalkuluje miesięczny koszt serwisu Azure.

    :param service_name: Nazwa serwisu (np. 'gpt-4o-mini', 'AKS')
    :param usage_amount: Ilość użycia
    :param unit: Jednostka (np. 'tokens_million', 'nodes', 'hours')
    :return: JSON z kalkulacją kosztu w USD
    """
    # Uproszczone cenniki
    pricing = {
        "gpt-4o-mini": {
            "tokens_million": {"input": 0.15, "output": 0.60}
        },
        "gpt-4o": {
            "tokens_million": {"input": 2.50, "output": 10.00}
        },
        "AKS": {
            "nodes": {"per_node_per_hour": 0.10}
        }
    }

    result = {"service": service_name, "usage": usage_amount, "unit": unit}

    if service_name in pricing and unit in pricing[service_name]:
        rates = pricing[service_name][unit]
        if "per_node_per_hour" in rates:
            monthly = usage_amount * rates["per_node_per_hour"] * 24 * 30
            result["monthly_cost_usd"] = round(monthly, 2)
        elif "input" in rates:
            # Zakładamy 70% input, 30% output
            monthly = usage_amount * (rates["input"] * 0.7 + rates["output"] * 0.3)
            result["monthly_cost_usd"] = round(monthly, 2)
        result["note"] = "Szacunkowy koszt"
    else:
        result["error"] = "Brak danych cenowych"

    return json.dumps(result, ensure_ascii=False)


# ─── 2. ZAREJESTRUJ FUNKCJE W TOOLSET ──────────────────────────────────────

# FunctionTool parsuje docstrings żeby zbudować schemat JSON dla modelu
functions = FunctionTool(functions=[get_azure_service_info, calculate_monthly_cost])
toolset = ToolSet()
toolset.add(functions)

agents_client = AgentsClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential()
)

# ─── 3. UTWÓRZ AGENTA Z NARZĘDZIAMI ────────────────────────────────────────

agent = agents_client.create_agent(
    model=os.environ["MODEL_DEPLOYMENT_NAME"],
    name="azure-cost-advisor",
    instructions="""Jesteś doradcą kosztów Azure.
    Możesz sprawdzać informacje o serwisach i kalkulować koszty.
    Zawsze używaj dostępnych narzędzi do pobrania dokładnych danych.
    Podawaj koszty w USD z wyjaśnieniem.""",
    toolset=toolset
)
print(f"✅ Agent z narzędziami: {agent.id}")

thread = agents_client.threads.create()

# ─── 4. URUCHOM Z OBSŁUGĄ FUNCTION CALLING ─────────────────────────────────

def run_with_function_handling(agents_client, thread_id, agent_id, user_message, toolset):
    """Uruchamia agenta i obsługuje wywołania funkcji."""

    agents_client.messages.create(
        thread_id=thread_id,
        role="user",
        content=user_message
    )

    run = agents_client.runs.create(thread_id=thread_id, agent_id=agent_id)
    print(f"\n🔄 Run: {run.id}")

    while run.status in ["queued", "in_progress", "requires_action"]:
        time.sleep(1)
        run = agents_client.runs.get(thread_id=thread_id, run_id=run.id)
        print(f"   Status: {run.status}")

        if run.status == RunStatus.REQUIRES_ACTION:
            # Agent chce wywołać funkcję
            required_action = run.required_action
            tool_calls = required_action.submit_tool_outputs.tool_calls

            tool_outputs = []
            for tool_call in tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments)
                print(f"   🔧 Agent wywołuje: {fn_name}({fn_args})")

                # TY wywołujesz funkcję (nie agent!)
                if fn_name == "get_azure_service_info":
                    result = get_azure_service_info(**fn_args)
                elif fn_name == "calculate_monthly_cost":
                    result = calculate_monthly_cost(**fn_args)
                else:
                    result = json.dumps({"error": "Nieznana funkcja"})

                print(f"   📤 Wynik: {result[:100]}...")
                tool_outputs.append({
                    "tool_call_id": tool_call.id,
                    "output": result
                })

            # Odeślij wyniki do agenta
            run = agents_client.runs.submit_tool_outputs(
                thread_id=thread_id,
                run_id=run.id,
                tool_outputs=tool_outputs
            )

    # Pobierz odpowiedź
    messages = agents_client.messages.list(thread_id=thread_id, order=ListSortOrder.DESCENDING)
    for msg in messages:
        if msg.role == "assistant":
            for block in msg.content:
                if hasattr(block, 'text'):
                    return block.text.value
    return None

# ─── 5. TESTUJ ──────────────────────────────────────────────────────────────

pytania = [
    "Powiedz mi coś o Azure APIM i policz koszt jeśli używam 50 milionów tokenów gpt-4o-mini miesięcznie.",
    "A ile kosztowałoby to samo z gpt-4o?",
]

for pytanie in pytania:
    print(f"\n👤 Użytkownik: {pytanie}")
    odpowiedz = run_with_function_handling(
        agents_client, thread.id, agent.id, pytanie, toolset
    )
    print(f"\n🤖 Agent: {odpowiedz}")
    print("=" * 60)

agents_client.delete_agent(agent.id)