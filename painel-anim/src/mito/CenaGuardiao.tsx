import React from "react";
import { useCurrentFrame } from "remotion";
import { Cerbero, type PoseCerbero } from "../cerbero";
import { Deus, type Atributo, type Coroa, type Pose } from "./Deus";
import { Ceu, Chao, Coluna, Fala, LINHA, Numero, Nuvens, OURO, PISO, PX, Placa, SANS, useAndar, useDesde } from "./Palco";
import { humorDaNota, type Guardiao } from "./dados";

// O palco de um guardião do Panteão, desenhado a partir da "cena para animação" dele (campo visual_animacao).
// O estado real comanda tudo: céu pela nota das metas, uma gema por SLO, o parceiro N2 aparece com delegação aberta,
// pausado ele senta e dorme, e o balão diz o que ele está fazendo agora.

export type PropsGuardiao = { g: Guardiao | null; carregando: boolean };

export type Visual = { atributo: Atributo; toga: string; cabelo?: string; barba?: boolean; coroa?: Coroa; cemOlhos?: boolean; pose?: Pose };
const X = 400;            // onde o guardião fica
export const SEV = { ok: "#22c55e", warn: "#f59e0b", bad: "#ef4444" } as const;

export const VISUAL: Record<string, Visual> = {
  odisseu: { atributo: "bussola", toga: "#38bdf8", barba: true, cabelo: "#5a3210" },
  atlas: { atributo: "globo", toga: "#34d399", barba: true, pose: "erguendo" },
  hestia: { atributo: "nenhum", toga: "#f59e0b", cabelo: "#7c2d12", coroa: "louro" },
  egide: { atributo: "escudo", toga: "#a855f7", cabelo: "#1d1d2b", coroa: "raios" },
  hermes: { atributo: "caduceu", toga: "#06b6d4", cabelo: "#3a2a20" },
  prometeu: { atributo: "tocha", toga: "#ef4444", barba: true, cabelo: "#5a3210" },
  argos: { atributo: "nenhum", toga: "#10b981", cabelo: "#1d1d2b", cemOlhos: true, pose: "apontando" },
  mnemosine: { atributo: "pergaminho", toga: "#8b5cf6", cabelo: "#2a1646", coroa: "estrelas" },
  nemesis: { atributo: "balanca", toga: "#ec4899", cabelo: "#1d1d2b", coroa: "louro" },
  arquimedes: { atributo: "compasso", toga: "#0ea5e9", barba: true, cabelo: "#cbd5e1", pose: "apontando" },
  demeter: { atributo: "trigo", toga: "#16a34a", cabelo: "#a16207", coroa: "louro" },
  socrates: { atributo: "lanterna", toga: "#f43f5e", barba: true, cabelo: "#cbd5e1" },
};

// ---------------------------------------------------------------- cenários (um por guardião)
const ondaX = (f: number, k: number, de: number, ate: number, vel = 2) => de + ((f * vel + k * 97) % (ate - de));

function cenario(id: string, f: number, g: Guardiao): React.ReactNode {
  const n2 = g.delegacoes > 0;
  const nota = g.nota ?? 50;
  switch (id) {
    case "cerbero": // portão de ferro negro e brasas; a fila de tarefas esperando
      return (
        <g>
          <rect x={700} y={PISO - 200} width={220} height={200} fill="none" stroke="#1f1b24" strokeWidth={8} />
          {Array.from({ length: 9 }, (_, k) => <line key={k} x1={712 + k * 24} y1={PISO - 196} x2={712 + k * 24} y2={PISO} stroke="#1f1b24" strokeWidth={6} />)}
          {Array.from({ length: 9 }, (_, k) => <polygon key={"p" + k} points={`${706 + k * 24},${PISO - 196} ${712 + k * 24},${PISO - 214} ${718 + k * 24},${PISO - 196}`} fill="#1f1b24" />)}
          {Array.from({ length: 10 }, (_, k) => <circle key={"b" + k} cx={ondaX(f, k, 690, 940, 0.7)} cy={PISO - 8 - ((f * 1.3 + k * 23) % 120)} r={3} fill="#f97316" opacity={0.8 - ((f * 1.3 + k * 23) % 120) / 160} />)}
          {[0, 1, 2, 3].map((k) => <rect key={"t" + k} x={960 + k * 56} y={PISO - 40} width={46} height={34} rx={6} fill="#fff7ed" stroke={LINHA} strokeWidth={2.5} />)}
          {n2 ? <g transform={`translate(810 ${PISO - 250 + Math.sin(f / 20) * 4})`}><polygon points="-40,20 -30,-14 -14,6 0,-22 14,6 30,-14 40,20" fill="#3b0764" stroke={OURO} strokeWidth={3} strokeLinejoin="round" /></g> : null}
        </g>
      );
    case "odisseu": // mesa de cartas náuticas e a coruja luminosa de Atena
      return (
        <g>
          <rect x={600} y={PISO - 84} width={300} height={14} rx={4} fill="#8a5a10" stroke={LINHA} strokeWidth={3} />
          {[620, 880].map((x) => <rect key={x} x={x - 6} y={PISO - 70} width={12} height={70} fill="#5a3210" stroke={LINHA} strokeWidth={3} />)}
          {[0, 1, 2].map((k) => (
            <g key={k} transform={`translate(${640 + k * 86} ${PISO - 98}) rotate(${(k - 1) * 6})`}>
              <rect x={0} y={-6} width={72} height={20} fill="#dbeafe" stroke={LINHA} strokeWidth={2} />
              <path d="M6,6 q14,-10 28,0 t30,0" fill="none" stroke="#38bdf8" strokeWidth={2} />
            </g>
          ))}
          <g transform={`translate(1040 ${PISO - 150})`}>
            <rect x={-4} y={40} width={8} height={110} fill="#8a5a10" />
            <circle r={60} fill="#fde68a" opacity={n2 ? 0.45 + 0.2 * Math.sin(f / 8) : 0.15} />
            <ellipse cx={0} cy={10} rx={26} ry={32} fill="#a8a29e" stroke={LINHA} strokeWidth={3} />
            {[-1, 1].map((d) => <g key={d}><circle cx={d * 10} cy={0} r={9} fill="#fff" stroke={LINHA} strokeWidth={2} /><circle cx={d * 10} cy={0} r={4} fill={f % 90 < 5 ? "#a8a29e" : LINHA} /></g>)}
            <polygon points="-4,10 4,10 0,18" fill="#f59e0b" />
          </g>
        </g>
      );
    case "atlas": // colunas de esmeralda; engrenagens da esteira giram no globo; a balança de Têmis desce com delegação
      return (
        <g>
          <Coluna x={700} /><Coluna x={1180} />
          <g transform={`translate(${X + 30} ${PISO - 290}) rotate(${f * 2})`}>
            {Array.from({ length: 8 }, (_, k) => <rect key={k} x={-4} y={-20} width={8} height={8} fill="#64748b" transform={`rotate(${k * 45})`} />)}
            <circle r={14} fill="#94a3b8" stroke={LINHA} strokeWidth={2} />
          </g>
          {n2 ? <g transform={`translate(940 ${Math.min(150, 20 + (f % 400))})`}>
            <line x1={0} y1={-150} x2={0} y2={0} stroke={OURO} strokeWidth={2} />
            <line x1={-50} y1={0} x2={50} y2={0} stroke={OURO} strokeWidth={5} />
            {[-1, 1].map((d) => <path key={d} d={`M${d * 50 - 20},30 Q${d * 50},44 ${d * 50 + 20},30 Z`} fill={OURO} stroke={LINHA} strokeWidth={2} />)}
          </g> : null}
        </g>
      );
    case "hestia": // pira de bronze com chama âmbar; ânforas do SSD e do PostgreSQL
      return (
        <g>
          <g transform={`translate(720 ${PISO})`}>
            <polygon points="-50,0 50,0 36,-70 -36,-70" fill="#b45309" stroke={LINHA} strokeWidth={4} />
            <rect x={-60} y={-84} width={120} height={16} rx={4} fill="#d97706" stroke={LINHA} strokeWidth={3} />
            {["#f97316", "#f59e0b", "#fde68a"].map((c, j) => {
              const w = 40 - j * 12, h = (70 + (nota / 100) * 50) - j * 22, s = Math.sin(f / 5 + j) * w * 0.4;
              return <path key={j} d={`M0,-84 C${w},${-84 - h * 0.3} ${w * 0.6},${-84 - h * 0.7} ${s},${-84 - h} C${-w * 0.6},${-84 - h * 0.7} ${-w},${-84 - h * 0.3} 0,-84 Z`} fill={c} />;
            })}
          </g>
          {["SSD", "PG", "DRIVE"].map((r, k) => (
            <g key={r} transform={`translate(${900 + k * 100} ${PISO})`}>
              <path d="M-24,0 Q-34,-50 -16,-80 L-12,-96 L12,-96 L16,-80 Q34,-50 24,0 Z" fill="#c2410c" stroke={LINHA} strokeWidth={3} />
              <rect x={-14} y={-104} width={28} height={10} rx={3} fill="#9a3412" stroke={LINHA} strokeWidth={2} />
              <text x={0} y={-40} textAnchor="middle" fontFamily={PX} fontSize={10} fill="#fff7ed">{r}</text>
            </g>
          ))}
          {n2 ? Array.from({ length: 8 }, (_, k) => <circle key={k} cx={720 + Math.sin(f / 3 + k) * 60} cy={PISO - 150 - ((f * 3 + k * 20) % 120)} r={2.5} fill="#fde047" />) : null}
        </g>
      );
    case "egide": // repositórios varridos pelo radar; relâmpago de Zeus com delegação
      return (
        <g>
          {["gateway", "falador", "investig.", "pilulas", "obsidian"].map((r, k) => {
            const x = 700 + k * 110, varrido = ((f / 30) | 0) % 5 === k;
            return (
              <g key={r} transform={`translate(${x} ${PISO})`}>
                <rect x={-40} y={-90} width={80} height={90} rx={6} fill={varrido ? "#f3e8ff" : "#fafafa"} stroke={varrido ? "#a855f7" : LINHA} strokeWidth={varrido ? 4 : 2.5} />
                {[0, 1, 2, 3].map((j) => <line key={j} x1={-28} y1={-72 + j * 16} x2={28 - (j % 2) * 16} y2={-72 + j * 16} stroke="#cbd5e1" strokeWidth={4} strokeLinecap="round" />)}
                <text x={0} y={18} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{r}</text>
              </g>
            );
          })}
          {n2 && f % 120 < 10 ? <polygon points="880,0 910,0 890,90 930,90 850,230 870,120 840,120" fill="#fde047" stroke={LINHA} strokeWidth={3} /> : null}
        </g>
      );
    case "hermes": // nós conectados (WhatsApp, Webhooks, Falador) com mensagens voando
      {
        const nos: [string, number, number][] = [["WhatsApp", 720, 180], ["Webhooks", 920, 120], ["Falador", 1100, 200], ["Apps", 960, 290]];
        const linhas: [number, number][] = [[0, 1], [1, 2], [1, 3], [0, 3]];
        return (
          <g>
            {n2 ? <circle cx={920} cy={120} r={90 + Math.sin(f / 10) * 6} fill="#fde68a" opacity={0.3} /> : null}
            {linhas.map(([a, b], k) => <line key={k} x1={nos[a][1]} y1={nos[a][2]} x2={nos[b][1]} y2={nos[b][2]} stroke="#06b6d4" strokeWidth={3} strokeDasharray="8 6" />)}
            {linhas.map(([a, b], k) => {
              const t = ((f * 0.9 + k * 30) % 90) / 90, x = nos[a][1] + (nos[b][1] - nos[a][1]) * t, y = nos[a][2] + (nos[b][2] - nos[a][2]) * t;
              return <g key={"m" + k} transform={`translate(${x} ${y})`}><rect x={-12} y={-8} width={24} height={16} fill="#fff" stroke={LINHA} strokeWidth={2} /><path d="M-12,-8 L0,2 L12,-8" fill="none" stroke={LINHA} strokeWidth={2} /></g>;
            })}
            {nos.map(([n, x, y]) => <g key={n}><circle cx={x} cy={y} r={30} fill="#ecfeff" stroke="#06b6d4" strokeWidth={4} /><text x={x} y={y + 48} textAnchor="middle" fontFamily={SANS} fontSize={13} fill={LINHA}>{n}</text></g>)}
          </g>
        );
      }
    case "prometeu": // a tocha alimenta os cristais dos modelos (3B, 7B, 14B); constelação de Métis com delegação
      return (
        <g>
          {[["3B", 0.6], ["7B", 0.85], ["14B", 1.1]].map(([r, s], k) => {
            const x = 720 + k * 170, luz = 0.4 + 0.6 * Math.abs(Math.sin(f / 15 + k));
            return (
              <g key={r} transform={`translate(${x} ${PISO})`}>
                <rect x={-36} y={-40} width={72} height={40} fill="#efe6d6" stroke={LINHA} strokeWidth={3} />
                <g transform={`translate(0 -40) scale(${s})`}>
                  <polygon points="0,-110 34,-60 20,0 -20,0 -34,-60" fill="#fecaca" stroke={LINHA} strokeWidth={3} opacity={0.6 + luz * 0.4} />
                  <polygon points="0,-110 34,-60 0,-40" fill="#fff" opacity={0.5} />
                </g>
                <text x={0} y={-14} textAnchor="middle" fontFamily={PX} fontSize={11} fill={LINHA}>{r}</text>
              </g>
            );
          })}
          {n2 ? Array.from({ length: 9 }, (_, k) => <text key={k} x={700 + k * 60} y={70 + ((k * 37) % 40)} fontSize={14} fill={OURO} opacity={0.4 + 0.6 * Math.abs(Math.sin(f / 12 + k))}>★</text>) : null}
        </g>
      );
    case "argos": // painéis de pulso das apps; flecha de Ártemis com delegação
      return (
        <g>
          {["gateway", "falador", "investig.", "pilulas", "obsidian"].map((a, k) => {
            const x = 640 + k * 118;
            const pts = Array.from({ length: 12 }, (_, j) => `${j * 7},${(j + ((f / 3) | 0) + k) % 6 === 0 ? -18 : (j % 2) * 3}`).join(" ");
            return (
              <g key={a} transform={`translate(${x} ${PISO - 160})`}>
                <rect x={-6} y={-30} width={96} height={64} rx={6} fill="#0f172a" stroke="#10b981" strokeWidth={3} />
                <polyline points={pts} transform="translate(2 6)" fill="none" stroke="#34d399" strokeWidth={2.5} />
                <text x={42} y={54} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{a}</text>
              </g>
            );
          })}
          {n2 ? <g transform={`translate(${600 + ((f * 6) % 700)} 90)`}><line x1={-40} y1={0} x2={20} y2={0} stroke="#e2e8f0" strokeWidth={4} /><polygon points="20,-7 34,0 20,7" fill="#e2e8f0" /></g> : null}
        </g>
      );
    case "mnemosine": // o templo do OpenMetadata ligado por fios de linhagem aos pergaminhos
      return (
        <g>
          <g transform={`translate(980 ${PISO})`}>
            <polygon points="-130,-170 0,-220 130,-170" fill="#ede9fe" stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
            <rect x={-130} y={-170} width={260} height={14} fill="#ddd6fe" stroke={LINHA} strokeWidth={3} />
            {[-100, -50, 0, 50, 100].map((x) => <rect key={x} x={x - 9} y={-156} width={18} height={146} fill="#f5f3ff" stroke={LINHA} strokeWidth={2.5} />)}
            <rect x={-140} y={-12} width={280} height={12} fill="#ddd6fe" stroke={LINHA} strokeWidth={3} />
          </g>
          {[0, 1, 2, 3].map((k) => {
            const x = 640 + k * 50, y = 140 + Math.sin(f / 20 + k) * 10 + k * 28;
            return (
              <g key={k}>
                <path d={`M${x + 12},${y} Q${(x + 980) / 2},${y - 60} 900,${PISO - 150}`} fill="none" stroke="#8b5cf6" strokeWidth={2} strokeDasharray="5 5" strokeDashoffset={-f} />
                <rect x={x} y={y - 16} width={24} height={32} fill="#f5f3ff" stroke={LINHA} strokeWidth={2} />
              </g>
            );
          })}
          {n2 ? <g transform="translate(1180 110)"><rect x={-26} y={-18} width={52} height={36} rx={4} fill={OURO} stroke={LINHA} strokeWidth={3} /><line x1={0} y1={-18} x2={0} y2={18} stroke={LINHA} strokeWidth={2} /></g> : null}
        </g>
      );
    case "nemesis": // eventos de auditoria caindo na balança; o cristal de Dike com delegação
      return (
        <g>
          {Array.from({ length: 10 }, (_, k) => {
            const t = ((f * 1.2 + k * 17) % 120) / 120;
            return <circle key={k} cx={700 + k * 48} cy={60 + t * (PISO - 80)} r={6} fill={k % 4 === 0 ? "#ef4444" : "#ec4899"} opacity={1 - t * 0.7} />;
          })}
          {n2 ? <g transform={`translate(1120 ${PISO - 60})`}><polygon points="0,-60 26,-20 0,0 -26,-20" fill="#f0abfc" stroke={LINHA} strokeWidth={3} opacity={0.6 + 0.4 * Math.sin(f / 6)} /></g> : null}
        </g>
      );
    case "arquimedes": { // ergue o templo grego: uma coluna por pilar real (pronta, em obra ou só a base), grua levando blocos
      const pil = g.slos.length ? g.slos : Array.from({ length: 8 }, () => ({ nome: "", sev: "warn" as const }));
      const TOPO = PISO - 190, xs = pil.map((_, k) => 620 + k * 76);
      const altura = (s: typeof pil[number]) => (s.sev === "ok" ? 170 : s.sev === "warn" ? 100 : 30);
      const obras = pil.map((s, k) => (s.sev === "ok" ? -1 : k)).filter((k) => k >= 0);
      const ciclo = 150, alvo = obras.length ? obras[Math.floor(f / ciclo) % obras.length] : -1;
      const p = (f % ciclo) / ciclo;                       // 0..1: sobe do chão, anda, desce na coluna
      const bx = alvo < 0 ? 0 : p < 0.3 ? 560 : p < 0.7 ? 560 + ((p - 0.3) / 0.4) * (xs[alvo] - 560) : xs[alvo];
      const by = alvo < 0 ? 0 : p < 0.3 ? PISO - 20 - (p / 0.3) * 200 : p < 0.7 ? PISO - 220 : PISO - 220 + ((p - 0.7) / 0.3) * (220 - altura(pil[alvo]) - 16);
      const tudo = obras.length === 0;
      return (
        <g>
          {/* base do templo (estilóbato) */}
          <rect x={590} y={PISO - 14} width={xs[xs.length - 1] - 560} height={14} fill="#efe6d6" stroke={LINHA} strokeWidth={3} />
          {pil.map((s, k) => {
            const h = altura(s), x = xs[k];
            return (
              <g key={k}>
                <rect x={x - 15} y={PISO - 14 - h} width={30} height={h} fill="#f8f4ec" stroke={LINHA} strokeWidth={2.5} />
                {[-6, 0, 6].map((d) => <line key={d} x1={x + d} y1={PISO - 10 - h} x2={x + d} y2={PISO - 18} stroke="#cbbfa9" strokeWidth={2} />)}
                {s.sev === "ok" ? <rect x={x - 22} y={PISO - 26 - h} width={44} height={12} fill="#f8f4ec" stroke={LINHA} strokeWidth={2.5} /> : null}
                {/* andaime nas colunas em obra */}
                {s.sev !== "ok" ? <g stroke="#a16207" strokeWidth={3}>
                  <line x1={x - 24} y1={PISO - 14} x2={x - 24} y2={TOPO + 10} /><line x1={x + 24} y1={PISO - 14} x2={x + 24} y2={TOPO + 10} />
                  {[0, 1, 2].map((j) => <line key={j} x1={x - 24} y1={PISO - 50 - j * 45} x2={x + 24} y2={PISO - 50 - j * 45} />)}
                </g> : null}
                <circle cx={x} cy={PISO + 26} r={7} fill={SEV[s.sev]} stroke={LINHA} strokeWidth={2} />
              </g>
            );
          })}
          {/* frontão: inteiro quando todos os pilares estão prontos; senão, só o risco */}
          <polygon points={`${xs[0] - 30},${TOPO - 4} ${(xs[0] + xs[xs.length - 1]) / 2},${TOPO - 54} ${xs[xs.length - 1] + 30},${TOPO - 4}`}
            fill={tudo ? "#f8f4ec" : "none"} stroke={tudo ? LINHA : "#0ea5e9"} strokeWidth={tudo ? 3 : 2} strokeDasharray={tudo ? undefined : "8 6"} strokeDashoffset={-f} />
          {/* grua de madeira: o braço leva um bloco de mármore até a coluna em obra */}
          {alvo >= 0 ? <g>
            <line x1={560} y1={PISO} x2={560} y2={PISO - 250} stroke="#8a5a10" strokeWidth={8} />
            <line x1={540} y1={PISO - 250} x2={xs[xs.length - 1] + 20} y2={PISO - 250} stroke="#8a5a10" strokeWidth={6} />
            <line x1={bx} y1={PISO - 250} x2={bx} y2={by} stroke={LINHA} strokeWidth={1.5} />
            <rect x={bx - 14} y={by} width={28} height={16} fill="#efe6d6" stroke={LINHA} strokeWidth={2.5} />
          </g> : <text x={(xs[0] + xs[xs.length - 1]) / 2} y={TOPO - 66} textAnchor="middle" fontFamily={PX} fontSize={12} fill={LINHA}>TEMPLO COMPLETO</text>}
        </g>
      );
    }
    case "demeter": // o celeiro e os silos dos bancos ligados por raízes (as FKs)
      return (
        <g>
          <g transform={`translate(700 ${PISO})`}>
            <rect x={-60} y={-110} width={120} height={110} fill="#b91c1c" stroke={LINHA} strokeWidth={4} />
            <polygon points="-70,-110 0,-160 70,-110" fill="#7f1d1d" stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
            <rect x={-20} y={-60} width={40} height={60} fill="#fef3c7" stroke={LINHA} strokeWidth={3} />
          </g>
          {["gateway_db", "falador_db", "investig._db"].map((b, k) => {
            const x = 880 + k * 120;
            return (
              <g key={b}>
                <path d={`M${x},${PISO + 4} C${x - 40},${PISO + 30} ${760},${PISO + 30} 720,${PISO + 4}`} fill="none" stroke="#84cc16" strokeWidth={3} opacity={0.5 + 0.5 * Math.abs(Math.sin(f / 15 + k))} />
                <rect x={x - 30} y={PISO - 150} width={60} height={150} rx={4} fill="#d1d5db" stroke={LINHA} strokeWidth={3} />
                <ellipse cx={x} cy={PISO - 150} rx={30} ry={10} fill="#e5e7eb" stroke={LINHA} strokeWidth={3} />
                <text x={x} y={PISO - 70} textAnchor="middle" fontFamily={SANS} fontSize={10} fill={LINHA}>{b}</text>
              </g>
            );
          })}
          {n2 ? <circle cx={900} cy={PISO + 30} r={30} fill="#eab308" opacity={0.3 + 0.3 * Math.sin(f / 8)} /> : null}
        </g>
      );
    case "socrates": // os templos que ele cobra, com as setas de "Por quê?"
      return (
        <g>
          {["Olimpo", "N1", "N2"].map((t, k) => (
            <g key={t} transform={`translate(${760 + k * 190} ${PISO})`}>
              <polygon points="-56,-100 0,-130 56,-100" fill="#fafafa" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
              {[-40, -14, 14, 40].map((x) => <rect key={x} x={x - 6} y={-100} width={12} height={100} fill="#fafafa" stroke={LINHA} strokeWidth={2} />)}
              <text x={0} y={18} textAnchor="middle" fontFamily={SANS} fontSize={13} fill={LINHA}>{t}</text>
            </g>
          ))}
          {[0, 1].map((k) => {
            const t = ((f * 1.4 + k * 60) % 120) / 120, x = 780 + k * 190 + t * 150;
            return <text key={k} x={x} y={PISO - 150 - Math.sin(t * Math.PI) * 40} fontFamily={PX} fontSize={11} fill="#f43f5e" opacity={1 - t * 0.6}>Por quê?</text>;
          })}
        </g>
      );
    default:
      return null;
  }
}
const PLACA_CERBERO = (nota: number | null, pausado: boolean): { texto: string; cor: string; pose: PoseCerbero } =>
  pausado ? { texto: "LIVRE", cor: "#4f8fc0", pose: "dormindo" }
    : nota === null ? { texto: "AGUARDE", cor: "#e0a020", pose: "normal" }
    : nota >= 80 ? { texto: "SIGA", cor: "#2f9e5a", pose: "feliz" }
    : nota >= 55 ? { texto: "AGUARDE", cor: "#e0a020", pose: "oculos" }
    : { texto: "PARE", cor: "#c0392b", pose: "normal" };

export const CenaGuardiao: React.FC<PropsGuardiao> = ({ g, carregando }) => {
  const f = useCurrentFrame();
  const tp = useDesde(g?.pausado ?? false);
  const anda = useAndar(g?.id === "socrates" ? (Math.floor(f / 180) % 2 ? 560 : 300) : X, 3);
  if (g === null) {
    return (
      <svg viewBox="0 0 1280 400" width="100%" height="100%">
        <Ceu humor="noite" /><Chao />
        <text x={640} y={200} textAnchor="middle" fontFamily={SANS} fontSize={22} fill="#e2e8f0">{carregando ? "O guardião está chegando…" : "Sem notícia do Panteão agora."}</text>
      </svg>
    );
  }
  const v = VISUAL[g.id];
  const dormindo = g.pausado || !g.ativo;
  const pose: Pose = dormindo ? "sentado" : g.id === "socrates" && anda.andando ? "andando" : v?.pose ?? "segurando";
  const inclina = g.nota === null ? 0 : Math.max(-1, Math.min(1, (g.nota - 50) / 50));
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor={humorDaNota(g.nota)} />
      <Nuvens cor={humorDaNota(g.nota) === "tempestade" ? "#8a90a8" : "#fff"} n={3} />
      <Chao />
      {cenario(g.id, f, g)}
      {g.id === "cerbero"
        ? (() => { const p = PLACA_CERBERO(g.nota, dormindo); return (
            <g transform={`translate(${X + 40} ${PISO})`}><Cerbero pose={p.pose} f={f} tp={tp} placa={{ cor: p.cor, texto: p.texto, esc: 1, bal: Math.sin(f / 20) * 4 }} /></g>); })()
        : v ? (
          <g transform={`translate(${g.id === "socrates" ? anda.x : X} ${PISO})`}>
            <Deus f={f} pose={pose} atributo={v.atributo} toga={v.toga} cabelo={v.cabelo} barba={v.barba} coroa={v.coroa}
              cemOlhos={v.cemOlhos} inclina={inclina} chama={0.5 + ((g.nota ?? 50) / 100)} olhos={dormindo ? "fechados" : "abertos"}
              espelhar={g.id === "socrates" && anda.esquerda} />
          </g>
        ) : null}
      {dormindo ? [0, 1, 2].map((k) => { const z = (f + k * 30) % 90; return <text key={k} x={X + 30 + z * 0.4} y={PISO - 220 - z * 0.6} fontFamily={PX} fontSize={14 + k * 3} fill="#e2e8f0" opacity={Math.sin((z / 90) * Math.PI)}>Z</text>; }) : null}
      {/* uma gema por meta (SLO), no chão: verde ok, amarelo atenção, vermelho fora */}
      {g.slos.map((s, k) => (
        <g key={k} transform={`translate(${40 + k * 30} ${PISO + 24})`}>
          <polygon points="0,-10 9,0 0,10 -9,0" fill={SEV[s.sev]} stroke={LINHA} strokeWidth={2} opacity={s.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />
        </g>
      ))}
      <Placa nome={`${g.nome}`} papel={g.epiteto} cor={g.cor} />
      <Numero x={1110} y={64} valor={g.nota === null ? "—" : `${Math.round(g.nota)}%`} rotulo="nota das metas" />
      {g.delegacoes > 0 ? (
        <g transform="translate(1100 104)">
          <rect x={-10} y={0} width={160} height={30} rx={15} fill="#fffaf0" stroke={LINHA} strokeWidth={2.5} />
          <text x={70} y={20} textAnchor="middle" fontFamily={SANS} fontSize={13} fill={LINHA}>{`N2 ${g.n2} · ${g.delegacoes}`}</text>
        </g>
      ) : null}
      <Fala texto={g.frase} x={520} y={20} largura={520} />
    </svg>
  );
};
