"""
Ćwiczenie 1: MCP Server dla Platform Engineering.

Scenariusz enterprise: Twój zespół platform engineering zarządza:
- Azure APIM (ruch API, polityki, subskrypcje)
- AKS klastrami (health, workloady, namespace)
- Incydentami (tworzenie, status, eskalacja)
- Kosztami (report per team, anomalie)

Ten serwer eksponuje te możliwości przez MCP — 
dowolny klient (Foundry Agent, Claude Desktop, VS Code) może ich użyć.

Uruchomienie lokalne:
  python 13_mcp_server_platform.py
  → serwer nasłuchuje na http://localhost:8000/mcp

W produkcji: hostuj na Azure Container Apps (expose HTTPS endpoint)
"""

import json
import random
import sys
from datetime import datetime, timedelta
from fastmcp import FastMCP

sys.stdout.reconfigure(encoding="utf-8")

# ─── INICJALIZACJA SERWERA ────────────────────────────────────────────────
# Nazwa serwera pojawia się w narzędziach klienta
mcp = FastMCP(
    name="platform-engineering-tools",
    instructions="""Jesteś połączony z narzędziami Platform Engineering.
    Możesz sprawdzać status Azure APIM, AKS klastrów, zarządzać incydentami
    i monitorować koszty. Używaj narzędzi aby udzielać dokładnych odpowiedzi
    opartych na aktualnych danych z systemu."""
)


# ═══════════════════════════════════════════════════════════════════════════
# TOOLS — agent wywołuje te funkcje (mogą mieć efekty uboczne)
# ═══════════════════════════════════════════════════════════════════════════

@mcp.tool
def get_apim_health(
    environment: str = "production"
) -> dict:
    """
    Pobiera status zdrowia Azure API Management.
    
    Sprawdza availability, latency, error rate i aktywne subskrypcje.
    Użyj gdy chcesz wiedzieć czy APIM działa poprawnie.
    
    Args:
        environment: Środowisko do sprawdzenia: 'production', 'staging', 'dev'
    
    Returns:
        Dict z metrykami zdrowia APIM
    """
    # W produkcji: wywołanie Azure Monitor API / APIM Management API
    # Symulacja realistycznych danych
    
    health_data = {
        "production": {
            "status": "healthy",
            "availability_pct": 99.94,
            "avg_latency_ms": 142,
            "error_rate_pct": 0.12,
            "active_subscriptions": 847,
            "requests_per_minute": 12453,
            "gateway_url": "https://apim-prod.azure-api.net",
            "region": "swedencentral",
        },
        "staging": {
            "status": "degraded",
            "availability_pct": 98.71,
            "avg_latency_ms": 289,
            "error_rate_pct": 1.83,
            "active_subscriptions": 23,
            "requests_per_minute": 156,
            "gateway_url": "https://apim-staging.azure-api.net",
            "region": "swedencentral",
        },
        "dev": {
            "status": "healthy",
            "availability_pct": 99.10,
            "avg_latency_ms": 95,
            "error_rate_pct": 0.45,
            "active_subscriptions": 8,
            "requests_per_minute": 34,
            "gateway_url": "https://apim-dev.azure-api.net",
            "region": "swedencentral",
        }
    }
    
    if environment not in health_data:
        return {"error": f"Nieznane środowisko: {environment}. Użyj: production, staging, dev"}
    
    result = health_data[environment]
    result["environment"] = environment
    result["checked_at"] = datetime.utcnow().isoformat() + "Z"
    
    # Dodaj ocenę zdrowia
    if result["error_rate_pct"] > 1.0:
        result["recommendation"] = "UWAGA: Wysoki error rate. Sprawdź logi APIM i backend health."
    elif result["avg_latency_ms"] > 200:
        result["recommendation"] = "Podwyższona latency. Sprawdź backend service performance."
    else:
        result["recommendation"] = "Wszystkie metryki w normie."
    
    return result


@mcp.tool
def get_aks_cluster_status(
    cluster_name: str = "aks-platform-prod"
) -> dict:
    """
    Pobiera status AKS klastra: węzły, namespace, workloady.
    
    Sprawdza czy klaster jest dostępny, ile węzłów jest gotowych
    i które workloady mogą mieć problemy.
    
    Args:
        cluster_name: Nazwa klastra AKS (np. 'aks-platform-prod', 'aks-platform-dev')
    
    Returns:
        Dict ze statusem klastra i listą potencjalnych problemów
    """
    clusters = {
        "aks-platform-prod": {
            "status": "Running",
            "kubernetes_version": "1.31.2",
            "node_pools": [
                {"name": "system", "vm_size": "Standard_D4s_v3", "count": 3, "ready": 3},
                {"name": "workload", "vm_size": "Standard_D8s_v3", "count": 5, "ready": 5},
                {"name": "gpu", "vm_size": "Standard_NC6s_v3", "count": 2, "ready": 1},
            ],
            "namespaces": ["default", "platform-tools", "monitoring", "ingress-nginx", "cert-manager"],
            "total_pods": 187,
            "running_pods": 184,
            "pending_pods": 2,
            "failed_pods": 1,
        },
        "aks-platform-dev": {
            "status": "Running",
            "kubernetes_version": "1.31.2",
            "node_pools": [
                {"name": "system", "vm_size": "Standard_D2s_v3", "count": 3, "ready": 3},
                {"name": "workload", "vm_size": "Standard_D4s_v3", "count": 2, "ready": 2},
            ],
            "namespaces": ["default", "development", "testing"],
            "total_pods": 43,
            "running_pods": 43,
            "pending_pods": 0,
            "failed_pods": 0,
        }
    }
    
    if cluster_name not in clusters:
        available = list(clusters.keys())
        return {"error": f"Klaster '{cluster_name}' nie znaleziony. Dostępne: {available}"}
    
    result = clusters[cluster_name]
    result["cluster_name"] = cluster_name
    result["checked_at"] = datetime.utcnow().isoformat() + "Z"
    
    # Analiza problemów
    issues = []
    for pool in result["node_pools"]:
        if pool["ready"] < pool["count"]:
            not_ready = pool["count"] - pool["ready"]
            issues.append(f"Node pool '{pool['name']}': {not_ready} węzłów nie gotowych")
    
    if result["failed_pods"] > 0:
        issues.append(f"{result['failed_pods']} pod(ów) w stanie Failed")
    
    if result["pending_pods"] > 3:
        issues.append(f"{result['pending_pods']} pod(ów) w stanie Pending — możliwy brak zasobów")
    
    result["issues"] = issues if issues else []
    result["health"] = "degraded" if issues else "healthy"
    
    return result


@mcp.tool
def create_incident(
    title: str,
    description: str,
    severity: str,
    affected_service: str,
    team: str = "platform-engineering"
) -> dict:
    """
    Tworzy nowy incydent w systemie zarządzania incydentami.
    
    Używaj gdy zidentyfikujesz problem wymagający natychmiastowej akcji.
    Incydent zostanie przypisany do odpowiedniego on-call engineera.
    
    Args:
        title: Krótki tytuł incydentu (max 100 znaków)
        description: Szczegółowy opis problemu i dotychczasowe obserwacje
        severity: Poziom krytyczności: 'P1' (krytyczny), 'P2' (wysoki), 'P3' (średni)
        affected_service: Nazwa dotkniętej usługi (np. 'APIM-prod', 'AKS-prod', 'AI-Search')
        team: Zespół odpowiedzialny (domyślnie 'platform-engineering')
    
    Returns:
        Dict z ID incydentu i informacjami o przypisaniu
    """
    valid_severities = ["P1", "P2", "P3"]
    if severity not in valid_severities:
        return {"error": f"Nieprawidłowa severity: {severity}. Użyj: {valid_severities}"}
    
    # W produkcji: wywołanie PagerDuty API lub ServiceNow API
    incident_id = f"INC-{random.randint(10000, 99999)}"
    
    on_call_map = {
        "P1": "jan.kowalski@firma.com (primary) + michal.nowak@firma.com (backup)",
        "P2": "anna.wisniewska@firma.com",
        "P3": "Queue: platform-engineering-tickets",
    }
    
    response_time_map = {
        "P1": "15 minut",
        "P2": "1 godzina", 
        "P3": "4 godziny",
    }
    
    result = {
        "incident_id": incident_id,
        "status": "created",
        "title": title,
        "severity": severity,
        "affected_service": affected_service,
        "team": team,
        "assigned_to": on_call_map[severity],
        "expected_response": response_time_map[severity],
        "created_at": datetime.utcnow().isoformat() + "Z",
        "war_room_url": f"https://teams.microsoft.com/incident/{incident_id}",
        "dashboard_url": f"https://monitor.firma.com/incidents/{incident_id}",
    }
    
    if severity == "P1":
        result["alert"] = "🚨 P1 INCYDENT — War room aktywowany, stakeholderzy powiadomieni"
    
    return result


@mcp.tool
def get_cost_report(
    team: str,
    period: str = "current_month"
) -> dict:
    """
    Pobiera raport kosztów Azure dla konkretnego zespołu.
    
    Pokazuje wydatki per serwis i porównanie z poprzednim miesiącem.
    Użyj podczas planowania budżetu lub analizy anomalii kosztów.
    
    Args:
        team: Nazwa zespołu (np. 'platform-engineering', 'data-team', 'frontend')
        period: Okres: 'current_month', 'last_month', 'last_90_days'
    
    Returns:
        Dict z raportem kosztów w USD
    """
    # W produkcji: Azure Cost Management API
    base_costs = {
        "platform-engineering": {
            "AKS": 3240.50,
            "APIM": 890.20,
            "Azure AI Search": 375.00,
            "Microsoft Foundry": 1240.80,
            "Storage": 145.30,
            "Networking": 234.60,
        },
        "data-team": {
            "Azure Databricks": 5670.00,
            "Azure Synapse": 2340.00,
            "Storage": 890.50,
            "Networking": 120.30,
        },
        "frontend": {
            "Azure Static Web Apps": 45.00,
            "Azure CDN": 230.40,
            "Application Insights": 89.20,
        }
    }
    
    if team not in base_costs:
        available = list(base_costs.keys())
        return {"error": f"Zespół '{team}' nie znaleziony. Dostępne: {available}"}
    
    services = base_costs[team]
    total = sum(services.values())
    
    # Symulacja trendu
    multipliers = {
        "current_month": 1.0,
        "last_month": 0.87,
        "last_90_days": 2.71
    }
    
    multiplier = multipliers.get(period, 1.0)
    
    result = {
        "team": team,
        "period": period,
        "total_usd": round(total * multiplier, 2),
        "breakdown_usd": {k: round(v * multiplier, 2) for k, v in services.items()},
        "currency": "USD",
        "report_date": datetime.utcnow().isoformat() + "Z",
    }
    
    if period == "current_month":
        last_month_total = total * 0.87
        change_pct = ((total - last_month_total) / last_month_total) * 100
        result["vs_last_month_pct"] = round(change_pct, 1)
        
        if change_pct > 20:
            result["alert"] = f"⚠️ Koszty wzrosły o {change_pct:.1f}% vs poprzedni miesiąc. Zalecana analiza."
        elif change_pct < -10:
            result["alert"] = f"✅ Koszty spadły o {abs(change_pct):.1f}% vs poprzedni miesiąc."
    
    return result


@mcp.tool
def list_apim_apis(
    environment: str = "production",
    status_filter: str = "all"
) -> dict:
    """
    Listuje API opublikowane w Azure API Management.
    
    Pokazuje dostępne API, ich wersje i status.
    
    Args:
        environment: Środowisko: 'production', 'staging', 'dev'
        status_filter: Filtr statusu: 'all', 'active', 'deprecated'
    
    Returns:
        Dict z listą API i ich metadanymi
    """
    apis = [
        {"name": "Platform API", "version": "v3.2", "status": "active", "calls_today": 45231},
        {"name": "User Management API", "version": "v2.0", "status": "active", "calls_today": 12847},
        {"name": "Notification API", "version": "v1.5", "status": "active", "calls_today": 8934},
        {"name": "Legacy Auth API", "version": "v1.0", "status": "deprecated", "calls_today": 234},
        {"name": "Reports API", "version": "v2.1", "status": "active", "calls_today": 3456},
        {"name": "Webhook API", "version": "v1.0", "status": "deprecated", "calls_today": 0},
    ]
    
    if status_filter != "all":
        apis = [a for a in apis if a["status"] == status_filter]
    
    return {
        "environment": environment,
        "total_apis": len(apis),
        "apis": apis,
        "checked_at": datetime.utcnow().isoformat() + "Z",
    }


# ═══════════════════════════════════════════════════════════════════════════
# RESOURCES — dane tylko do odczytu, agent je czyta jak "pliki"
# ═══════════════════════════════════════════════════════════════════════════

@mcp.resource("platform://runbooks/incident-response")
def get_incident_runbook() -> str:
    """Runbook procedury obsługi incydentów P1/P2."""
    return """
# INCIDENT RESPONSE RUNBOOK — Platform Engineering

## P1 (Krytyczny — SLA 15 min response)
1. T+0: Alert w PagerDuty → bridge call automatyczny
2. T+5: Initial triage — sprawdź APIM health, AKS status, Error rate
3. T+15: Komunikat do stakeholderów (Teams #incidents)
4. T+30: War room jeśli brak rozwiązania
5. T+2h: Status update co 30 minut
6. Resolution: Post-mortem obowiązkowy w 48h

## P2 (Wysoki — SLA 1h response)  
1. Assign do on-call engineera
2. Sprawdź dependencies i downstream impact
3. Update ticket co godzinę
4. Post-mortem opcjonalny (obowiązkowy przy powtórzeniu)

## Narzędzia diagnostyczne
- Azure Monitor: https://portal.azure.com/#blade/Microsoft_Azure_Monitoring
- APIM Analytics: https://apim-prod.azure-api.net/analytics  
- AKS Dashboard: kubectl get pods --all-namespaces
- Grafana: https://grafana.firma.com
"""

@mcp.resource("platform://config/cost-centers")
def get_cost_centers() -> str:
    """Aktualny mapping zespołów do cost centers."""
    config = {
        "cost_centers": {
            "platform-engineering": "CC-001",
            "data-team": "CC-002", 
            "frontend": "CC-003",
            "ml-team": "CC-004",
        },
        "budget_limits_usd": {
            "platform-engineering": 8000,
            "data-team": 12000,
            "frontend": 2000,
            "ml-team": 15000,
        },
        "alert_threshold_pct": 80,
        "last_updated": "2026-01-15"
    }
    return json.dumps(config, indent=2, ensure_ascii=False)


# ═══════════════════════════════════════════════════════════════════════════
# PROMPTS — szablony dla użytkownika
# ═══════════════════════════════════════════════════════════════════════════

@mcp.prompt()
def daily_platform_review() -> str:
    """Szablon codziennego przeglądu stanu platformy."""
    return """Przeprowadź codzienny przegląd platformy Platform Engineering:

1. Sprawdź health APIM w środowisku production
2. Sprawdź status klastra AKS aks-platform-prod  
3. Sprawdź raport kosztów dla platform-engineering za current_month
4. Zidentyfikuj wszelkie anomalie lub problemy
5. Podaj podsumowanie w formacie:
   - STATUS: (zielony/żółty/czerwony)
   - PROBLEMY: (lista lub "brak")
   - REKOMENDACJE: (lista działań lub "brak")
   - KOSZTY: (trend vs poprzedni miesiąc)"""


@mcp.prompt()
def incident_investigation(service: str, symptoms: str) -> str:
    """Szablon analizy incydentu dla konkretnej usługi."""
    return f"""Przeprowadź analizę incydentu dla usługi: {service}

Zgłoszone symptomy: {symptoms}

Kroki:
1. Sprawdź health serwisu {service}
2. Sprawdź status AKS jeśli dotyczy
3. Zidentyfikuj możliwe przyczyny na podstawie metryk
4. Oceń severity (P1/P2/P3) zgodnie z kryterami:
   - P1: produkcja niedostępna lub degradacja >20%
   - P2: znacząca degradacja, workaround możliwy
   - P3: minor issue, brak wpływu na użytkowników
5. Jeśli P1 lub P2 — utwórz incydent w systemie
6. Podaj rekomendowane następne kroki"""


# ─── URUCHOMIENIE ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🚀 Platform Engineering MCP Server")
    print("   Endpoint: http://localhost:8001/mcp")
    print("   Transport: streamable-http (wymagany dla Foundry Agent)")
    print()
    print("   Dostępne narzędzia:")
    print("   - get_apim_health(environment)")
    print("   - get_aks_cluster_status(cluster_name)")
    print("   - create_incident(title, description, severity, affected_service)")
    print("   - get_cost_report(team, period)")
    print("   - list_apim_apis(environment, status_filter)")
    print()
    print("   Zatrzymaj: Ctrl+C")

    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=8001,
        path="/mcp"
    )