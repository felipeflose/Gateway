import React from "react";
import { useCurrentFrame } from "remotion";

const STAGES = ["card", "coder", "testes", "tech_lead", "pronto"] as const;
const STAGE_LABELS = ["SPEC", "CODER", "TESTS", "TL", "DONE"] as const;
const STAGE_COLORS = ["#6b7280", "#3b82f6", "#f59e0b", "#8b5cf6", "#10b981"];

const getStageColor = (etapa: string) => {
  const idx = STAGES.indexOf(etapa as any);
  if (idx >= 0) return STAGE_COLORS[idx];
  if (etapa === "falhou") return "#ef4444";
  if (etapa === "aprovado") return "#10b981";
  return "#8b949e";
};

const getStageLabel = (etapa: string) => {
  const idx = STAGES.indexOf(etapa as any);
  if (idx >= 0) return STAGE_LABELS[idx];
  if (etapa === "falhou") return "FAIL";
  if (etapa === "aprovado") return "APPROVED";
  return etapa.toUpperCase();
};

const statusColor = (s: string) => ({
  aplicado: "#10b981",
  aprovado: "#10b981",
  falhou: "#ef4444",
  rodando: "#3b82f6",
  queued: "#6b7280",
  running: "#3b82f6",
})[s] || "#6b7280";

const fmtTime = (ts: number) => {
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString("pt-BR", { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
};

const fmtDuration = (s: number) => {
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s/60)}m ${s%60}s`;
  return `${Math.floor(s/3600)}h ${Math.floor((s%3600)/60)}m`;
};

export const DashboardReal: React.FC<{
  f: number;
  t: number;
  agora?: any;
  metricas?: any;
  tarefas?: any[];
  execucoes?: any[];
  passos?: any[];
  ultima_rodada?: any;
  worker_status?: any;
}> = ({ f, t, agora, metricas, tarefas, execucoes, passos, ultima_rodada, worker_status }) => {
  // Handle null/undefined data
  if (!agora && !metricas && !tarefas?.length) {
    return (
      <svg width={1400} height={1400} viewBox="0 0 1400 1400" style={{ fontFamily: "'JetBrains Mono', 'Fira Code', monospace" }}>
        <rect width="1400" height="1400" fill="#0d1117" />
        <text x="700" y="700" textAnchor="middle" fontSize="24" fill="#8b949e">Carregando dados da esteira...</text>
      </svg>
    );
  }

  // Pipeline atual
  const currentStage = agora?.etapa ? STAGES.indexOf(agora.etapa as any) : -1;
  const currentModel = agora?.modelo || "";
  const currentVolta = agora?.volta || 0;
  const currentCard = agora?.alvo || "—";

  // Fila de modelos (tarefas da fila de IA)
  const queueRunning = tarefas.filter((t: any) => t.status === "running");
  const queueWaiting = tarefas.filter((t: any) => t.status === "queued");

  // Execuções recentes (últimas 8)
  const recentExecs = [...execucoes].reverse().slice(0, 8);

  // Métricas por modelo
  const modelos = metricas?.por_modelo || {};

  // Nota da esteira
  const nota = metricas?.nota?.valor ?? null;

  return (
    <svg width={1400} height={1400} viewBox="0 0 1400 1400" style={{ fontFamily: "'JetBrains Mono', 'Fira Code', monospace" }}>
      <defs>
        <linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#0d1117" />
          <stop offset="100%" stopColor="#161b22" />
        </linearGradient>
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="coloredBlur" />
          <feMerge>
            <feMergeNode in="coloredBlur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* Background */}
      <rect width="1400" height="1400" fill="url(#bgGrad)" />
      <rect x="0" y="0" width="1400" height="1400" fill="#0d1117" fillOpacity="0.95" />

      {/* Grid pattern */}
      <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
        <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#21262d" strokeWidth="0.5" />
      </pattern>
      <rect width="1400" height="1400" fill="url(#grid)" opacity="0.3" />

      {/* === HEADER === */}
      <g transform="translate(20, 20)">
        <text x="0" y="0" fontSize="20" fontWeight="700" fill="#e6edf3">ESTEIRA SDLC — LIVE</text>
        <text x="0" y="22" fontSize="11" fill="#8b949e">{new Date().toLocaleString("pt-BR")}</text>
        <text x="200" y="0" fontSize="11" fill="#8b949e">Nota: {nota !== null ? nota.toFixed(1) : "—"}</text>
        <text x="200" y="22" fontSize="11" fill={nota !== null && nota < 4 ? "#ef4444" : nota !== null && nota < 7 ? "#f59e0b" : "#10b981"}>
          {nota !== null && nota < 4 ? "CRÍTICO" : nota !== null && nota < 7 ? "ATENÇÃO" : "OK"}
        </text>
        <text x="400" y="0" fontSize="11" fill="#8b949e">Worker: {worker_status?.app || "—"}</text>
        <text x="400" y="22" fontSize="11" fill="#8b949e">Alvo: {worker_status?.alvo || "—"}</text>
      </g>

      {/* === PIPELINE VISUAL === */}
      <g transform="translate(20, 70)">
        <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">PIPELINE</text>
        
        {STAGES.map((stage, i) => {
          const x = i * 260;
          const isCurrent = i === currentStage;
          const isDone = i < currentStage;
          const isFailed = agora?.etapa === "falhou" && i === 2;
          const color = isFailed ? "#ef4444" : isCurrent ? STAGE_COLORS[i] : isDone ? STAGE_COLORS[i] : "#30363d";
          const bgColor = isCurrent ? `${STAGE_COLORS[i]}22` : isDone ? `${STAGE_COLORS[i]}15` : "#161b22";
          const borderColor = isCurrent ? STAGE_COLORS[i] : isDone ? STAGE_COLORS[i] : "#30363d";
          
          return (
            <g key={stage} transform={`translate(${x}, 20)`}>
              {/* Stage box */}
              <rect
                x="0" y="0" width="240" height="120"
                rx="8" fill={bgColor} stroke={borderColor} strokeWidth={isCurrent ? 2 : 1}
                filter={isCurrent ? "url(#glow)" : "none"}
              />
              {/* Stage label */}
              <text x="120" y="24" textAnchor="middle" fontSize="11" fontWeight="700" fill={color}>
                {STAGE_LABELS[i]}
              </text>
              {/* Model */}
              {isCurrent && currentModel && (
                <text x="120" y="42" textAnchor="middle" fontSize="10" fill="#8b949e">
                  {currentModel}
                </text>
              )}
              {/* Volta */}
              {isCurrent && currentVolta > 0 && (
                <text x="120" y="58" textAnchor="middle" fontSize="14" fontWeight="700" fill={color}>
                  VOLTA {currentVolta}
                </text>
              )}
              {/* Card */}
              {isCurrent && (
                <text x="120" y={currentVolta > 0 ? 78 : 60} textAnchor="middle" fontSize="12" fontWeight="600" fill="#e6edf3">
                  {currentCard}
                </text>
              )}
              {/* Progress bar */}
              <rect x="10" y="98" width="220" height="4" rx="2" fill="#21262d" />
              <rect
                x="10" y="98"
                width={isDone ? 220 : isCurrent ? Math.min(220, (t % 180) / 180 * 220) : 0}
                height="4" rx="2" fill={color}
              />
              {/* Check/X */}
              {isDone && !isFailed && (
                <text x="215" y="88" textAnchor="end" fontSize="16" fill={color}>✓</text>
              )}
              {isFailed && (
                <text x="215" y="88" textAnchor="end" fontSize="16" fill="#ef4444">✗</text>
              )}
              {/* Pulse on current */}
              {isCurrent && (
                <circle cx="230" cy="60" r={8 + Math.sin(f / 10) * 3} fill={color} fillOpacity={0.3} />
              )}
            </g>
          );
        })}

        {/* Arrows between stages */}
        {STAGES.slice(0, -1).map((_, i) => (
          <g key={i} transform={`translate(${260 * (i + 1) - 10}, 70)`}>
            <path d="M 0 0 L 20 0" stroke="#30363d" strokeWidth={2} strokeDasharray="6 4" strokeDashoffset={-f * 0.5} />
            <polygon points="20,-4 28,0 20,4" fill="#30363d" />
            {i === currentStage - 1 && (
              <path d="M 0 0 L 20 0" stroke={STAGE_COLORS[i + 1]} strokeWidth={3} strokeDasharray="6 4" strokeDashoffset={-f * 0.5} opacity={0.8} />
            )}
          </g>
        ))}
      </g>

      {/* === QUEUE DE MODELOS (esquerda) === */}
      <g transform="translate(20, 220)">
        <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">FILA IA ({queueRunning.length} rodando · {queueWaiting.length} esperando)</text>
        
        {/* Running */}
        {queueRunning.slice(0, 3).map((task: any, i: number) => (
          <g key={`run-${task.id}`} transform={`translate(0, ${24 + i * 22})`}>
            <rect x="0" y="0" width="520" height="18" rx="4" fill="#1f6feb22" stroke="#1f6feb44" />
            <text x="8" y="13" fontSize="9" fill="#58a6ff">{task.model}</text>
            <text x="200" y="13" fontSize="9" fill="#8b949e">pid {task.id?.slice(-8) || "?"}</text>
            <text x="320" y="13" fontSize="9" fill="#a371f7">{task.started_at ? Math.round((Date.now()/1000 - task.started_at) * 10)/10 : 0}s</text>
            <circle cx="505" cy="9" r="4" fill="#3fb950" fillOpacity={0.5 + 0.5 * Math.sin(f / 8 + i)} />
          </g>
        ))}
        
        {/* Waiting (primeiros 10) */}
        {queueWaiting.slice(0, 10).map((task: any, i: number) => (
          <g key={`wait-${task.id}`} transform={`translate(0, ${24 + (queueRunning.length + i) * 22})`}>
            <rect x="0" y="0" width="520" height="16" rx="3" fill="#21262d" stroke="#30363d" />
            <text x="8" y="12" fontSize="8" fill="#8b949e">{task.model}</text>
            <text x="200" y="12" fontSize="8" fill="#6e7681">priority {task.priority || "—"}</text>
            <text x="320" y="12" fontSize="8" fill="#6e7681">wait {task.created_at ? Math.round(Date.now()/1000 - task.created_at) : 0}s</text>
            <text x="460" y="12" fontSize="8" fill="#6e7681">#{i + 1}</text>
          </g>
        ))}
        
        {queueWaiting.length > 10 && (
          <text x="0" y={24 + (queueRunning.length + 10) * 22} fontSize="9" fill="#6e7681">
            +{queueWaiting.length - 10} mais...
          </text>
        )}
      </g>

      {/* === EXECUÇÕES RECENTES (direita) === */}
      <g transform="translate(580, 220)">
        <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">EXECUÇÕES RECENTES</text>
        
        {recentExecs.map((ex: any, i: number) => {
          const color = statusColor(ex.status);
          const dur = ex.fim ? Math.round(ex.fim - ex.inicio) : 0;
          return (
            <g key={ex.key} transform={`translate(0, ${24 + i * 70})`}>
              <rect x="0" y="0" width="780" height="64" rx="6" fill="#161b22" stroke={color} strokeWidth={1} strokeOpacity={0.5} />
              
              {/* Header */}
              <text x="10" y="16" fontSize="10" fontWeight="600" fill="#e6edf3">{ex.key}</text>
              <text x="120" y="16" fontSize="9" fill={color} fontWeight="600">{ex.status.toUpperCase()}</text>
              <text x="240" y="16" fontSize="9" fill="#8b949e">{ex.app}</text>
              <text x="360" y="16" fontSize="9" fill="#8b949e">{fmtTime(ex.inicio)}</text>
              <text x="480" y="16" fontSize="9" fill="#8b949e">{fmtDuration(dur)}</text>
              {ex.voltas > 0 && (
                <text x="580" y="16" fontSize="9" fill="#f59e0b" fontWeight="600">VOLTAS: {ex.voltas}</text>
              )}
              {ex.modelo && (
                <text x="700" y="16" fontSize="8" fill="#a371f7">{ex.modelo}</text>
              )}
              
              {/* Diff / Motivo */}
              {ex.diff && ex.diff.trim() && (
                <text x="10" y="32" fontSize="7" fill="#7ee787" fontFamily="monospace">
                  {ex.diff.split("\n").slice(0, 2).join(" | ").slice(0, 150)}
                </text>
              )}
              {ex.motivo && ex.motivo.trim() && (
                <text x="10" y="32" fontSize="7" fill="#f87171" fontFamily="monospace">
                  {ex.motivo.split("\n")[0].slice(0, 150)}
                </text>
              )}
              
              {/* Log (se houver) */}
              {ex.log && ex.log.trim() && (
                <text x="10" y="50" fontSize="7" fill="#6e7681" fontFamily="monospace">
                  {ex.log.split("\n")[0].slice(0, 200)}
                </text>
              )}
            </g>
          );
        })}
      </g>

      {/* === MÉTRICAS POR MODELO (baixo) === */}
      <g transform="translate(20, 850)">
        <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">MÉTRICAS POR MODELO</text>
        
        {Object.entries(modelos).map(([model, m]: any, i: number) => {
          const x = i * 440;
          return (
            <g key={model} transform={`translate(${x}, 24)`}>
              <rect x="0" y="0" width="420" height="160" rx="8" fill="#161b22" stroke="#30363d" />
              <text x="10" y="18" fontSize="11" fontWeight="600" fill="#e6edf3">{model}</text>
              
              <g transform="translate(10, 30)">
                <text x="0" y="0" fontSize="9" fill="#8b949e">Rodadas: </text>
                <text x="65" y="0" fontSize="9" fontWeight="600" fill="#e6edf3">{m.rodadas ?? 0}</text>
                <text x="120" y="0" fontSize="9" fill="#8b949e">OK: </text>
                <text x="150" y="0" fontSize="9" fontWeight="600" fill="#10b981">{m.ok ?? 0}</text>
                <text x="190" y="0" fontSize="9" fill="#8b949e">Falhas: </text>
                <text x="235" y="0" fontSize="9" fontWeight="600" fill="#ef4444">{m.falhas ?? 0}</text>
              </g>
              
              <g transform="translate(10, 48)">
                <text x="0" y="0" fontSize="9" fill="#8b949e">OK%: </text>
                <text x="35" y="0" fontSize="9" fontWeight="600" fill={m.ok_pct >= 80 ? "#10b981" : m.ok_pct >= 50 ? "#f59e0b" : "#ef4444"}>{m.ok_pct ?? 0}%</text>
                <text x="85" y="0" fontSize="9" fill="#8b949e">1ª volta%: </text>
                <text x="150" y="0" fontSize="9" fontWeight="600" fill="#58a6ff">{m.primeira_volta_pct ?? 0}%</text>
                <text x="210" y="0" fontSize="9" fill="#8b949e">Min: </text>
                <text x="240" y="0" fontSize="9" fontWeight="600" fill="#e6edf3">{m.minutos?.toFixed(1) ?? "0"}</text>
                <text x="290" y="0" fontSize="9" fill="#8b949e">Méd: </text>
                <text x="320" y="0" fontSize="9" fontWeight="600" fill="#e6edf3">{Math.round(m.segundos_medio ?? 0)}s</text>
              </g>
              
              {/* Mini sparkline de ok/fail */}
              <g transform="translate(10, 70)">
                {(m.rodadas ? Array.from({ length: Math.min(m.rodadas, 40) }, (_, j) => {
                  const isOk = j < (m.ok ?? 0);
                  return (
                    <rect key={j} x={j * 10} y="0" width="8" height="20" rx="1"
                      fill={isOk ? "#10b981" : "#ef4444"} fillOpacity={0.7} />
                  );
                }) : [])}
              </g>
              
              {/* Estilos do modelo */}
              {metricas?.modelo_estilo && (
                <g transform="translate(10, 100)">
                  {Object.entries(metricas.modelo_estilo)
                    .filter(([k]) => k.startsWith((model.split(":")[0]) || ""))
                    .slice(0, 3)
                    .map(([style, s]: any, j) => (
                      <g key={style} transform={`translate(0, ${j * 18})`}>
                        <text x="0" y="0" fontSize="8" fill="#8b949e">{style.replace(model + " · ", "")}</text>
                        <text x="120" y="0" fontSize="8" fontWeight="600" fill={s.ok_pct >= 80 ? "#10b981" : "#f59e0b"}>{s.ok_pct?.toFixed(0) ?? 0}%</text>
                        <text x="170" y="0" fontSize="8" fill="#8b949e">1ª:{s.primeira_volta_pct?.toFixed(0) ?? 0}%</text>
                        <text x="230" y="0" fontSize="8" fill="#8b949e">{s.minutos?.toFixed(1) ?? 0}m</text>
                      </g>
                    ))}
                </g>
              )}
            </g>
          );
        })}
      </g>

      {/* === NOTA DETALHADA === */}
      {metricas?.nota?.itens && (
        <g transform="translate(20, 1050)">
          <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">NOTA DA ESTEIRA (itens)</text>
          {metricas.nota.itens.map((item: any, i: number) => (
            <g key={item.nome} transform={`translate(0, ${24 + i * 22})`}>
              <rect x="0" y="0" width="300" height="18" rx="3" fill={item.ok ? "#10b98122" : "#ef444422"} stroke={item.ok ? "#10b98144" : "#ef444444"} />
              <text x="8" y="13" fontSize="9" fill="#e6edf3">{item.nome}</text>
              <text x="160" y="13" fontSize="9" fontWeight="600" fill={item.ok ? "#10b981" : "#ef4444"}>{item.valor}{item.por_100 ? "/100" : "%"}</text>
              <text x="230" y="13" fontSize="9" fill="#8b949e">meta {item.meta}</text>
              <text x="310" y="13" fontSize="10" fontWeight="700" fill={item.ok ? "#10b981" : "#ef4444"}>
                {item.nota?.toFixed(1) ?? 0}
              </text>
            </g>
          ))}
        </g>
      )}

      {/* === PASSOS RECENTES (timeline) === */}
      <g transform="translate(580, 1050)">
        <text x="0" y="0" fontSize="13" fontWeight="600" fill="#e6edf3">TIMELINE (últimos passos)</text>
        {(passos || []).slice(-8).reverse().map((p: any, i: number) => (
          <g key={`${p.alvo}-${p.etapa}-${i}`} transform={`translate(0, ${24 + i * 20})`}>
            <circle cx="6" cy="10" r="4" fill={getStageColor(p.etapa)} />
            <line x1="6" y1="14" x2="6" y2="20" stroke="#30363d" strokeWidth={1} />
            <text x="16" y="14" fontSize="8" fill="#e6edf3">{p.alvo}</text>
            <text x="150" y="14" fontSize="8" fill={getStageColor(p.etapa)} fontWeight="600">
              {getStageLabel(p.etapa)}
            </text>
            <text x="220" y="14" fontSize="8" fill="#8b949e">{p.modelo || ""}</text>
            <text x="350" y="14" fontSize="8" fill="#6e7681">{fmtTime(p.quando)}</text>
            {p.porque && (
              <text x="450" y="14" fontSize="7" fill="#6e7681">{p.porque.slice(0, 60)}</text>
            )}
          </g>
        ))}
      </g>
    </svg>
  );
};

export default DashboardReal;