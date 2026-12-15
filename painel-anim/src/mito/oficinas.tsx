import React from "react";
import type { Pose } from "./Deus";
import { LINHA, OURO, PISO, PX, SANS } from "./Palco";
import { detalhe, meta, type Guardiao } from "./dados";

// A oficina de cada guardião: ele anda por uma rota de trabalho e cada meta real (SLO) vira um objeto da cena.
// Sem dado, a cena usa um valor neutro e continua viva.

export type Parada = { x: number; pose: Pose; q: number };
export type Pilar = { nome: string; icone: string; score: number };
export const SEV = { ok: "#22c55e", warn: "#f59e0b", bad: "#ef4444" } as const;
const cor = (bom: boolean, medio = false) => (bom ? SEV.ok : medio ? SEV.warn : SEV.bad);
const n0 = (v: number | null, padrao = 0) => (v === null ? padrao : v);
const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

/** Rota de trabalho: onde o guardião para, com que gesto e por quantos quadros. */
export const ROTAS: Record<string, Parada[]> = {
  odisseu: [{ x: 330, pose: "segurando", q: 90 }, { x: 560, pose: "apontando", q: 120 }, { x: 440, pose: "segurando", q: 90 }],
  atlas: [{ x: 360, pose: "erguendo", q: 160 }, { x: 420, pose: "erguendo", q: 160 }],
  hestia: [{ x: 430, pose: "segurando", q: 110 }, { x: 640, pose: "apontando", q: 90 }, { x: 760, pose: "apontando", q: 90 }, { x: 880, pose: "apontando", q: 90 }],
  egide: [{ x: 420, pose: "segurando", q: 150 }, { x: 520, pose: "segurando", q: 150 }],
  hermes: [{ x: 300, pose: "segurando", q: 70 }, { x: 640, pose: "segurando", q: 70 }, { x: 900, pose: "segurando", q: 70 }, { x: 1140, pose: "segurando", q: 70 }],
  prometeu: [{ x: 330, pose: "segurando", q: 90 }, { x: 560, pose: "segurando", q: 80 }, { x: 740, pose: "segurando", q: 80 }, { x: 920, pose: "segurando", q: 80 }],
  argos: [{ x: 340, pose: "apontando", q: 110 }, { x: 480, pose: "apontando", q: 110 }],
  mnemosine: [{ x: 360, pose: "segurando", q: 100 }, { x: 460, pose: "apontando", q: 90 }],
  nemesis: [{ x: 420, pose: "segurando", q: 160 }, { x: 640, pose: "apontando", q: 90 }],
  arquimedes: [{ x: 360, pose: "apontando", q: 120 }, { x: 520, pose: "apontando", q: 120 }],
  demeter: [{ x: 380, pose: "segurando", q: 90 }, { x: 615, pose: "segurando", q: 90 }, { x: 835, pose: "segurando", q: 90 }, { x: 1055, pose: "segurando", q: 90 }],
  socrates: [{ x: 320, pose: "segurando", q: 80 }, { x: 560, pose: "apontando", q: 90 }, { x: 800, pose: "apontando", q: 90 }, { x: 1040, pose: "apontando", q: 90 }],
};

/** Parada atual da rota (o ciclo se repete). */
export function paradaAtual(rota: Parada[], f: number): number {
  const total = rota.reduce((s, p) => s + p.q, 0);
  let t = f % total;
  for (let i = 0; i < rota.length; i++) { if (t < rota[i].q) return i; t -= rota[i].q; }
  return 0;
}

// ---------------------------------------------------------------- peças
const Cartao: React.FC<{ x: number; y: number; c?: string; rot?: number; txt?: string }> = ({ x, y, c = "#fff7ed", rot = 0, txt }) => (
  <g transform={`translate(${x} ${y}) rotate(${rot})`}>
    <rect x={-18} y={-13} width={36} height={26} rx={4} fill={c} stroke={LINHA} strokeWidth={2.5} />
    <line x1={-11} y1={-4} x2={11} y2={-4} stroke="#94a3b8" strokeWidth={2} /><line x1={-11} y1={4} x2={5} y2={4} stroke="#94a3b8" strokeWidth={2} />
    {txt ? <text y={-18} textAnchor="middle" fontFamily={SANS} fontSize={10} fill={LINHA}>{txt}</text> : null}
  </g>
);
/** Ampulheta: `cheia` 0..1 é quanto da areia ainda está em cima (espera longa = muita areia presa). */
const Ampulheta: React.FC<{ x: number; y: number; cheia: number; f: number; rotulo: string }> = ({ x, y, cheia, f, rotulo }) => {
  const c = Math.max(0.05, Math.min(1, cheia));
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect x={-24} y={-52} width={48} height={8} fill="#8a5a10" stroke={LINHA} strokeWidth={2} /><rect x={-24} y={44} width={48} height={8} fill="#8a5a10" stroke={LINHA} strokeWidth={2} />
      <path d="M-18,-44 L18,-44 L2,0 L18,44 L-18,44 L-2,0 Z" fill="#e0f2fe" stroke={LINHA} strokeWidth={2.5} />
      <path d={`M${-18 * c},${-44 + (1 - c) * 40} L${18 * c},${-44 + (1 - c) * 40} L2,0 L-2,0 Z`} fill="#f59e0b" />
      <path d={`M-18,44 L18,44 L${12 * (1 - c)},${44 - (1 - c) * 36} L${-12 * (1 - c)},${44 - (1 - c) * 36} Z`} fill="#f59e0b" />
      <line x1={0} y1={0} x2={0} y2={40} stroke="#f59e0b" strokeWidth={2} strokeDasharray="3 4" strokeDashoffset={-f} />
      <text y={70} textAnchor="middle" fontFamily={SANS} fontSize={11} fill={LINHA}>{rotulo}</text>
    </g>
  );
};
/** Ânfora com nível `nivel` 0..1+ (acima de 1 transborda). */
const Anfora: React.FC<{ x: number; nivel: number; rotulo: string; valor: string; f: number; c: string }> = ({ x, nivel, rotulo, valor, f, c }) => {
  const h = 110, nv = Math.min(1, Math.max(0, nivel));
  return (
    <g transform={`translate(${x} ${PISO})`}>
      <defs><clipPath id={`anf${x}`}><path d="M-30,0 Q-44,-60 -20,-96 L-14,-110 L14,-110 L20,-96 Q44,-60 30,0 Z" /></clipPath></defs>
      <path d="M-30,0 Q-44,-60 -20,-96 L-14,-110 L14,-110 L20,-96 Q44,-60 30,0 Z" fill="#fde7c8" stroke={LINHA} strokeWidth={3} />
      <g clipPath={`url(#anf${x})`}>
        <rect x={-46} y={-h * nv} width={92} height={h * nv} fill={c} opacity={0.85} />
        <path d={`M-46,${-h * nv} q12,${-4 + Math.sin(f / 6) * 3} 23,0 t23,0 t23,0 t23,0`} fill={c} />
      </g>
      {nivel > 1 ? [0, 1, 2].map((k) => { const t = ((f + k * 15) % 45) / 45; return <circle key={k} cx={16 + t * 22} cy={-110 + t * 100} r={4} fill={c} opacity={1 - t} />; }) : null}
      <rect x={-18} y={-120} width={36} height={10} rx={3} fill="#c2410c" stroke={LINHA} strokeWidth={2} />
      <text y={22} textAnchor="middle" fontFamily={PX} fontSize={10} fill={LINHA}>{rotulo}</text>
      <text y={-40} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={700} fill={LINHA}>{valor}</text>
    </g>
  );
};
const Templo: React.FC<{ x: number; w: number; h: number; c?: string; rotulo?: string; aceso?: boolean }> = ({ x, w, h, c = "#fafafa", rotulo, aceso = true }) => (
  <g transform={`translate(${x} ${PISO})`} opacity={aceso ? 1 : 0.55}>
    <polygon points={`${-w / 2 - 8},${-h} 0,${-h - 26} ${w / 2 + 8},${-h}`} fill={c} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
    {Array.from({ length: 4 }, (_, k) => <rect key={k} x={-w / 2 + 4 + k * ((w - 16) / 3)} y={-h} width={8} height={h} fill={c} stroke={LINHA} strokeWidth={2} />)}
    <rect x={-w / 2 - 6} y={-6} width={w + 12} height={6} fill={c} stroke={LINHA} strokeWidth={2} />
    {rotulo ? <text y={18} textAnchor="middle" fontFamily={SANS} fontSize={11} fill={LINHA}>{rotulo}</text> : null}
  </g>
);
const ondaT = (f: number, k: number, periodo: number) => ((f + k * (periodo / 3.3)) % periodo) / periodo;

// ---------------------------------------------------------------- oficinas
export function oficina(id: string, f: number, g: Guardiao, i: number, chegou: boolean, pilares: Pilar[]): React.ReactNode {
  const n2 = g.delegacoes > 0;
  switch (id) {
    case "cerbero": { // a fila de verdade esperando na cancela; um cartão passa de cada vez; ampulheta da espera p95
      const fila = Math.round(n0(meta(g, "fila_profundidade"), 3));
      const desenhados = Math.min(fila, 7);
      const passa = ondaT(f, 0, 100);
      const p95 = n0(meta(g, "espera_p95_s"), 60), ram = n0(meta(g, "margem_memoria_16gb"), 8);
      return (
        <g>
          <rect x={700} y={PISO - 200} width={150} height={200} fill="none" stroke="#1f1b24" strokeWidth={8} />
          {Array.from({ length: 6 }, (_, k) => <line key={k} x1={712 + k * 25} y1={PISO - 196} x2={712 + k * 25} y2={PISO - (passa > 0.2 && passa < 0.55 ? 150 : 0)} stroke="#1f1b24" strokeWidth={6} />)}
          {Array.from({ length: desenhados }, (_, k) => <Cartao key={k} x={900 + k * 36} y={PISO - 22 - (k % 2) * 4} c="#fff7ed" />)}
          {fila > desenhados ? <text x={900 + desenhados * 36} y={PISO - 48} fontFamily={PX} fontSize={11} fill={LINHA}>+{fila - desenhados}</text> : null}
          {fila > 0 ? <Cartao x={880 - passa * 320} y={PISO - 22 - Math.sin(passa * Math.PI) * 90} c="#dcfce7" rot={passa * 30} /> : null}
          <text x={1060} y={PISO - 60} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${fila} na fila`}</text>
          <Ampulheta x={620} y={180} cheia={p95 / 1800} f={f} rotulo={`espera p95 ${Math.round(p95 / 60)} min`} />
          {/* poço da RAM: nível = memória livre / 16 GB */}
          <g transform={`translate(1236 ${PISO})`}>
            <rect x={-28} y={-120} width={56} height={120} fill="#1e293b" stroke={LINHA} strokeWidth={3} />
            <rect x={-24} y={-116 + 112 * (1 - Math.min(1, ram / 16))} width={48} height={112 * Math.min(1, ram / 16)} fill={cor(ram >= 4.5, ram >= 2)} />
            <text y={-128} textAnchor="middle" fontFamily={SANS} fontSize={11} fill={LINHA}>{`RAM ${ram.toFixed(1)} GB`}</text>
          </g>
          {n2 ? <polygon points="745,110 755,86 768,102 775,80 782,102 795,86 805,110" fill="#3b0764" stroke={OURO} strokeWidth={2.5} strokeLinejoin="round" /> : null}
        </g>
      );
    }
    case "odisseu": { // cartões do Jira chegam pela mesa; ele carimba: pronto (verde) ou ajustar (âmbar), pela prontidão real
      const pront = n0(meta(g, "prontidao_cards"), 70), nota = n0(meta(g, "nota_media_pos"), 80);
      return (
        <g>
          {/* leme do navio */}
          <g transform={`translate(200 ${PISO - 120}) rotate(${f * 1.5})`}>
            <circle r={40} fill="none" stroke="#8a5a10" strokeWidth={8} />
            {Array.from({ length: 8 }, (_, k) => <line key={k} x1={0} y1={0} x2={0} y2={-56} stroke="#8a5a10" strokeWidth={6} strokeLinecap="round" transform={`rotate(${k * 45})`} />)}
          </g>
          <rect x={540} y={PISO - 70} width={680} height={14} rx={4} fill="#8a5a10" stroke={LINHA} strokeWidth={3} />
          {Array.from({ length: 6 }, (_, k) => {
            const t = ondaT(f, k, 180), x = 1200 - t * 620;
            const ok = ((k * 37 + Math.floor(f / 180) * 11) % 100) < pront;
            const carimbado = x < 620;
            return <Cartao key={k} x={x} y={PISO - 84} c={carimbado ? (ok ? "#dcfce7" : "#fef3c7") : "#fff7ed"} rot={carimbado ? -8 : 0} txt={carimbado ? (ok ? "pronto" : "ajustar") : undefined} />;
          })}
          {i === 1 && chegou ? <circle cx={600} cy={PISO - 84} r={22 + ((f % 30) / 30) * 14} fill="none" stroke="#38bdf8" strokeWidth={3} opacity={1 - (f % 30) / 30} /> : null}
          <text x={880} y={PISO - 24} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${detalhe(g, "prontidao_cards") || "cartões"} · ${Math.round(pront)}% prontos · nota ${nota.toFixed(1)}`}</text>
          <g transform={`translate(1210 ${PISO - 160})`}>
            <circle r={44} fill="#fde68a" opacity={n2 ? 0.45 + 0.2 * Math.sin(f / 8) : 0.12} />
            <ellipse cy={8} rx={20} ry={26} fill="#a8a29e" stroke={LINHA} strokeWidth={2.5} />
            {[-1, 1].map((d) => <g key={d}><circle cx={d * 8} cy={0} r={7} fill="#fff" stroke={LINHA} strokeWidth={2} /><circle cx={d * 8} cy={0} r={3} fill={f % 90 < 5 ? "#a8a29e" : LINHA} /></g>)}
          </g>
        </g>
      );
    }
    case "atlas": { // a esteira SDLC passa debaixo dele: cada card sobe para o deploy ou cai no poço dos erros (pela taxa real)
      const aprov = n0(meta(g, "cards_aprovados"), 50), erros = Math.round(n0(meta(g, "erros_aguardando"), 0)), lead = n0(meta(g, "dora_lead_time"), 600);
      const vel = Math.max(0.6, Math.min(2.5, 900 / Math.max(60, lead)));
      return (
        <g>
          <rect x={560} y={PISO - 40} width={560} height={16} rx={8} fill="#334155" stroke={LINHA} strokeWidth={3} />
          {Array.from({ length: 10 }, (_, k) => <g key={k} transform={`translate(${580 + k * 58} ${PISO - 32}) rotate(${f * 4 * vel})`}><circle r={7} fill="#94a3b8" stroke={LINHA} strokeWidth={2} /><line x1={-6} y1={0} x2={6} y2={0} stroke={LINHA} strokeWidth={2} /></g>)}
          {Array.from({ length: 5 }, (_, k) => {
            const t = ondaT(f * vel, k, 200), sobe = ((k * 53 + Math.floor((f * vel) / 200) * 7) % 100) < aprov;
            const x = 580 + Math.min(1, t / 0.8) * 540;
            const fim = Math.max(0, (t - 0.8) / 0.2);
            const y = PISO - 56 + (sobe ? -fim * 160 : fim * 60);
            return <Cartao key={k} x={x} y={y} c={fim > 0 ? (sobe ? "#dcfce7" : "#fee2e2") : "#e0f2fe"} rot={fim * (sobe ? -20 : 40)} />;
          })}
          <g transform={`translate(1150 ${PISO - 230})`}><line x1={0} y1={0} x2={0} y2={60} stroke={LINHA} strokeWidth={3} /><polygon points="0,0 40,12 0,24" fill={SEV.ok} stroke={LINHA} strokeWidth={2} /><text x={0} y={-8} fontFamily={PX} fontSize={10} fill={LINHA}>DEPLOY</text></g>
          {/* pedras dos erros sem tratamento, amontoadas aos pés dele */}
          {Array.from({ length: Math.min(erros, 30) }, (_, k) => <circle key={k} cx={250 + (k % 10) * 16 + (Math.floor(k / 10) % 2) * 8} cy={PISO - 6 - Math.floor(k / 10) * 13} r={8} fill="#7f1d1d" stroke={LINHA} strokeWidth={1.5} />)}
          <text x={330} y={PISO + 24} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${erros} erros esperando`}</text>
          <text x={840} y={PISO + 4} textAnchor="middle" fontFamily={SANS} fontSize={12} fill="#f8fafc">{`${Math.round(aprov)}% dos cards sobem · lead time ${Math.round(lead / 60)} min`}</text>
          {n2 ? <g transform={`translate(860 ${Math.min(130, 20 + (f % 400))})`}><line x1={0} y1={-130} x2={0} y2={0} stroke={OURO} strokeWidth={2} /><line x1={-40} y1={0} x2={40} y2={0} stroke={OURO} strokeWidth={5} /></g> : null}
        </g>
      );
    }
    case "hestia": { // ela alimenta a pira e confere as ânforas: SSD, PostgreSQL e backup, cada uma cheia pelo valor real
      const ssd = n0(meta(g, "ssd_uso_pct"), 50), livre = n0(meta(g, "ssd_livre_gb"), 50), pg = n0(meta(g, "pg_total_mb"), 2000), bk = n0(meta(g, "backup_idade_h"), 0);
      const chama = Math.max(0.5, Math.min(1.6, livre / 25));
      return (
        <g>
          <g transform={`translate(540 ${PISO})`}>
            <polygon points="-40,0 40,0 30,-60 -30,-60" fill="#b45309" stroke={LINHA} strokeWidth={3.5} />
            <rect x={-48} y={-72} width={96} height={14} rx={4} fill="#d97706" stroke={LINHA} strokeWidth={3} />
            {["#f97316", "#f59e0b", "#fde68a"].map((c, j) => {
              const w = (34 - j * 10) * chama, h = (90 - j * 24) * chama, s = Math.sin(f / 5 + j) * w * 0.4;
              return <path key={j} d={`M0,-72 C${w},${-72 - h * 0.3} ${w * 0.6},${-72 - h * 0.7} ${s},${-72 - h} C${-w * 0.6},${-72 - h * 0.7} ${-w},${-72 - h * 0.3} 0,-72 Z`} fill={c} />;
            })}
            {i === 0 && chegou ? <circle cx={0} cy={-80} r={10 + (f % 20)} fill="none" stroke="#fde047" strokeWidth={2} opacity={1 - (f % 20) / 20} /> : null}
          </g>
          <Anfora x={700} nivel={ssd / 100} rotulo="SSD" valor={`${Math.round(ssd)}%`} f={f} c={cor(ssd <= 85, ssd <= 92)} />
          <Anfora x={820} nivel={pg / 4096} rotulo="POSTGRES" valor={`${(pg / 1024).toFixed(1)} GB`} f={f} c={cor(pg <= 4096, pg <= 6144)} />
          <Anfora x={940} nivel={Math.max(0.1, 1 - bk / 36)} rotulo="BACKUP" valor={`${Math.round(bk)} h`} f={f} c={cor(bk <= 36)} />
          <text x={820} y={PISO - 150} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${livre.toFixed(1)} GB livres no SSD`}</text>
          {n2 ? Array.from({ length: 8 }, (_, k) => <circle key={k} cx={1100 + Math.sin(f / 3 + k) * 40} cy={PISO - 40 - ((f * 3 + k * 20) % 140)} r={2.5} fill="#fde047" />) : null}
          {n2 ? <text x={1100} y={PISO - 10} textAnchor="middle" fontFamily={PX} fontSize={10} fill={LINHA}>FORJA</text> : null}
        </g>
      );
    }
    case "egide": { // flechas (ataques) batem no escudo e caem; muralha com as portas públicas; SBOMs empilhados
      const postura = n0(meta(g, "postura_seg"), 90), portas = Math.round(n0(meta(g, "portas_publicas"), 0)), sboms = Math.round(n0(meta(g, "sboms_gerados"), 1));
      const segredos = Math.round(n0(meta(g, "criticas_segredos"), 0));
      return (
        <g>
          {Array.from({ length: 5 }, (_, k) => {
            const t = ondaT(f, k, 90), passa = ((k * 31) % 100) >= postura;
            const x = 1220 - t * (passa ? 900 : 660), y = 140 + k * 30 + (t > 0.95 && !passa ? (t - 0.95) * 800 : 0);
            return <g key={k} transform={`translate(${x} ${y}) rotate(${!passa && t > 0.95 ? 70 : 0})`}><line x1={0} y1={0} x2={34} y2={0} stroke="#475569" strokeWidth={3} /><polygon points="0,-5 -10,0 0,5" fill="#475569" /></g>;
          })}
          <rect x={880} y={PISO - 90} width={300} height={90} fill="#e7e5e4" stroke={LINHA} strokeWidth={3} />
          {Array.from({ length: 6 }, (_, k) => <rect key={k} x={884 + k * 50} y={PISO - 104} width={36} height={16} fill="#e7e5e4" stroke={LINHA} strokeWidth={2} />)}
          {Array.from({ length: 4 }, (_, k) => <rect key={"p" + k} x={905 + k * 70} y={PISO - 60} width={28} height={60} rx={14} fill={k < portas ? SEV.bad : "#57534e"} stroke={LINHA} strokeWidth={2} />)}
          <text x={1030} y={PISO + 22} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${portas} portas públicas · ${segredos} segredos críticos`}</text>
          {Array.from({ length: Math.min(sboms, 8) }, (_, k) => <rect key={"s" + k} x={620} y={PISO - 14 - k * 12} width={60} height={10} rx={3} fill="#f3e8ff" stroke={LINHA} strokeWidth={2} />)}
          <text x={650} y={PISO + 22} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${sboms} SBOMs`}</text>
          {n2 && f % 120 < 10 ? <polygon points="760,0 790,0 770,90 810,90 730,230 750,120 720,120" fill="#fde047" stroke={LINHA} strokeWidth={3} /> : null}
        </g>
      );
    }
    case "hermes": { // ele voa entre os templos das apps levando as mensagens; mortas caem; pendentes giram no ar
      const disp = n0(meta(g, "apps_disponiveis"), 100), pend = Math.round(n0(meta(g, "wa_pendentes"), 0)), mortos = Math.round(n0(meta(g, "wa_mortos"), 0)), wh = Math.round(n0(meta(g, "wh_falhos"), 0));
      const apps = ["WhatsApp", "Falador", "Investigador", "Pílulas"];
      const acesos = Math.round((disp / 100) * apps.length);
      return (
        <g>
          {apps.map((a, k) => <Templo key={a} x={300 + k * 280} w={90} h={90} rotulo={a} aceso={k < acesos} c={k === 0 ? "#dcfce7" : "#ecfeff"} />)}
          {Array.from({ length: Math.min(pend, 8) }, (_, k) => { const a = f / 20 + k; return <g key={k} transform={`translate(${300 + Math.cos(a) * 70} ${150 + Math.sin(a) * 26})`}><rect x={-10} y={-7} width={20} height={14} fill="#fff" stroke={LINHA} strokeWidth={2} /></g>; })}
          {Array.from({ length: Math.min(mortos + wh, 6) }, (_, k) => { const t = ondaT(f, k, 80); return <rect key={"m" + k} x={700 + k * 60} y={120 + t * 200} width={20} height={14} fill="#fee2e2" stroke={SEV.bad} strokeWidth={2} transform={`rotate(${t * 180} ${710 + k * 60} ${127 + t * 200})`} />; })}
          <text x={300} y={110} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${pend} pendentes`}</text>
          <text x={860} y={PISO + 36} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${Math.round(disp)}% das apps no ar · ${mortos} mortas · ${wh} webhooks falhos`}</text>
          {n2 ? <circle cx={1120} cy={120} r={60 + Math.sin(f / 10) * 6} fill="#fde68a" opacity={0.35} /> : null}
        </g>
      );
    }
    case "prometeu": { // ele leva a tocha aos cristais dos modelos; o titular brilha pelo acerto real; quarentena na jaula
      const acerto = n0(meta(g, "acerto_titular"), 80), quar = Math.round(n0(meta(g, "modelos_quarentena"), 0)), fracos = Math.round(n0(meta(g, "modelos_fracos"), 0));
      const titular = (detalhe(g, "acerto_titular").split("=")[1] || "titular").trim();
      const cristais: [string, number, boolean][] = [["3B", 0.6, false], ["7B", 0.8, fracos > 0], ["14B", 1.05, false]];
      return (
        <g>
          <g transform={`translate(420 ${PISO})`}><rect x={-30} y={-30} width={60} height={30} fill="#78350f" stroke={LINHA} strokeWidth={3} />
            {[0, 1, 2].map((j) => <path key={j} d={`M0,-30 C${16 - j * 5},-50 ${10 - j * 3},-70 ${Math.sin(f / 4 + j) * 6},${-90 + j * 20} C${-10 + j * 3},-70 ${-16 + j * 5},-50 0,-30 Z`} fill={["#ef4444", "#f97316", "#fde68a"][j]} />)}</g>
          {cristais.map(([r, s, rachado], k) => {
            const x = 640 + k * 180, aceso = i === k + 1 && chegou, luz = r === "14B" ? acerto / 100 : 0.5;
            return (
              <g key={r} transform={`translate(${x} ${PISO})`}>
                <rect x={-34} y={-36} width={68} height={36} fill="#efe6d6" stroke={LINHA} strokeWidth={3} />
                {aceso ? <circle cx={0} cy={-100} r={70} fill="#fecaca" opacity={0.5} /> : null}
                <g transform={`translate(0 -36) scale(${s})`}>
                  <polygon points="0,-110 34,-60 20,0 -20,0 -34,-60" fill="#fca5a5" stroke={LINHA} strokeWidth={3} opacity={0.35 + luz * 0.65} />
                  <polygon points="0,-110 34,-60 0,-40" fill="#fff" opacity={0.5} />
                  {rachado ? <polyline points="-10,-90 4,-60 -6,-40 8,-12" fill="none" stroke={LINHA} strokeWidth={3} /> : null}
                </g>
                <text y={-12} textAnchor="middle" fontFamily={PX} fontSize={11} fill={LINHA}>{r}</text>
                {r === "14B" ? <text y={22} textAnchor="middle" fontFamily={SANS} fontSize={11} fill={LINHA}>{`${curto(titular, 22)} · ${Math.round(acerto)}%`}</text> : null}
              </g>
            );
          })}
          {quar > 0 ? <g transform={`translate(1180 ${PISO})`}>
            <rect x={-36} y={-110} width={72} height={110} fill="none" stroke="#334155" strokeWidth={4} />
            {[-24, -8, 8, 24].map((x) => <line key={x} x1={x} y1={-110} x2={x} y2={0} stroke="#334155" strokeWidth={3} />)}
            <polygon points="0,-80 14,-56 8,-30 -8,-30 -14,-56" fill="#cbd5e1" stroke={LINHA} strokeWidth={2} />
            <text y={22} textAnchor="middle" fontFamily={SANS} fontSize={11} fill={LINHA}>{`${quar} em quarentena`}</text>
          </g> : null}
          {n2 ? Array.from({ length: 9 }, (_, k) => <text key={k} x={640 + k * 60} y={120 + ((k * 37) % 30)} fontSize={14} fill={OURO} opacity={0.4 + 0.6 * Math.abs(Math.sin(f / 12 + k))}>★</text>) : null}
        </g>
      );
    }
    case "argos": { // a torre de vigia: uma tela por app (as paradas em linha reta e alarme) e uma lâmpada por processo
      const paradas = detalhe(g, "apps_paradas").split(/,\s*/).filter((s) => s && !/nenhum/i.test(s));
      const procs = n0(meta(g, "procs_saudaveis"), 100), apps = ["gateway", "falador", "investigador", "pilulas"];
      const totalProcs = Number((detalhe(g, "procs_saudaveis").match(/\/(\d+)/) || [])[1] || 9);
      const okProcs = Math.round((procs / 100) * totalProcs);
      return (
        <g>
          {apps.map((a, k) => {
            const caiu = paradas.includes(a), x = 620 + k * 150;
            const pts = Array.from({ length: 14 }, (_, j) => `${j * 7},${caiu ? 0 : (j + ((f / 3) | 0) + k) % 7 === 0 ? -20 : (j % 2) * 3}`).join(" ");
            return (
              <g key={a} transform={`translate(${x} ${PISO - 190})`}>
                <rect x={-8} y={-34} width={116} height={70} rx={8} fill="#0f172a" stroke={caiu ? SEV.bad : "#10b981"} strokeWidth={caiu && f % 30 < 15 ? 6 : 3} />
                <polyline points={pts} transform="translate(4 6)" fill="none" stroke={caiu ? SEV.bad : "#34d399"} strokeWidth={2.5} />
                <text x={50} y={56} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{caiu ? `${a} PAROU` : a}</text>
              </g>
            );
          })}
          {Array.from({ length: Math.min(totalProcs, 12) }, (_, k) => (
            <g key={"p" + k} transform={`translate(${640 + k * 50} ${PISO - 40})`}>
              <circle r={12} fill={k < okProcs ? SEV.ok : SEV.bad} stroke={LINHA} strokeWidth={2} opacity={k < okProcs ? 1 : 0.5 + 0.5 * Math.sin(f / 6 + k)} />
            </g>
          ))}
          <text x={880} y={PISO + 4} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${okProcs}/${totalProcs} processos saudáveis`}</text>
          {paradas.length && f % 40 < 20 ? <text x={880} y={115} textAnchor="middle" fontFamily={PX} fontSize={12} fill={SEV.bad}>ALARME</text> : null}
          {n2 ? <g transform={`translate(${520 + ((f * 6) % 700)} 100)`}><line x1={-40} y1={0} x2={20} y2={0} stroke="#e2e8f0" strokeWidth={4} /><polygon points="20,-7 34,0 20,7" fill="#e2e8f0" /></g> : null}
        </g>
      );
    }
    case "mnemosine": { // ela tece fios de linhagem entre as estantes das apps e o templo do catálogo; farol do OpenMetadata no topo
      const om = n0(meta(g, "om_online"), 100), cob = n0(meta(g, "cobertura_catalogo"), 100), fks = n0(meta(g, "integridade_fks"), 100);
      const nApps = Number((detalhe(g, "cobertura_catalogo").match(/\/(\d+)/) || [])[1] || 6);
      const sync = Math.round((cob / 100) * nApps);
      return (
        <g>
          <g transform={`translate(1100 ${PISO})`}>
            <polygon points="-110,-170 0,-215 110,-170" fill="#ede9fe" stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
            {[-80, -40, 0, 40, 80].map((x) => <rect key={x} x={x - 8} y={-170} width={16} height={160} fill="#f5f3ff" stroke={LINHA} strokeWidth={2.5} />)}
            <rect x={-120} y={-12} width={240} height={12} fill="#ddd6fe" stroke={LINHA} strokeWidth={3} />
            <circle cx={0} cy={-228} r={12} fill={om >= 100 ? "#fde047" : SEV.bad} stroke={LINHA} strokeWidth={2} />
            {om >= 100 ? <circle cx={0} cy={-228} r={22 + (f % 30)} fill="none" stroke="#fde047" strokeWidth={2} opacity={1 - (f % 30) / 30} /> : null}
          </g>
          {Array.from({ length: nApps }, (_, k) => {
            const x = 580 + (k % 3) * 120, y = PISO - 40 - Math.floor(k / 3) * 120, ok = k < sync;
            return (
              <g key={k}>
                <path d={`M${x + 20},${y - 30} Q${(x + 1000) / 2},${y - 140} 1000,${PISO - 140}`} fill="none" stroke={ok ? "#8b5cf6" : SEV.bad} strokeWidth={ok ? 2.5 : 2} strokeDasharray={ok ? "6 6" : "2 8"} strokeDashoffset={-f} opacity={0.8} />
                <rect x={x - 22} y={y - 50} width={44} height={50} fill="#c4b5fd" stroke={LINHA} strokeWidth={2.5} />
                {[0, 1, 2].map((j) => <rect key={j} x={x - 16 + j * 12} y={y - 44} width={8} height={38} fill="#f5f3ff" stroke={LINHA} strokeWidth={1} />)}
              </g>
            );
          })}
          <text x={1100} y={PISO + 24} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${sync}/${nApps} apps no catálogo · FKs ${Math.round(fks)}%`}</text>
          {n2 ? <g transform="translate(860 120)"><rect x={-26} y={-18} width={52} height={36} rx={4} fill={OURO} stroke={LINHA} strokeWidth={3} /><line x1={0} y1={-18} x2={0} y2={18} stroke={LINHA} strokeWidth={2} /></g> : null}
        </g>
      );
    }
    case "nemesis": { // chove auditoria: os erros (vermelho, pela taxa real) caem no prato dela; os negados batem no portão
      const taxa = n0(meta(g, "taxa_erro_audit"), 5), negados = Math.round(n0(meta(g, "acessos_negados"), 0)), lat = n0(meta(g, "latencia_audit"), 500);
      return (
        <g>
          {Array.from({ length: 14 }, (_, k) => {
            const t = ondaT(f, k, 110), erro = ((k * 29) % 100) < taxa * 2;
            return <circle key={k} cx={480 + (k % 7) * 18 + (erro ? 30 : -30)} cy={60 + t * 200} r={5} fill={erro ? SEV.bad : "#a7f3d0"} opacity={1 - t * 0.5} />;
          })}
          <g transform={`translate(1000 ${PISO})`}>
            <rect x={-80} y={-150} width={160} height={150} fill="none" stroke="#475569" strokeWidth={6} />
            {[-50, -20, 10, 40].map((x) => <line key={x} x1={x} y1={-150} x2={x} y2={0} stroke="#475569" strokeWidth={4} />)}
            {Array.from({ length: Math.min(8, Math.ceil(negados / 25)) }, (_, k) => { const t = ondaT(f, k, 70); return <circle key={k} cx={240 - t * 160} cy={-40 - k * 12} r={6} fill="#f472b6" opacity={t > 0.95 ? 0 : 1} />; })}
            <text y={22} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${negados} acessos negados`}</text>
          </g>
          <Ampulheta x={760} y={190} cheia={lat / 2000 / 30} f={f} rotulo={`latência ${(lat / 1000).toFixed(1)} s`} />
          <text x={560} y={PISO + 36} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${taxa.toFixed(1)}% dos eventos com erro`}</text>
          {n2 ? <g transform={`translate(1200 ${PISO - 60})`}><polygon points="0,-50 22,-16 0,0 -22,-16" fill="#f0abfc" stroke={LINHA} strokeWidth={3} opacity={0.6 + 0.4 * Math.sin(f / 6)} /></g> : null}
        </g>
      );
    }
    case "arquimedes": { // ergue o templo grego: uma coluna por pilar real (pronta, em obra ou só a base); a grua leva blocos
      const pil: Pilar[] = pilares.length ? pilares : g.slos.map((s) => ({ nome: s.nome, icone: "", score: s.sev === "ok" ? 100 : s.sev === "warn" ? 60 : 20 }));
      if (!pil.length) return null;
      const xs = pil.map((_, k) => 620 + k * (560 / Math.max(1, pil.length - 1)));
      const altura = (p: Pilar) => 20 + (Math.max(0, Math.min(100, p.score)) / 100) * 150;
      const TOPO = PISO - 14 - 170;
      const obras = pil.map((p, k) => (p.score >= 80 ? -1 : k)).filter((k) => k >= 0);
      const ciclo = 150, alvo = obras.length ? obras[Math.floor(f / ciclo) % obras.length] : -1, p = (f % ciclo) / ciclo;
      const bx = alvo < 0 ? 0 : p < 0.3 ? 560 : p < 0.7 ? 560 + ((p - 0.3) / 0.4) * (xs[alvo] - 560) : xs[alvo];
      const by = alvo < 0 ? 0 : p < 0.3 ? PISO - 20 - (p / 0.3) * 200 : p < 0.7 ? PISO - 220 : PISO - 220 + ((p - 0.7) / 0.3) * (220 - altura(pil[alvo]) - 16);
      const tudo = obras.length === 0;
      return (
        <g>
          <rect x={590} y={PISO - 14} width={xs[xs.length - 1] - 560} height={14} fill="#efe6d6" stroke={LINHA} strokeWidth={3} />
          {pil.map((pl, k) => {
            const h = altura(pl), x = xs[k], pronto = pl.score >= 80;
            return (
              <g key={k}>
                <rect x={x - 15} y={PISO - 14 - h} width={30} height={h} fill="#f8f4ec" stroke={LINHA} strokeWidth={2.5} />
                {[-6, 0, 6].map((d) => <line key={d} x1={x + d} y1={PISO - 10 - h} x2={x + d} y2={PISO - 18} stroke="#cbbfa9" strokeWidth={2} />)}
                {pronto ? <rect x={x - 22} y={PISO - 26 - h} width={44} height={12} fill="#f8f4ec" stroke={LINHA} strokeWidth={2.5} /> : null}
                {!pronto ? <g stroke="#a16207" strokeWidth={3}>
                  <line x1={x - 24} y1={PISO - 14} x2={x - 24} y2={TOPO + 10} /><line x1={x + 24} y1={PISO - 14} x2={x + 24} y2={TOPO + 10} />
                  {[0, 1, 2].map((j) => <line key={j} x1={x - 24} y1={PISO - 50 - j * 45} x2={x + 24} y2={PISO - 50 - j * 45} />)}
                </g> : null}
                <text x={x} y={PISO + 22} textAnchor="middle" fontSize={16}>{pl.icone || "🏛️"}</text>
                <text x={x} y={PISO + 38} textAnchor="middle" fontFamily={PX} fontSize={9} fill={cor(pl.score >= 80, pl.score >= 50)}>{Math.round(pl.score)}%</text>
              </g>
            );
          })}
          <polygon points={`${xs[0] - 30},${TOPO - 4} ${(xs[0] + xs[xs.length - 1]) / 2},${TOPO - 54} ${xs[xs.length - 1] + 30},${TOPO - 4}`}
            fill={tudo ? "#f8f4ec" : "none"} stroke={tudo ? LINHA : "#0ea5e9"} strokeWidth={tudo ? 3 : 2} strokeDasharray={tudo ? undefined : "8 6"} strokeDashoffset={-f} />
          {alvo >= 0 ? <g>
            <line x1={560} y1={PISO} x2={560} y2={PISO - 250} stroke="#8a5a10" strokeWidth={8} />
            <line x1={540} y1={PISO - 250} x2={xs[xs.length - 1] + 20} y2={PISO - 250} stroke="#8a5a10" strokeWidth={6} />
            <line x1={bx} y1={PISO - 250} x2={bx} y2={by} stroke={LINHA} strokeWidth={1.5} />
            <rect x={bx - 14} y={by} width={28} height={16} fill="#efe6d6" stroke={LINHA} strokeWidth={2.5} />
            <text x={Math.min(xs[alvo], 1000)} y={PISO - 262} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={700} fill={LINHA}>{`em obra: ${curto(pil[alvo].nome, 40)}`}</text>
          </g> : <text x={(xs[0] + xs[xs.length - 1]) / 2} y={TOPO - 66} textAnchor="middle" fontFamily={PX} fontSize={12} fill={LINHA}>TEMPLO COMPLETO</text>}
        </g>
      );
    }
    case "demeter": { // um silo por banco; o sem chave primária está rachado; raízes soltas (colunas sem FK) e grãos órfãos no chão
      const semPk = Math.round(n0(meta(g, "tabelas_sem_pk"), 0)), semFk = Math.round(n0(meta(g, "colunas_sem_fk"), 0));
      const orfaos = Number((detalhe(g, "colunas_sem_fk").match(/(\d+)\s*órf/) || [])[1] || 0);
      const nBancos = Number((detalhe(g, "bancos_saude_pct").match(/(\d+)\s*bancos/) || [])[1] || 6);
      return (
        <g>
          {Array.from({ length: Math.min(nBancos, 7) }, (_, k) => {
            const x = 560 + k * 110, rachado = k < semPk, perto = Math.abs(x - [380, 615, 835, 1055][i]) < 70 && chegou;
            return (
              <g key={k}>
                <path d={`M${x},${PISO} C${x - 30},${PISO + 30} ${x - 80},${PISO + 30} ${x - 110},${PISO}`} fill="none" stroke="#84cc16" strokeWidth={3} opacity={k === 0 ? 0 : 0.8} />
                <rect x={x - 30} y={PISO - 150} width={60} height={150} rx={4} fill={perto ? "#e5e7eb" : "#d1d5db"} stroke={LINHA} strokeWidth={3} />
                <ellipse cx={x} cy={PISO - 150} rx={30} ry={10} fill="#e5e7eb" stroke={LINHA} strokeWidth={3} />
                {rachado ? <polyline points={`${x - 8},${PISO - 140} ${x + 6},${PISO - 110} ${x - 4},${PISO - 80} ${x + 8},${PISO - 50}`} fill="none" stroke={LINHA} strokeWidth={3} /> : null}
                {rachado ? <text x={x} y={PISO - 166} textAnchor="middle" fontFamily={PX} fontSize={11} fill={SEV.bad}>SEM PK</text> : null}
              </g>
            );
          })}
          {Array.from({ length: Math.min(semFk, 12) }, (_, k) => <path key={"r" + k} d={`M${560 + k * 52},${PISO + 4} q${Math.sin(f / 15 + k) * 12},20 ${-6 + (k % 3) * 6},40`} fill="none" stroke="#a16207" strokeWidth={2.5} />)}
          {Array.from({ length: Math.min(Math.ceil(orfaos / 15), 60) }, (_, k) => <ellipse key={"g" + k} cx={300 + ((k * 97) % 900)} cy={PISO + 8 + ((k * 13) % 30)} rx={3} ry={5} fill="#eab308" transform={`rotate(${k * 40} ${300 + ((k * 97) % 900)} ${PISO + 8 + ((k * 13) % 30)})`} />)}
          <text x={860} y={PISO - 176} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${nBancos} bancos · ${semPk} sem PK · ${semFk} colunas sem FK · ${orfaos} órfãos`}</text>
          {n2 ? <circle cx={900} cy={PISO + 30} r={30} fill="#eab308" opacity={0.3 + 0.3 * Math.sin(f / 8)} /> : null}
        </g>
      );
    }
    case "socrates": { // a ágora: uma lâmpada por KPI (verde, atenção, ruim); ele passa com a lanterna e pergunta "Por quê?" aos vermelhos
      const verdes = Number((detalhe(g, "kpis_no_verde").match(/(\d+)\/(\d+)/) || [])[1] || 48);
      const total = Number((detalhe(g, "kpis_no_verde").match(/(\d+)\/(\d+)/) || [])[2] || 111);
      const ruins = Math.round(n0(meta(g, "kpis_ruins"), 0));
      const cols = 28, lado = 13;
      const xAtual = [320, 560, 800, 1040][i] ?? 560;
      return (
        <g>
          <rect x={460} y={PISO - 230} width={cols * (lado + 5) + 20} height={Math.ceil(total / cols) * (lado + 5) + 24} rx={6} fill="#fafaf9" stroke={LINHA} strokeWidth={3} />
          {Array.from({ length: total }, (_, k) => {
            const sev = k < verdes ? "ok" : k < total - ruins ? "warn" : "bad";
            const x = 472 + (k % cols) * (lado + 5), y = PISO - 218 + Math.floor(k / cols) * (lado + 5);
            const perto = Math.abs(x - xAtual) < 80 && sev === "bad";
            return <rect key={k} x={x} y={y} width={lado} height={lado} rx={3} fill={SEV[sev]} opacity={perto ? 0.6 + 0.4 * Math.sin(f / 3) : 0.9} />;
          })}
          {chegou ? <text x={xAtual} y={PISO - 250 - (f % 40) * 0.6} textAnchor="middle" fontFamily={PX} fontSize={12} fill="#f43f5e" opacity={1 - (f % 40) / 40}>Por quê?</text> : null}
          <text x={460 + (cols * (lado + 5) + 20) / 2} y={PISO - 64} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{`${verdes}/${total} KPIs no verde · ${ruins} ruins`}</text>
        </g>
      );
    }
    default:
      return null;
  }
}
