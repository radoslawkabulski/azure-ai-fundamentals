1. Dlaczego Foundry SDK używa DefaultAzureCredential zamiast API key? Jakie to ma implikacje w enterprise?
2. Gdzie jest przechowywana historia rozmowy w 03_chat_multiturn.py? Co się z nią stanie po restarcie programu?
3. Jaki jest limit tokenów dla gpt-4o-mini? Jak to wpływa na długość możliwej historii?
4. Dlaczego agent NIE może sam wywołać Twojej funkcji? Co by się stało gdyby mógł?
5. Thread ID możesz zapisać w bazie danych i wrócić do rozmowy za tydzień. Jakie problemy może to powodować w enterprise (RODO, retencja danych, koszty)?
6. W Ćwiczeniu 3 Run ma 10-minutowy timeout na function calling. Jak byś obsłużył funkcję która trwa 15 minut (np. generowanie raportu)?
7. HNSW vs eKNN — HNSW to approximate nearest neighbor (ANN), eKNN to exhaustive (dokładny). Kiedy użyjesz eKNN mimo że jest wolniejszy?
8. Semantic Ranker jest billable (darmowe 1000 query/mies w Basic, potem płatne). W jakim scenariuszu zrezygnowałbyś z semantic rankingu na produkcji?
9. Embedding model musi być spójny — jeśli zindeksowałeś dokumenty modelem text-embedding-3-small, ale query wykonujesz modelem text-embedding-ada-002, wyniki będą złe. Jak zarządzisz tym w enterprise gdzie indeks żyje latami?
10. Chunk size i overlap — W Dniu 3 nasze "dokumenty" to kilka zdań. W produkcji dokument ma 5000 słów. Dlaczego za duże chunki są złe? Za małe? Jaka jest złota zasada?
11. Top-k = 5 — Wzięliśmy 5 dokumentów jako kontekst. Co się stanie przy top-k = 20? Jakie ryzyko przy za dużym top-k? Jakie przy za małym?
12. Thread persistence i GDPR — Thread w Foundry przechowuje historię rozmowy w chmurze. Co to oznacza dla danych wrażliwych? Jak zarządzasz retention policy?
13. Hallucination guard — W system prompt piszemy "odpowiadaj TYLKO na podstawie kontekstu". Czy to wystarczy? Co jeszcze możesz zrobić żeby zminimalizować ryzyko hallucinations?
14. Security i MCP approval — dlaczego domyślnie Foundry wymaga zatwierdzania każdego wywołania MCP? W jakim scenariuszu enterprise NIE wyłączyłbyś approval mode nawet kosztem wygody?
15. Headers per-run — zauważ że tool_resources (z headerami) przekazujesz przy każdym run, nie przy tworzeniu agenta. Dlaczego? Co to mówi o bezpieczeństwie i rotacji kluczy?
16. MCP vs OpenAPI — Foundry ma też OpenAPI tool. Kiedy wolisz MCP, a kiedy OpenAPI spec? Co jest trudniejszego w utrzymaniu każdego z podejść?
17. Lokalny vs zdalny serwer — Twój serwer z Ćwiczenia 1 działa lokalnie. Foundry wymaga publicznego endpoint. Co byłyby 3 główne zmiany przy przenoszeniu go na Azure Functions? (pomyśl o autentykacji, HTTPS, monitoringu)
18. score-threshold w semantic cache — ustawiasz 0.05 (domyślne). Kiedy obniżyłbyś do 0.02? Kiedy podwyższył do 0.10? Jakie są ryzyka przy każdym wyborze w kontekście enterprise knowledge assistant?
19. estimate-prompt-tokens="true" — APIM szacuje tokeny promptu przed wysłaniem do OpenAI. To może skutkować odrzuceniem requestu który tak naprawdę by się zmieścił. Kiedy ustawisz false mimo że to generuje więcej wywołań do backendu?
20. vary-by w semantic cache — używasz vary-by subscription ID. Co się stanie jeśli usuniesz ten vary-by? Czy chcesz żeby team-data mógł dostać w cache odpowiedź wygenerowaną dla team-frontend? Jakie dane biznesowe mogłoby to ujawnić?
21. PTU vs Pay-as-you-go w load balancer — dlaczego PTU powinno być priority=1 (używaj najpierw) a PAYG priority=2 (fallback)? Co się dzieje finansowo jeśli odwrócisz tę kolejność?
22. Separation of concerns — agent wie za dużo: CRM + dokumenty polis + kalkulacje. W prawdziwej architekturze enterprise rozbiłbyś to na osobne agenty (orchestrator pattern). Kiedy jeden agent z wieloma narzędziami jest OK, a kiedy potrzebujesz multi-agent?
23. Ewaluacja Groundedness < 3 — co to konkretnie oznacza dla biznesu ubezpieczeniowego? Jakie ryzyko prawne i finansowe niesie agent który "wymyśla" warunki polis?
24. MCP na localhost — w tym ćwiczeniu MCP server jest na localhost:8001. W produkcji musi być publicznie dostępny (Azure Functions). Jakie 3 warstwy bezpieczeństwa dodałbyś do tego endpointu zanim wystawisz go publicznie?
25. Semantic cache i APIM — pytanie "Co obejmuje OC?" będzie zadawane przez 500 agentów. Jak to wpływa na wartość semantic cache? Jakie pytania prawdopodobnie trafią w cache a jakie nie (wskazówka: pytania z ID klienta)?