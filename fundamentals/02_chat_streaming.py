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

print("Odpowiedź (streaming): ", end="", flush=True)

stream = openai_client.chat.completions.create(
    model=os.environ["MODEL_DEPLOYMENT_NAME"],
    messages=[
        {"role": "system", "content": "Jesteś ekspertem od Azure."},
        {"role": "user", "content": "Wyjaśnij różnicę między Standard a PTU deployment w 5 punktach."}
    ],
    stream=True,
    stream_options={"include_usage": True}
)

usage_info = None
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
    if hasattr(chunk, 'usage') and chunk.usage:
        usage_info = chunk.usage

print("\n\nStreaming zakończony!")

if usage_info:
    print(f"\n--- Zużycie tokenów ---")
    print(f"Prompt tokens: {usage_info.prompt_tokens}")
    print(f"Completion tokens: {usage_info.completion_tokens}")
    print(f"Total tokens: {usage_info.total_tokens}")