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

def run_agent_on_thread(agents_client, thread_id, agent_id, user_message):
    """Helper: dodaj wiadomość i poczekaj na odpowiedź."""
    # Dodaj wiadomość
    agents_client.messages.create(
        thread_id=thread_id,
        role="user",
        content=user_message
    )

    # Uruchom agenta
    run = agents_client.runs.create(thread_id=thread_id, agent_id=agent_id)

    # Czekaj na zakończenie
    while run.status in ["queued", "in_progress"]:
        time.sleep(1)
        run = agents_client.runs.get(thread_id=thread_id, run_id=run.id)

    if run.status == "failed":
        print(f"❌ Run failed: {run.last_error}")
        return None

    # Zwróć ostatnią wiadomość agenta
    messages = agents_client.messages.list(thread_id=thread_id, order=ListSortOrder.DESCENDING)
    for msg in messages:
        if msg.role == "assistant":
            for content_block in msg.content:
                if hasattr(content_block, 'text'):
                    return content_block.text.value
    return None

# Utwórz agenta raz
agent = agents_client.create_agent(
    model=os.environ["MODEL_DEPLOYMENT_NAME"],
    name="azure-quiz-master",
    instructions="""Jesteś egzaminatorem Azure który przeprowadza quiz.
    Zadajesz pytania jedno po drugim.
    Oceniasz odpowiedzi i dajesz krótki feedback.
    Pamiętasz wszystkie poprzednie pytania i odpowiedzi w tej sesji.
    Odpowiadasz po polsku."""
)

# Utwórz thread — JEDEN thread przez całą rozmowę
thread = agents_client.threads.create()
print(f"📝 Sesja quizu: {thread.id}")
print("=" * 50)

# Symulacja quizu wieloturowego
pytania = [
    "Zacznij quiz od pierwszego pytania o Azure APIM.",
    "Moja odpowiedź: Azure APIM to brama API która zarządza ruchem. Czy dobrze?",
    "Zadaj mi trudniejsze pytanie o polityki w APIM.",
]

for pytanie in pytania:
    print(f"👤 Użytkownik: {pytanie}")
    odpowiedz = run_agent_on_thread(agents_client, thread.id, agent.id, pytanie)
    print(f"🤖 Agent: {odpowiedz}")
    print("-" * 50)

# WAŻNE: Thread.id możesz zapisać do bazy danych
# i kontynuować rozmowę za godzinę, dzień, tydzień
print(f"\n💾 Zapisz ten Thread ID aby kontynuować quiz później: {thread.id}")

agents_client.delete_agent(agent.id)