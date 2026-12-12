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


def iniciar_dashboard(porta=8080):
    """Inicia servidor HTTP simples para dashboard/métricas."""
    from http.server import HTTPServer, BaseHTTPRequestHandler
    from gateway.sdlc_metricas import html_dashboard, exportar_prometheus, coletar_metricas
    import json
    
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html_dashboard().encode("utf-8"))
            elif self.path == "/metrics":
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
                self.end_headers()
                self.wfile.write(exportar_prometheus().encode("utf-8"))
            elif self.path == "/api/metricas":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps(coletar_metricas(), ensure_ascii=False).encode("utf-8"))
            elif self.path == "/health":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok", "timestamp": time.time()}).encode("utf-8"))
            else:
                self.send_response(404)
                self.end_headers()
        
        def log_message(self, format, *args):
            pass  # silencia logs de acesso
    
    server = HTTPServer(("0.0.0.0", porta), DashboardHandler)
    thread = threading.Thread(target=server.serve_forever, name="sdlc-dashboard", daemon=True)
    thread.start()
    print(f"📊 Dashboard rodando em http://localhost:{porta}")
    print(f"   - HTML: http://localhost:{porta}/")
    print(f"   - Prometheus: http://localhost:{porta}/metrics")
    print(f"   - API JSON: http://localhost:{porta}/api/metricas")
    return server


def main():
    parser = argparse.ArgumentParser(description="Pipeline SDLC Autônomo")
    parser.add_argument("--no-dashboard", action="store_true", help="Não inicia dashboard HTTP")
    parser.add_argument("--dashboard-port", type=int, default=8080, help="Porta do dashboard")
    parser.add_argument("--no-event", action="store_true", help="Desabilita worker event-driven")
    parser.add_argument("--no-poll", action="store_true", help="Desabilita worker polling")
    parser.add_argument("--health-only", action="store_true", help="Só roda health check e sai")
    args = parser.parse_args()
    
    if args.no_event:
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
    from gateway.sdlc_agente import start_worker
    workers = start_worker()
    print("\n⚙️  Workers iniciados:")
    if workers.get("event"):
        print("   📡 Event-driven: ATIVO (watchers nas caixas de specs)")
    if workers.get("poll"):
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