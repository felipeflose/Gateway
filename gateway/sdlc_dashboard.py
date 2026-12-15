"""Dashboard SDLC tempo real com WebSocket + animação pipeline."""
import asyncio
import json
import time
from collections import defaultdict
from aiohttp import web, WSMsgType
from . import db, audit
from .sdlc_metricas import coletar_metricas, metricas_por_epico

# WebSocket connections
ws_clients = set()


async def broadcast(message: dict):
    """Envia mensagem para todos os clientes WebSocket conectados."""
    data = json.dumps(message)
    dead = set()
    for ws in ws_clients:
        try:
            await ws.send_str(data)
        except Exception:
            dead.add(ws)
    ws_clients -= dead


async def metrics_loop():
    """Loop que coleta métricas e broadcast a cada 2s."""
    while True:
        try:
            m = coletar_metricas()
            # Adiciona timestamp e estado atual do worker
            m["ts"] = time.time()
            m["worker_status"] = get_worker_status()
            await broadcast({"type": "metrics", "data": m})
        except Exception as e:
            await broadcast({"type": "error", "message": str(e)})
        await asyncio.sleep(2)


def get_worker_status():
    """Status atual do worker (simplificado)."""
    agora = db.kv_get("sdlc_agora") or {}
    return {
        "etapa": agora.get("etapa", "idle"),
        "app": agora.get("app"),
        "card": agora.get("alvo"),
        "modelo": agora.get("modelo"),
        "volta": agora.get("volta", 0),
        "nota": agora.get("nota", ""),
    }


async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    ws_clients.add(ws)
    
    # Envia estado inicial
    m = coletar_metricas()
    m["ts"] = time.time()
    m["worker_status"] = get_worker_status()
    await ws.send_str(json.dumps({"type": "init", "data": m}))
    
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                    if data.get("action") == "ping":
                        await ws.send_str(json.dumps({"type": "pong"}))
                except Exception:
                    pass
    finally:
        ws_clients.discard(ws)
    return ws


async def index_handler(request):
    """HTML do dashboard com animação pipeline."""
    html = """
<!DOCTYPE html>
<html>
<head>
    <title>SDLC Pipeline - Live</title>
    <meta charset="utf-8">
    <style>
        * { box-sizing: border-box; }
        body { 
            font-family: 'JetBrains Mono', 'Fira Code', monospace; 
            margin: 0; background: #0d1117; color: #e6edf3; 
            min-height: 100vh;
        }
        .header {
            background: #161b22; border-bottom: 1px solid #30363d;
            padding: 16px 24px; display: flex; justify-content: space-between; align-items: center;
            position: sticky; top: 0; z-index: 100;
        }
        .title { font-size: 1.3rem; font-weight: 600; color: #f0883e; }
        .status-badge {
            padding: 4px 12px; border-radius: 12px; font-size: 0.75rem; font-weight: 600;
            display: flex; align-items: center; gap: 6px;
        }
        .status-idle { background: #21262d; color: #8b949e; }
        .status-working { background: #1f3d1a; color: #7ee787; animation: pulse 1.5s infinite; }
        .status-waiting { background: #3d2e1a; color: #d29922; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.6; } }
        .dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
        
        .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; padding: 16px 24px; }
        @media (max-width: 1100px) { .grid { grid-template-columns: 1fr; } }
        
        .panel {
            background: #161b22; border: 1px solid #30363d; border-radius: 8px;
            padding: 16px; overflow: hidden;
        }
        .panel h3 { margin: 0 0 12px; font-size: 0.85rem; text-transform: uppercase; 
                    letter-spacing: 0.5px; color: #8b949e; display: flex; align-items: center; gap: 8px; }
        
        /* PIPELINE ANIMATION */
        .pipeline { display: flex; flex-direction: column; gap: 8px; }
        .pipe-stage {
            display: flex; align-items: center; gap: 12px; padding: 10px 12px;
            background: #21262d; border-radius: 6px; border: 1px solid #30363d;
            transition: all 0.3s ease;
        }
        .pipe-stage.active { border-color: #f0883e; background: #1f2a1a; }
        .pipe-stage.done { border-color: #3fb950; background: #143d1a; opacity: 0.8; }
        .pipe-stage.error { border-color: #f85149; background: #3d1a1a; }
        .stage-icon { width: 32px; height: 32px; border-radius: 50%; display: flex; 
                      align-items: center; justify-content: center; font-size: 1rem; flex-shrink: 0; }
        .stage-info { flex: 1; min-width: 0; }
        .stage-label { font-weight: 600; font-size: 0.8rem; }
        .stage-detail { font-size: 0.7rem; color: #8b949e; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .stage-progress { width: 60px; height: 4px; background: #21262d; border-radius: 2px; overflow: hidden; flex-shrink: 0; }
        .stage-bar { height: 100%; width: 0%; background: #f0883e; transition: width 0.5s ease; }
        .stage-spinner { width: 16px; height: 16px; border: 2px solid #30363d; 
                         border-top-color: #f0883e; border-radius: 50%; 
                         animation: spin 1s linear infinite; margin-left: 8px; }
        @keyframes spin { to { transform: rotate(360deg); } }
        
        /* CARDS TABLE */
        .cards-table { width: 100%; border-collapse: collapse; font-size: 0.7rem; }
        .cards-table th { text-align: left; padding: 6px 8px; color: #8b949e; 
                          font-weight: 500; border-bottom: 1px solid #30363d; }
        .cards-table td { padding: 6px 8px; border-bottom: 1px solid #21262d; }
        .cards-table tr:hover td { background: #1f2a1a; }
        .status-pill { padding: 2px 8px; border-radius: 10px; font-size: 0.65rem; font-weight: 600; }
        .st-aprovado { background: #1f3d1a; color: #7ee787; }
        .st-aplicado { background: #143d1a; color: #3fb950; }
        .st-falhou { background: #3d1a1a; color: #f85149; }
        .st-em-andamento { background: #1f2a1a; color: #f0883e; }
        .st-tarefas-pendentes { background: #3d2e1a; color: #d29922; }
        .st-pronto { background: #1f3a4d; color: #58a6ff; }
        .link { color: #58a6ff; text-decoration: none; }
        .link:hover { text-decoration: underline; }
        
        /* METRICS */
        .metrics-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
        @media (max-width: 600px) { .metrics-grid { grid-template-columns: repeat(2, 1fr); } }
        .metric { background: #21262d; padding: 10px; border-radius: 6px; text-align: center; }
        .metric-value { font-size: 1.5rem; font-weight: 700; color: #f0883e; line-height: 1.2; }
        .metric-label { font-size: 0.65rem; color: #8b949e; text-transform: uppercase; margin-top: 4px; }
        .metric.good .metric-value { color: #3fb950; }
        .metric.bad .metric-value { color: #f85149; }
        
        /* MODELS */
        .model-list { display: flex; flex-direction: column; gap: 6px; }
        .model-row { display: flex; align-items: center; gap: 8px; padding: 6px 8px; 
                     background: #21262d; border-radius: 4px; }
        .model-name { font-size: 0.7rem; font-weight: 600; min-width: 100px; }
        .model-bar { flex: 1; height: 6px; background: #30363d; border-radius: 3px; overflow: hidden; }
        .model-fill { height: 100%; border-radius: 3px; transition: width 0.5s ease; }
        .model-fill.good { background: #3fb950; }
        .model-fill.warn { background: #d29922; }
        .model-fill.bad { background: #f85149; }
        .model-stats { font-size: 0.65rem; color: #8b949e; min-width: 80px; text-align: right; }
        
        /* LOG STREAM */
        .log-stream { max-height: 300px; overflow-y: auto; font-size: 0.65rem; 
                      font-family: inherit; background: #0d1117; padding: 8px; border-radius: 4px; }
        .log-entry { padding: 2px 0; border-bottom: 1px solid #21262d; display: flex; gap: 8px; }
        .log-time { color: #8b949e; white-space: nowrap; }
        .log-msg { color: #c9d1d9; }
        .log-msg.error { color: #f85149; }
        .log-msg.ok { color: #7ee787; }
        .log-msg.warn { color: #d29922; }
        
        .full-width { grid-column: 1 / -1; }
    </style>
</head>
<body>
    <div class="header">
        <div class="title">⚙️ SDLC Pipeline Live</div>
        <div class="status-badge status-idle" id="workerStatus">
            <span class="dot"></span> <span id="statusText">IDLE</span>
        </div>
    </div>
    
    <div class="grid">
        <!-- LEFT: Pipeline Animation -->
        <div class="panel">
            <h3>🔄 Pipeline</h3>
            <div class="pipeline" id="pipeline"></div>
        </div>
        
        <!-- RIGHT: Current Worker -->
        <div class="panel">
            <h3>🤖 Worker Atual</h3>
            <div class="metrics-grid" id="workerMetrics">
                <div class="metric"><div class="metric-value" id="wApp">—</div><div class="metric-label">App</div></div>
                <div class="metric"><div class="metric-value" id="wCard">—</div><div class="metric-label">Card</div></div>
                <div class="metric"><div class="metric-value" id="wModel">—</div><div class="metric-label">Modelo</div></div>
                <div class="metric"><div class="metric-value" id="wVolta">0</div><div class="metric-label">Volta</div></div>
            </div>
            <div style="margin-top: 16px;">
                <h3 style="font-size: 0.75rem; color: #8b949e; margin: 0 0 8px;">📝 Nota</h3>
                <div id="wNota" style="font-size: 0.7rem; color: #c9d1d9; background: #21262d; padding: 8px; border-radius: 4px; min-height: 40px;">—</div>
            </div>
        </div>
        
        <!-- METRICS -->
        <div class="panel full-width">
            <h3>📊 Métricas Globais</h3>
            <div class="metrics-grid" id="globalMetrics"></div>
        </div>
        
        <!-- MODELS -->
        <div class="panel">
            <h3>🎯 Modelos (Taxa Sucesso)</h3>
            <div class="model-list" id="modelsList"></div>
        </div>
        
        <!-- RECENT CARDS -->
        <div class="panel">
            <h3>📋 Cards Recentes</h3>
            <table class="cards-table" id="cardsTable">
                <thead><tr><th>Card</th><th>App</th><th>Status</th><th>Voltas</th><th>Modelo</th><th>Motivo</th></tr></thead>
                <tbody></tbody>
            </table>
        </div>
        
        <!-- LOG STREAM -->
        <div class="panel full-width">
            <h3>📡 Stream de Atividade</h3>
            <div class="log-stream" id="logStream"></div>
        </div>
    </div>

    <script>
        // Pipeline stages definition
        const STAGES = [
            { id: 'watch', label: 'Watcher', detail: 'Monitora specs', icon: '👁️' },
            { id: 'validate', label: 'Validação', detail: 'Checklist + Ensaio 3b', icon: '✅' },
            { id: 'jira', label: 'Jira', detail: 'Cria card pronto-para-ia', icon: '🎫' },
            { id: 'pick', label: 'Pega Card', detail: 'Worker escolhe próximo', icon: '🤖' },
            { id: 'code', label: 'Modelo Coda', detail: '3b → 7b → 14b pela fila', icon: '💻' },
            { id: 'test', label: 'Testes', detail: 'pytest na worktree', icon: '🧪' },
            { id: 'review', label: 'Tech Lead', detail: '14b revisa diff', icon: '👨‍💼' },
            { id: 'merge', label: 'Merge', detail: 'Auto-aplica no main', icon: '🔀' },
        ];
        
        // Render pipeline
        function renderPipeline(workerStatus, recentCards) {
            const container = document.getElementById('pipeline');
            let activeStage = -1;
            
            // Determine active stage from worker status
            const etapa = workerStatus?.etapa || 'idle';
            const stageMap = {
                'card': 0, 'coder': 4, 'testes': 5, 'tech_lead': 6, 'pronto': 7, 'falhou': 6
            };
            if (stageMap[etapa] !== undefined) activeStage = stageMap[etapa];
            
            container.innerHTML = STAGES.map((s, i) => {
                let cls = 'pipe-stage';
                let progress = 0;
                let spinner = '';
                let detail = s.detail;
                
                if (i < activeStage) {
                    cls += ' done';
                    progress = 100;
                } else if (i === activeStage && etapa !== 'idle') {
                    cls += ' active';
                    progress = Math.min((workerStatus?.volta || 0) * 20, 90);
                    spinner = '<div class="stage-spinner"></div>';
                    detail = `${s.detail} — ${etapa} (volta ${workerStatus?.volta || 0})`;
                } else if (i === activeStage && etapa === 'falhou') {
                    cls += ' error';
                }
                
                return `<div class="${cls}">
                    <div class="stage-icon">${s.icon}</div>
                    <div class="stage-info">
                        <div class="stage-label">${s.label}</div>
                        <div class="stage-detail">${detail}</div>
                    </div>
                    <div class="stage-progress"><div class="stage-bar" style="width:${progress}%"></div></div>
                    ${spinner}
                </div>`;
            }).join('');
        }
        
        // Render worker metrics
        function renderWorker(ws) {
            document.getElementById('wApp').textContent = ws?.app || '—';
            document.getElementById('wCard').textContent = ws?.card || '—';
            document.getElementById('wModel').textContent = ws?.modelo || '—';
            document.getElementById('wVolta').textContent = ws?.volta || 0;
            document.getElementById('wNota').textContent = ws?.nota || '—';
            
            // Status badge
            const badge = document.getElementById('workerStatus');
            const text = document.getElementById('statusText');
            if (ws?.etapa === 'idle' || !ws?.etapa) {
                badge.className = 'status-badge status-idle';
                text.textContent = 'IDLE';
            } else if (ws?.etapa === 'falhou') {
                badge.className = 'status-badge status-working';
                badge.style.background = '#3d1a1a';
                text.textContent = 'ERRO';
            } else {
                badge.className = 'status-badge status-working';
                text.textContent = (ws?.etapa || 'WORKING').toUpperCase();
            }
        }
        
        // Render global metrics
        function renderMetrics(m) {
            const r = m.resumo || {};
            const container = document.getElementById('globalMetrics');
            const items = [
                { key: 'cards_total', label: 'Total Cards', good: false },
                { key: 'aprovados', label: 'Aprovados', good: true },
                { key: 'aplicados', label: 'Aplicados', good: true },
                { key: 'falharam', label: 'Falharam', good: false },
                { key: 'taxa_sucesso_global', label: 'Taxa Sucesso %', good: true, suffix: '%' },
                { key: 'tempo_medio_card', label: 'Tempo Médio (s)', good: false, suffix: 's' },
                { key: 'voltas_media', label: 'Voltas Média', good: false },
            ];
            container.innerHTML = items.map(item => {
                const val = r[item.key] ?? 0;
                const display = item.suffix ? val + item.suffix : val;
                return `<div class="metric ${item.good ? 'good' : ''}">
                    <div class="metric-value">${display}</div>
                    <div class="metric-label">${item.label}</div>
                </div>`;
            }).join('');
        }
        
        // Render models
        function renderModels(m) {
            const container = document.getElementById('modelsList');
            const porModelo = m.por_modelo || {};
            const porAppModelo = m.taxa_por_modelo || {};
            
            // Aggregate by model name
            const agg = {};
            for (const [app, data] of Object.entries(porModelo)) {
                for (const [model, d] of Object.entries(data)) {
                    if (!agg[model]) agg[model] = { total: 0, ok: 0, tempo: 0, voltas: 0 };
                    agg[model].total += d.total;
                    agg[model].ok += d.ok;
                    agg[model].tempo = Math.max(agg[model].tempo, d.tempo_medio);
                    agg[model].voltas = Math.max(agg[model].voltas, d.voltas_media);
                }
            }
            
            container.innerHTML = Object.entries(agg).map(([model, d]) => {
                const taxa = d.total ? (d.ok / d.total * 100) : 0;
                const cls = taxa >= 80 ? 'good' : taxa >= 50 ? 'warn' : 'bad';
                return `<div class="model-row">
                    <span class="model-name">${model}</span>
                    <div class="model-bar"><div class="model-fill ${cls}" style="width:${taxa}%"></div></div>
                    <span class="model-stats">${taxa.toFixed(0)}% • ${d.ok}/${d.total} • ${d.tempo.toFixed(0)}s</span>
                </div>`;
            }).join('');
        }
        
        // Render cards
        function renderCards(m) {
            const tbody = document.querySelector('#cardsTable tbody');
            const cards = m.por_app || {};
            const rows = [];
            
            for (const [app, data] of Object.entries(cards)) {
                // We need individual card data from specs_recentes or ultima_rodada
            }
            
            // Use specs_recentes for individual cards
            const specs = m.specs_recentes || [];
            if (specs.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" style="color:#8b949e;text-align:center;padding:20px">Nenhum card recente</td></tr>';
                return;
            }
            
            // Get full card list from ultima_rodada or execucoes
            const execucoes = m.execucoes || [];
            // For now show specs recentes
            tbody.innerHTML = specs.slice(0, 10).map(s => {
                const cardKey = s.cards?.[0] || '—';
                const status = s.erro ? 'falhou' : 'pronto';
                return `<tr>
                    <td><a class="link" href="https://feelipflose.atlassian.net/browse/${cardKey}" target="_blank">${cardKey}</a></td>
                    <td>${s.app}</td>
                    <td><span class="status-pill st-${status}">${status.toUpperCase()}</span></td>
                    <td>—</td>
                    <td>—</td>
                    <td style="color:#8b949e;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${s.erro || 'OK'}</td>
                </tr>`;
            }).join('');
        }
        
        // Add log entry
        function addLog(msg, type = 'info') {
            const stream = document.getElementById('logStream');
            const time = new Date().toLocaleTimeString();
            const div = document.createElement('div');
            div.className = 'log-entry';
            div.innerHTML = `<span class="log-time">${time}</span><span class="log-msg ${type}">${msg}</span>`;
            stream.insertBefore(div, stream.firstChild);
            if (stream.children.length > 100) stream.lastChild.remove();
        }
        
        // WebSocket
        let ws;
        function connect() {
            const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${proto}//${location.host}/ws`);
            
            ws.onopen = () => { addLog('Conectado ao WebSocket', 'ok'); };
            ws.onclose = () => { addLog('Desconectado, reconectando...', 'warn'); setTimeout(connect, 3000); };
            ws.onerror = () => { addLog('Erro WebSocket', 'error'); };
            
            ws.onmessage = (event) => {
                try {
                    const msg = JSON.parse(event.data);
                    handleMessage(msg);
                } catch (e) { addLog('Erro parse: ' + e, 'error'); }
            };
        }
        
        function handleMessage(msg) {
            switch (msg.type) {
                case 'init':
                case 'metrics':
                    const m = msg.data;
                    renderPipeline(m.worker_status, m.specs_recentes);
                    renderWorker(m.worker_status);
                    renderMetrics(m);
                    renderModels(m);
                    renderCards(m);
                    break;
                case 'pong':
                    break;
                case 'error':
                    addLog('Erro servidor: ' + msg.message, 'error');
                    break;
            }
        }
        
        // Periodic ping
        setInterval(() => { if (ws && ws.readyState === 1) ws.send(JSON.stringify({action: 'ping'})); }, 10000);
        
        // Initial connect
        connect();
        addLog('Dashboard iniciado', 'ok');
    </script>
</body>
</html>
"""
    return web.Response(text=html, content_type='text/html')


async def start_dashboard(port=8081):
    """Inicia servidor dashboard com WebSocket."""
    app = web.Application()
    app.router.add_get('/', index_handler)
    app.router.add_get('/ws', websocket_handler)
    app.router.add_get('/health', lambda r: web.json_response({"status": "ok", "timestamp": time.time()}))
    app.router.add_get('/api/metricas', lambda r: web.json_response(coletar_metricas()))
    app.router.add_get('/api/metricas/epico/{epico}', lambda r: web.json_response(metricas_por_epico(r.match_info['epico'])))
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', port)
    await site.start()
    print(f"🌐 Dashboard Live: http://localhost:{port}")
    print(f"   WebSocket: ws://localhost:{port}/ws")
    return runner


# Para rodar standalone
async def main():
    runner = await start_dashboard(8081)
    # Inicia loop de métricas
    asyncio.create_task(metrics_loop())
    # Mantém rodando
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        await runner.cleanup()

if __name__ == '__main__':
    asyncio.run(main())