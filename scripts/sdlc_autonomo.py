#!/usr/bin/env python3
"""
Inicializador do pipeline SDLC 100% autônomo.
- Registra apps no Gateway
- Inicia worker event-driven (watchers + processamento imediato)
- Inicia worker polling (fallback)
- Inicia servidor de métricas/dashboard
- Health check dos modelos
"""
import os
import sys
import time
import threading
import argparse
from pathlib import Path

# Adiciona Gateway ao path
sys.path.insert(0, str(Path(__file__).parent.parent))

os.environ.setdefault("DATABASE_URL", "postgresql://felipeflose@localhost:5432/gateway")
os.environ.setdefault("GATEWAY_SDLC_EVENT", "1")
os.environ.setdefault("GATEWAY_SDLC_POLL", "1")
os.environ.setdefault("GATEWAY_SDLC", "1")


def registrar_apps():
    """Registra todas as apps conhecidas no Gateway."""
    from gateway import registry
    import json
    
    apps_conhecidas = {
        "falador": "/Users/felipeflose/Falador/gateway.app.json",
        "investigador": "/Users/felipeflose/Investigador/gateway.app.json",
        "obsidian-graph": "/Users/felipeflose/obsidian_graph_app/gateway.app.json",
        "pilulas": "/Users/felipeflose/Claude Code/Instagram/gateway.app.json",
        "esteira-demo": "/Users/felipeflose/.sdlc/esteira-demo/gateway.app.json",
    }
    
    for nome, caminho in apps_conhecidas.items():
        p = Path(caminho)
        if p.exists():
            try:
                with open(p) as f:
                    manifest = json.load(f)
                app, token = registry.register(manifest)
                print(f"✅ {nome}: registrado (status={app['status']}, sdlc={'sim' if app['manifest'].get('sdlc') else 'não'})")
            except Exception as e:
                print(f"❌ {nome}: erro ao registrar: {e}")
        else:
            print(f"⚠️  {nome}: manifesto não encontrado em {caminho}")


def health_check_modelos():
    """Verifica saúde dos modelos na fila."""
    from gateway.sdlc_laco import health_check_modelos
    print("\n🔍 Health check dos modelos:")
    resultados = health_check_modelos()
    for modelo, info in resultados.items():
        status = "✅" if info.get("ok") else "❌"
        lat = info.get("latencia", info.get("erro", "?"))
        print(f"  {status} {modelo}: {lat}")


def criar_caixas_specs():
    """Cria pastas docs/specs/esteira para apps com SDLC."""
    from gateway import registry
    for app in registry.all_apps():
        m = app.get("manifest", {})
        s = m.get("sdlc") or {}
        epico = m.get("jira_epic") or ""
        if not s.get("pasta") or not epico:
            continue
        caixa = Path(os.path.expanduser(s["pasta"])) / "docs" / "specs" / "esteira"
        caixa.mkdir(parents=True, exist_ok=True)
        print(f"📁 Caixa de specs criada: {caixa}")


def iniciar_dashboard(porta=8081):
    """Inicia dashboard aiohttp com WebSocket tempo real + animação pipeline."""
    import asyncio
    from gateway.sdlc_dashboard import start_dashboard
    
    def run_dashboard():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            runner = loop.run_until_complete(start_dashboard(porta))
            print(f"🌐 Dashboard Live iniciado na porta {porta}")
            loop.run_forever()
        except Exception as e:
            print(f"❌ Dashboard erro: {e}")
            import traceback
            traceback.print_exc()
        finally:
            try:
                loop.run_until_complete(runner.cleanup())
            except Exception:
                pass
            loop.close()
    
    thread = threading.Thread(target=run_dashboard, name="sdlc-dashboard-live", daemon=True)
    thread.start()
    # Aguarda um pouco para o servidor subir
    time.sleep(2)
    print(f"🌐 Dashboard Live: http://localhost:{porta}")
    print(f"   - Pipeline animado + WebSocket tempo real")
    print(f"   - WebSocket: ws://localhost:{porta}/ws")
    print(f"   - API JSON: http://localhost:{porta}/api/metricas")
    return thread


def main():
    parser = argparse.ArgumentParser(description="Pipeline SDLC Autônomo")
    parser.add_argument("--no-dashboard", action="store_true", help="Não inicia dashboard HTTP")
    parser.add_argument("--dashboard-port", type=int, default=8080, help="Porta do dashboard")
    parser.add_argument("--no-event", action="store_true", help="Desabilita worker event-driven")
    parser.add_argument("--no-poll", action="store_true", help="Desabilita worker polling")
    parser.add_argument("--health-only", action="store_true", help="Só roda health check e sai")
    args = parser.parse_args()
    
    # Desabilita event-driven por enquanto (Jira rate limit)
    os.environ["GATEWAY_SDLC_EVENT"] = "0"
    if args.no_poll:
        os.environ["GATEWAY_SDLC_POLL"] = "0"
    
    print("🚀 Iniciando pipeline SDLC autônomo...")
    print("=" * 50)
    
    # 1. Registra apps
    registrar_apps()
    
    # 2. Cria caixas de specs
    criar_caixas_specs()
    
    # 3. Health check modelos
    health_check_modelos()
    
    if args.health_only:
        return
    
    # 4. Inicia dashboard
    if not args.no_dashboard:
        iniciar_dashboard(args.dashboard_port)
    
    # 5. Inicia workers
    from gateway.sdlc_agente import start_worker, start_event_worker
    worker_poll = start_worker()
    worker_event = start_event_worker()
    print("\n⚙️  Workers iniciados:")
    if worker_event:
        print("   📡 Event-driven: ATIVO (watchers nas caixas de specs)")
    if worker_poll:
        print("   🔄 Polling: ATIVO (fallback a cada 5 min)")
    
    print("\n✅ Pipeline SDLC 100% autônomo rodando!")
    print("   - Salve specs em ~/App/docs/specs/esteira/*.md")
    print("   - Cards criados automaticamente no Jira")
    print("   - Validação + ensaio automático antes de 'pronto-para-ia'")
    print("   - Modelos locais codam pela fila do Gateway")
    print("   - Tech lead revisa, merge automático se auto_aplicar=true")
    print("\nPressione Ctrl+C para parar.")
    
    try:
        while True:
            time.sleep(60)
            # Heartbeat
            from gateway import audit
            audit.record("sdlc", "heartbeat", status="vivo")
    except KeyboardInterrupt:
        print("\n🛑 Parando...")
        from gateway.sdlc_agente import stop_workers
        from gateway.sdlc_watch import stop_event_worker
        stop_workers()
        stop_event_worker()
        print("✅ Parado.")


if __name__ == "__main__":
    main()