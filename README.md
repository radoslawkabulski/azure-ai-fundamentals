# 🗺️ Plan Nauki: Azure AI Stack (Senior/Expert Level)

## Mapa Technologii — Jak To Się Łączy

```
[Dane] → Azure AI Search (RAG / Foundry IQ)
              ↓
[Modele] → Microsoft Foundry (deploy, manage, evaluate)
              ↓
[Agenci] → Foundry Agent Service + MCP (tools/protokół)
              ↓
[Governance] → AI Gateway (APIM) → security, rate limiting, observability
```

Te 4 tematy to jeden ekosystem. Uczysz się ich **w tej kolejności** — każdy buduje na poprzednim.

---

## 📅 Plan Dzienny (4 tygodnie)

### **TYDZIEŃ 1 — Microsoft Foundry (fundament)**

**Dzień 1-2: Co to jest Foundry i jak działa**
- Czym różni się Foundry project od Hub-based project
- Resource hierarchy: Foundry resource → Project → Agents/Models/Tools
- Konfiguracja środowiska: portal + VS Code Extension

Oficjalna dokumentacja:
- Quickstart: https://learn.microsoft.com/en-us/azure/ai-foundry/quickstarts/get-started-code
- SDK Overview: https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/sdk-overview
- Model deployments: https://learn.microsoft.com/en-us/azure/ai-foundry/foundry-models/how-to/deploy-foundry-models

**Dzień 3-4: Modele i deployments**
- Katalog modeli (OpenAI, Meta, Mistral, itd.)
- PTU vs Pay-as-you-go
- Model evaluation i benchmarking

**Dzień 5-7: Foundry Agent Service**
- Tworzenie pierwszego agenta (Python SDK)
- Built-in tools: Code Interpreter, File Search, Bing Grounding
- Multi-agent patterns: connected agents

Oficjalna dokumentacja:
- Agent Service overview: https://learn.microsoft.com/en-us/azure/ai-foundry/agents/overview
- Threads, Runs, Messages: https://learn.microsoft.com/en-us/azure/ai-foundry/agents/concepts/threads-runs-messages
- Function calling: https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/tools/function-calling
- Quickstart agents: https://learn.microsoft.com/en-us/azure/ai-foundry/agents/quickstart

📌 **Zasób:** https://learn.microsoft.com/en-us/training/paths/develop-ai-agents-on-azure/

---

### **TYDZIEŃ 2 — Azure AI Search + Foundry IQ (RAG)**

**Dzień 8-9: AI Search podstawy**
- Indexy, indexery, skillsets
- Semantic ranking vs full-text
- Vector search i hybrid search

Official documentation:
- Hybrid Search Overview https://learn.microsoft.com/en-us/azure/search/hybrid-search-overview
- Vector Search How-To https://learn.microsoft.com/en-us/azure/search/vector-search-how-to-create-index
- Semantic Ranking https://learn.microsoft.com/en-us/azure/search/semantic-search-overview
- Python SDK README https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme
- RRF Scoring https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking

**Dzień 10-11: RAG Pipeline**
- Połączenie AI Search z Azure OpenAI
- Chunking strategii
- Relevance tuning

Oficjalna dokumentacja:
- Azure AI Search Tool for Agents https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/tools-classic/azure-ai-search-samples?view=foundry-classic
- AIProjectClient — connections https://learn.microsoft.com/en-us/python/api/overview/azure/ai-projects-readme?view=azure-python
- AzureAISearchTool Python https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/tools-classic/azure-ai-search-samples?view=foundry-classic
- RAG Design Patterns https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-solution-design-and-evaluation-guide

**Dzień 12-14: Foundry IQ (Agentic Retrieval)**
- Knowledge bases w Foundry (SharePoint, OneLake, web)
- Jak agenci automatycznie gruntują odpowiedzi
- Porównanie: DIY RAG vs Foundry IQ

---

### **TYDZIEŃ 3 — MCP (Model Context Protocol)**

**Dzień 15-16: MCP koncepty**
- Czym jest MCP i dlaczego zastępuje ad-hoc function calling
- MCP Server vs MCP Client
- Structured context, task states, artifacts

**Dzień 17-18: MCP w Foundry**
- Rejestracja MCP serwerów w Foundry
- Enterprise MCP: authentication, credentials storage
- A2A (Agent-to-Agent) protocol

**Dzień 19-21: Budowanie własnego MCP servera**
- Python SDK dla MCP
- Integracja z Azure Functions (serverless MCP)
- Deploy i governance przez Foundry

📌 **Zasób:** Azure-Samples/AI-Gateway na GitHubie (30+ labs z Jupyter notebooks)

Oficjalna dokumentacja:
- MCP w Foundry Agent Service https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/tools-classic/model-context-protocol?view=foundry-classic
- Kod przykłady MCP https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/tools-classic/model-context-protocol-samples?view=foundry-classic
- FastMCP dokumentacja https://gofastmcp.com/
- MCP oficjalna spec https://modelcontextprotocol.io/
- Build MCP Server na Azure Functions https://learn.microsoft.com/en-us/azure/ai-foundry/mcp/build-your-own-mcp-server?view=foundry
---

### **TYDZIEŃ 4 — AI Gateway (APIM)**

**Dzień 22-23: AI Gateway architektura**
- APIM jako control plane dla AI
- Polityki: token limits, rate limiting, load balancing
- Circuit breaker dla LLM endpoints

**Dzień 24-25: Governance w praktyce**
- PTU + Pay-as-you-go load balancing
- Content Safety policy
- OAuth dla agentów i MCP serverów

**Dzień 26-28: Observability i produkcja**
- Application Insights + Foundry monitoring
- Cost tracking per consumer
- Multi-model routing (fallback chains)

Oficjalna dokumentacja:
- AI gateway capabilities https://learn.microsoft.com/en-us/azure/api-management/genai-gateway-capabilities
- azure-openai-token-limit policy https://learn.microsoft.com/en-us/azure/api-management/azure-openai-token-limit-policy
- llm-emit-token-metric policy https://learn.microsoft.com/en-us/azure/api-management/llm-emit-token-metric-policy
- Semantic caching setup https://learn.microsoft.com/en-us/azure/api-management/azure-openai-enable-semantic-caching
- AI Gateway Labs (GitHub — 30+ przykładów) https://github.com/Azure-Samples/AI-Gateway

---

## 🏗️ Realny Scenariusz — "Enterprise Knowledge Assistant"

**Opis:** Firma ubezpieczeniowa chce zbudować asystenta dla agentów sprzedaży, który:
- Odpowiada na pytania o polisy (RAG po dokumentach)
- Sprawdza status klientów (MCP → integracja z CRM)
- Działa dla 500 agentów równolegle (governance)

**Architektura:**

```
Agent Sales App
      ↓
AI Gateway (APIM)
  ├── Rate limiting: 100 req/min per agent
  ├── Auth: OAuth + Entra ID
  └── Cost tracking per department
      ↓
Microsoft Foundry
  ├── Model: GPT-4o (PTU)
  └── Foundry Agent Service
        ├── Tool 1: Foundry IQ → AI Search (dokumenty polis)
        ├── Tool 2: MCP Server → CRM API (status klientów)
        └── Tool 3: MCP Server → Azure Functions (kalkulacje składek)
```

---

## ✅ Zestaw Zadań Praktycznych

**Tydzień 1:**
1. Utwórz Foundry project i zdeploy GPT-4o mini
2. Zbuduj agenta który odpowiada na pytania o dokumenty (PDF upload)
3. Napisz prosty multi-agent flow: orchestrator → sub-agent

**Tydzień 2:**
1. Utwórz AI Search index z własnych dokumentów
2. Zaimplementuj hybrid search (vector + keyword)
3. Podłącz AI Search do Foundry jako knowledge base

**Tydzień 3:**
1. Uruchom lokalny MCP server (Python)
2. Zdeploy MCP server na Azure Functions
3. Zarejestruj MCP server w Foundry i wywołaj z agenta

**Tydzień 4:**
1. Skonfiguruj APIM przed Foundry endpoint
2. Dodaj token limit policy i przetestuj throttling
3. Skonfiguruj PTU + PAYG load balancing z circuit breakerem

---

## 📚 Kluczowe Zasoby

| Temat | Link |
|-------|------|
| Foundry docs | learn.microsoft.com/azure/ai-foundry |
| AI Agents learning path | learn.microsoft.com/training/paths/develop-ai-agents-on-azure |
| AI Gateway labs (30+) | github.com/Azure-Samples/AI-Gateway |
| AI Search docs | learn.microsoft.com/azure/search |
| AI Gateway docs | learn.microsoft.com/azure/api-management/genai-gateway-capabilities |

Oficjalna dokumentacja:
- Azure AI Evaluation SDK https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/evaluate-sdk?view=foundry-classic
- Built-in evaluators reference https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/evaluation-evaluators/general-purpose-evaluators?view=foundry-classic
- Evaluate() API https://learn.microsoft.com/en-us/azure/ai-foundry/tutorials/copilot-sdk-evaluate?view=foundry-classic
- Agent evaluation https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/agent-evaluate-sdk?view=foundry-classic
- RAG Design Patterns https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-solution-design-and-evaluation-guide