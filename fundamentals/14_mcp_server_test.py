"""
Ćwiczenie 2: Test MCP servera lokalnie przez FastMCP Client.

Uruchom najpierw: python 13_mcp_server_platform.py
Następnie w nowym terminalu: python 14_mcp_server_test.py

To pokazuje jak każdy MCP client może połączyć się z serwerem.
"""

import asyncio
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

from fastmcp import Client


async def check_server(host: str = "127.0.0.1", port: int = 8001) -> bool:
    """Sprawdza czy port TCP serwera MCP jest otwarty."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=2.0
        )
        writer.close()
        await writer.wait_closed()
        return True
    except (ConnectionRefusedError, OSError, asyncio.TimeoutError):
        return False


async def test_mcp_server():
    """Testuje wszystkie tools naszego serwera."""

    server_url = "http://127.0.0.1:8001/mcp"

    print(f"🔌 Łączę z MCP serverem: {server_url}")
    print("=" * 60)

    # Sprawdź dostępność serwera przed próbą połączenia MCP
    if not await check_server():
        print("\n❌ Serwer MCP nie odpowiada na http://127.0.0.1:8001")
        print("\n   Uruchom serwer w osobnym terminalu, a potem spróbuj ponownie:")
        print("   python 13_mcp_server_platform.py")
        return

    try:
        async with Client(server_url) as client:

            # ── Odkrywanie serwera ─────────────────────────────────────
            print("\n📋 ODKRYWANIE SERWERA")
            print("-" * 40)

            tools = await client.list_tools()
            print(f"Dostępne narzędzia ({len(tools)}):")
            for tool in tools:
                print(f"  🔧 {tool.name}")
                print(f"     {tool.description[:80]}...")

            resources = await client.list_resources()
            print(f"\nDostępne zasoby ({len(resources)}):")
            for res in resources:
                print(f"  📄 {res.uri}")

            prompts = await client.list_prompts()
            print(f"\nDostępne prompty ({len(prompts)}):")
            for p in prompts:
                print(f"  💬 {p.name}")

            # ── Test 1: APIM Health ────────────────────────────────────
            print("\n\n🔍 TEST 1: APIM Health (production)")
            print("-" * 40)

            result = await client.call_tool(
                "get_apim_health",
                {"environment": "production"}
            )
            data = json.loads(result.content[0].text) if result.content else {}

            print(f"Status:        {data.get('status', 'N/A').upper()}")
            print(f"Availability:  {data.get('availability_pct')}%")
            print(f"Avg Latency:   {data.get('avg_latency_ms')} ms")
            print(f"Error Rate:    {data.get('error_rate_pct')}%")
            print(f"RPM:           {data.get('requests_per_minute')}")
            print(f"Rekomendacja:  {data.get('recommendation')}")

            # ── Test 2: APIM Staging (degraded) ───────────────────────
            print("\n\n🔍 TEST 2: APIM Health (staging — degraded)")
            print("-" * 40)

            result = await client.call_tool(
                "get_apim_health",
                {"environment": "staging"}
            )
            data = json.loads(result.content[0].text) if result.content else {}
            print(f"Status:        {data.get('status', 'N/A').upper()}")
            print(f"Error Rate:    {data.get('error_rate_pct')}% ← PODWYŻSZONY")
            print(f"Rekomendacja:  {data.get('recommendation')}")

            # ── Test 3: AKS Status ─────────────────────────────────────
            print("\n\n🔍 TEST 3: AKS Cluster Status")
            print("-" * 40)

            result = await client.call_tool(
                "get_aks_cluster_status",
                {"cluster_name": "aks-platform-prod"}
            )
            data = json.loads(result.content[0].text) if result.content else {}

            print(f"Klaster:       {data.get('cluster_name')}")
            print(f"Kubernetes:    {data.get('kubernetes_version')}")
            print(f"Status:        {data.get('health', 'N/A').upper()}")
            print(f"Pody:          {data.get('running_pods')}/{data.get('total_pods')} running")

            issues = data.get("issues", [])
            if issues:
                print(f"⚠️  Problemy:")
                for issue in issues:
                    print(f"   - {issue}")
            else:
                print("✅ Brak problemów")

            # ── Test 4: Tworzenie incydentu ────────────────────────────
            print("\n\n🔍 TEST 4: Tworzenie incydentu P2")
            print("-" * 40)

            result = await client.call_tool(
                "create_incident",
                {
                    "title": "APIM staging - podwyższony error rate (1.83%)",
                    "description": "Staging APIM wykazuje error rate 1.83% i latency 289ms. "
                                   "Sprawdzono po automatycznym alercie z Prometheus.",
                    "severity": "P2",
                    "affected_service": "APIM-staging",
                    "team": "platform-engineering"
                }
            )
            data = json.loads(result.content[0].text) if result.content else {}

            print(f"Incident ID:   {data.get('incident_id')}")
            print(f"Severity:      {data.get('severity')}")
            print(f"Przypisany:    {data.get('assigned_to')}")
            print(f"Response SLA:  {data.get('expected_response')}")
            print(f"War Room:      {data.get('war_room_url')}")

            # ── Test 5: Raport kosztów ─────────────────────────────────
            print("\n\n🔍 TEST 5: Raport kosztów")
            print("-" * 40)

            result = await client.call_tool(
                "get_cost_report",
                {"team": "platform-engineering", "period": "current_month"}
            )
            data = json.loads(result.content[0].text) if result.content else {}

            print(f"Zespół:        {data.get('team')}")
            print(f"Total (USD):   ${data.get('total_usd')}")
            print(f"vs Poprzedni:  {data.get('vs_last_month_pct', 'N/A')}%")
            print("Breakdown:")
            for service, cost in data.get("breakdown_usd", {}).items():
                print(f"  {service:<25} ${cost}")

            if data.get("alert"):
                print(f"\n{data['alert']}")

            # ── Test 6: Resource ───────────────────────────────────────
            print("\n\n🔍 TEST 6: Odczyt zasobu (runbook)")
            print("-" * 40)

            resource_content = await client.read_resource(
                "platform://runbooks/incident-response"
            )
            # Pokaż pierwsze 400 znaków
            text = resource_content[0].text if resource_content else ""
            print(text[:400] + "..." if len(text) > 400 else text)

            # ── Test 7: Prompt ─────────────────────────────────────────
            print("\n\n🔍 TEST 7: Pobierz prompt dzienny przegląd")
            print("-" * 40)

            prompt_result = await client.get_prompt("daily_platform_review", {})
            for msg in prompt_result.messages:
                print(f"[{msg.role.upper()}]: {msg.content.text[:300]}...")

        print("\n\n✅ Wszystkie testy zakończone pomyślnie!")

    except OSError as e:
        print(f"\n❌ Błąd połączenia z serwerem MCP: {e}")
        print("\n   Upewnij się, że serwer jest uruchomiony:")
        print("   python 13_mcp_server_platform.py")
    except Exception as e:
        print(f"\n❌ Nieoczekiwany błąd: {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(test_mcp_server())
