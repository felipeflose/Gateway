import React from "react";
import { useCurrentFrame } from "remotion";
import { Ceu, LINHA, OURO, PX, SANS } from "./Palco";

// Rede Viva dos Agentes (aba Arquitetura): o céu do Olimpo à noite. Cada agente é um medalhão num andar
// (comando e esteira em cima, arsenal no meio, sentinelas embaixo); cada ligação é uma curva que sai da borda,
// com mensageiros de luz correndo nela — mais e mais rápidos quanto maior o volume real da ligação.

export type NoRede = { id: string; icone: string; nome: string; nota_pct: number | null; status: string };
export type LigRede = { de: string; para: string; trilha: string; rotulo: string; valor: number | null };
export type PropsRede = { rede: { nos: NoRede[]; ligacoes: LigRede[] } | null; score: number | null };

const R = 28;
// posição de cada agente (o fluxo corre da esquerda para a direita; quem não está aqui vai para a fila de baixo)
const POS: Record<string, [number, number]> = {
  socrates: [110, 118], olimpo: [300, 118], semideuses: [500, 118], odisseu: [700, 118], atlas: [900, 118], conselho_n2: [1160, 118],
  prometeu: [760, 236], cerbero: [940, 236], hestia: [1110, 236],
  egide: [110, 334], nemesis: [290, 334], demeter: [470, 334], argos: [650, 334], hermes: [830, 334], mnemosine: [1000, 334], jano: [1160, 236], arquimedes: [1170, 334],
};
const TRILHA: Record<string, string> = { cobranca: "#f59e0b", esteira: "#38bdf8", armas: "#f97316", n2: "#a855f7", sentinela: "#22c55e" };
const corStatus = (s: string, n: number | null) => (s === "critico" || (n !== null && n < 50) ? "#ef4444" : s === "atencao" || (n !== null && n < 80) ? "#f59e0b" : "#22c55e");

type P = { x: number; y: number };
/** Curva entre dois medalhões: sai e chega na borda; arqueia para longe dos outros nós. */
function curva(a: P, b: P, k: number) {
  const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
  const ux = dx / d, uy = dy / d;
  const curv = (d > 260 ? 0.28 : 0.16) * (k % 2 ? -1 : 1);              // ligações longas arqueiam mais
  const mesmoAndar = Math.abs(dy) < 30;
  const c = { x: (a.x + b.x) / 2 - uy * d * curv, y: Math.max(56, Math.min(385, (a.y + b.y) / 2 + ux * d * curv - (mesmoAndar && d > 260 ? 70 : 0))) };
  const a2 = { x: a.x + ((c.x - a.x) / Math.hypot(c.x - a.x, c.y - a.y)) * (R + 4), y: a.y + ((c.y - a.y) / Math.hypot(c.x - a.x, c.y - a.y)) * (R + 4) };
  const b2 = { x: b.x + ((c.x - b.x) / Math.hypot(c.x - b.x, c.y - b.y)) * (R + 8), y: b.y + ((c.y - b.y) / Math.hypot(c.x - b.x, c.y - b.y)) * (R + 8) };
  return { a: a2, b: b2, c };
}
const ponto = (q: { a: P; b: P; c: P }, t: number): P => ({
  x: (1 - t) * (1 - t) * q.a.x + 2 * (1 - t) * t * q.c.x + t * t * q.b.x,
  y: (1 - t) * (1 - t) * q.a.y + 2 * (1 - t) * t * q.c.y + t * t * q.b.y,
});

export const CenaRede: React.FC<PropsRede> = ({ rede, score }) => {
  const f = useCurrentFrame();
  if (rede === null || !rede.nos.length) {
    return <svg viewBox="0 0 1280 400" width="100%" height="100%"><Ceu humor="noite" />
      <text x={640} y={200} textAnchor="middle" fontFamily={SANS} fontSize={22} fill="#e2e8f0">Arquimedes está desenhando a rede…</text></svg>;
  }
  const extras = rede.nos.filter((n) => !POS[n.id]);
  const pos = (id: string): P => {
    const p = POS[id];
    if (p) return { x: p[0], y: p[1] };
    const k = extras.findIndex((n) => n.id === id);
    return { x: 120 + k * 120, y: 380 };
  };
  const ligs = rede.ligacoes.filter((l) => rede.nos.some((n) => n.id === l.de) && rede.nos.some((n) => n.id === l.para));
  const criticos = rede.nos.filter((n) => corStatus(n.status, n.nota_pct) === "#ef4444").length;
  // rótulos das ligações: cada pílula procura a altura mais perto do meio da curva sem bater em outra nem num medalhão
  const caixas: { x: number; y: number; w: number }[] = [{ x: 640, y: 36, w: 600 }];   // o título conta como obstáculo
  const centros = rede.nos.map((n) => pos(n.id));
  const rotulos = ligs.map((l, k) => {
    const q = curva(pos(l.de), pos(l.para), k), m = ponto(q, 0.5), w = l.rotulo.length * 5.8 + 16;
    const bate = (x: number, y: number) => caixas.some((c) => Math.abs(c.x - x) < (c.w + w) / 2 + 4 && Math.abs(c.y - y) < 18)
      || centros.some((c) => Math.abs(c.x - x) < w / 2 + R && Math.abs(c.y - y) < R + 26);
    let x = m.x, y = m.y, achou = false;
    for (const dx of [0, -70, 70, -140, 140]) {
      for (const dy of [0, -18, 18, -36, 36, -54, 54, -72, 72, -90, 90]) {
        const nx = Math.max(w / 2 + 4, Math.min(1276 - w / 2, m.x + dx)), ny = Math.max(64, Math.min(392, m.y + dy));
        if (!bate(nx, ny)) { x = nx; y = ny; achou = true; break; }
      }
      if (achou) break;
    }
    caixas.push({ x, y, w });
    return { x, y, w, desvio: x !== m.x || y !== m.y };
  });
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor="noite" />
      {/* andares do Olimpo */}
      {[[60, 176, "COMANDO E ESTEIRA"], [178, 290, "ARSENAL E FILA"], [292, 400, "SENTINELAS"]].map(([y0, y1, t]) => (
        <g key={String(t)}>
          <rect x={0} y={Number(y0)} width={1280} height={Number(y1) - Number(y0)} fill="#fff" opacity={0.025} />
          <text x={1270} y={Number(y0) + 11} textAnchor="end" fontFamily={PX} fontSize={8} fill="#94a3b8" opacity={0.55}>{String(t)}</text>
        </g>
      ))}
      {/* ligações e mensageiros */}
      {ligs.map((l, k) => {
        const q = curva(pos(l.de), pos(l.para), k), cor = TRILHA[l.trilha] ?? "#cbd5e1";
        const vol = Math.max(1, Math.log10(Math.max(1, l.valor ?? 1)));       // 1 (até 10) .. 4.5 (34 mil)
        const n = Math.min(5, Math.ceil(vol)), vel = 0.004 + vol * 0.0025;
        const meio = ponto(q, 0.5);
        const ang = Math.atan2(q.b.y - q.c.y, q.b.x - q.c.x) * 180 / Math.PI;
        return (
          <g key={k}>
            <path d={`M${q.a.x},${q.a.y} Q${q.c.x},${q.c.y} ${q.b.x},${q.b.y}`} fill="none" stroke={cor} strokeWidth={1 + vol * 0.7} opacity={0.45}
              strokeDasharray={l.trilha === "n2" ? "5 6" : undefined} />
            <polygon points="0,-5 9,0 0,5" fill={cor} transform={`translate(${q.b.x} ${q.b.y}) rotate(${ang})`} />
            {Array.from({ length: n }, (_, j) => {
              const t = ((f * vel) + j / n) % 1, p = ponto(q, t);
              return <circle key={j} cx={p.x} cy={p.y} r={2.5 + vol * 0.6} fill={cor} opacity={0.9 - Math.abs(t - 0.5) * 0.6} />;
            })}
            {rotulos[k].desvio ? <line x1={meio.x} y1={meio.y} x2={rotulos[k].x} y2={rotulos[k].y} stroke={cor} strokeWidth={1} opacity={0.5} /> : null}
            <g transform={`translate(${rotulos[k].x} ${rotulos[k].y})`}>
              <rect x={-(l.rotulo.length * 2.9 + 8)} y={-8} width={l.rotulo.length * 5.8 + 16} height={16} rx={8} fill="#0b1220" stroke={cor} strokeWidth={1} opacity={0.92} />
              <text y={4} textAnchor="middle" fontFamily={SANS} fontSize={9.5} fill="#e2e8f0">{l.rotulo}</text>
            </g>
          </g>
        );
      })}
      {/* medalhões dos agentes */}
      {rede.nos.map((n, k) => {
        const p = pos(n.id), c = corStatus(n.status, n.nota_pct), mau = c === "#ef4444";
        return (
          <g key={n.id} transform={`translate(${p.x} ${p.y + Math.sin(f / 30 + k) * 2})`}>
            {mau ? <circle r={R + 6 + (f % 40) / 4} fill="none" stroke="#ef4444" strokeWidth={2} opacity={1 - (f % 40) / 40} /> : null}
            <circle r={R + 4} fill={c} opacity={0.25} />
            <circle r={R} fill="#fffaf0" stroke={c} strokeWidth={4} />
            <text y={9} textAnchor="middle" fontSize={24}>{n.icone}</text>
            <text y={R + 15} textAnchor="middle" fontFamily={SANS} fontSize={11} fontWeight={700} fill="#f8fafc">{n.nome}</text>
            <text y={R + 27} textAnchor="middle" fontFamily={PX} fontSize={8} fill={c}>{n.nota_pct === null ? "—" : `${Math.round(n.nota_pct)}%`}</text>
          </g>
        );
      })}
      <g transform="translate(640 30)">
        <text textAnchor="middle" fontFamily={PX} fontSize={13} fill={OURO}>REDE VIVA DOS AGENTES</text>
        <text y={18} textAnchor="middle" fontFamily={SANS} fontSize={12} fill="#cbd5e1">
          {`${rede.nos.length} agentes · ${ligs.length} ligações · ${criticos} em crise${score !== null ? ` · arquitetura ${Math.round(score)}%` : ""}`}
        </text>
      </g>
      <line x1={0} y1={399} x2={1280} y2={399} stroke={LINHA} />
    </svg>
  );
};
