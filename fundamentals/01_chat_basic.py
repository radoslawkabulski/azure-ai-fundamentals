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

response = openai_client.chat.completions.create(
    model=os.environ["MODEL_DEPLOYMENT_NAME"],
    messages=[
        {"role": "system", "content": "Jesteś pomocnym asystentem który odpowiada po polsku."},
        {"role": "user", "content": "Co to jest Microsoft Foundry? Odpowiedz w 3 zdaniach."}
    ]
)

print(response.choices[0].message.content)
print(f"\n--- Zużycie tokenów ---")
print(f"Prompt tokens: {response.usage.prompt_tokens}")
print(f"Completion tokens: {response.usage.completion_tokens}")
print(f"Total tokens: {response.usage.total_tokens}")