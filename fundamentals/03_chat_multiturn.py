import os
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

# Klient OpenAI z użyciem API key
openai_client = AzureOpenAI(
    api_version="2024-12-01-preview",
    azure_endpoint=os.environ["AZURE_ENDPOINT"],
    api_key=os.environ["SUBSCRIPTION_KEY"]
)

# Historia konwersacji - to jest serce multi-turn
conversation_history = [
    {"role": "system", "content": "Jesteś mentorem który uczy Azure. Odpowiadasz zwięźle."}
]

def chat(user_message: str) -> tuple[str, object]:
    conversation_history.append({"role": "user", "content": user_message})
    
    response = openai_client.chat.completions.create(
        model=os.environ["MODEL_DEPLOYMENT_NAME"],
        messages=conversation_history
    )
    
    assistant_message = response.choices[0].message.content
    conversation_history.append({"role": "assistant", "content": assistant_message})
    
    return assistant_message, response

# Symulacja rozmowy
print("Użytkownik: Co to jest Foundry Resource?")
answer, _ = chat('Co to jest Foundry Resource?')
print(f"Asystent: {answer}\n")

print("Użytkownik: A czym różni się od Hub?")
answer, _ = chat('A czym różni się od Hub?')
print(f"Asystent: {answer}\n")

print("Użytkownik: Które powinienem wybrać dla nowego projektu?")
answer, response = chat('Które powinienem wybrać dla nowego projektu?')
print(f"Asystent: {answer}\n")

print(f"Liczba wiadomości w historii: {len(conversation_history)}")

print(f"\n--- Zużycie tokenów ---")
print(f"Prompt tokens: {response.usage.prompt_tokens}")
print(f"Completion tokens: {response.usage.completion_tokens}")
print(f"Total tokens: {response.usage.total_tokens}")