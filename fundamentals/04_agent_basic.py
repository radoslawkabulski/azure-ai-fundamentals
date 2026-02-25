import os
import time
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import ListSortOrder
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()

# Jeden klient — bezpośrednio na PROJECT_ENDPOINT
agents_client = AgentsClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)

# 1. Utwórz agenta
agent = agents_client.create_agent(
    model=os.environ["MODEL_DEPLOYMENT_NAME"],
    name="azure-mentor",
    instructions="""Jesteś mentorem który uczy Azure Cloud.
    Odpowiadasz konkretnie i technicznie.
    Używasz przykładów z prawdziwych scenariuszy enterprise.
    Odpowiadasz po polsku."""
)
print(f"✅ Agent: {agent.id}")

# 2. Utwórz Thread
thread = agents_client.threads.create()
print(f"✅ Thread: {thread.id}")

# 3. Dodaj wiadomość
agents_client.messages.create(
    thread_id=thread.id,
    role="user",
    content="Wyjaśnij mi czym jest Azure APIM w 3 zdaniach."
)

# 4. Uruchom agenta
run = agents_client.runs.create(
    thread_id=thread.id,
    agent_id=agent.id
)
print(f"🔄 Run: {run.id}, status: {run.status}")

# 5. Polling
while run.status in ["queued", "in_progress"]:
    time.sleep(1)
    run = agents_client.runs.get(thread_id=thread.id, run_id=run.id)
    print(f"   Status: {run.status}")

print(f"✅ Run zakończony: {run.status}")

# 6. Pobierz odpowiedź
messages = agents_client.messages.list(
    thread_id=thread.id,
    order=ListSortOrder.ASCENDING
)

print("\n--- Rozmowa ---")
for msg in messages:
    role = "👤 Użytkownik" if msg.role == "user" else "🤖 Agent"
    for block in msg.content:
        if hasattr(block, "text"):
            print(f"{role}: {block.text.value}\n")

# 7. Cleanup
agents_client.delete_agent(agent.id)
print("🗑️ Agent usunięty")