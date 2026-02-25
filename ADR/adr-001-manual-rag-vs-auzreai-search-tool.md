**ADR-001: Manual RAG vs AzureAISearchTool**

| | Manual RAG | AzureAISearchTool |
|---|---|---|
| Kod | ~100 linii | ~30 linii |
| Kontrola retrieval | Pełna | Ograniczona |
| Cytaty | Ręcznie | Automatycznie |
| Custom filtering | Tak | Tylko przez `filter=` |
| Observability | Musisz dodać | Wbudowana w Foundry |
| Produkcja | Gdy specjalne wymagania | Standard enterprise |

**Decyzja:** W większości enterprise scenariuszy używaj `AzureAISearchTool` — prostszy kod, lepsze cytaty, lepszy observability.