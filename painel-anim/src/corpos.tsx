import React from "react";
import type { Olhos, Perfil } from "./avatares";

// Corpos próprios por família de modelo. Todos expõem a mesma interface (mãos que vão até um alvo por IK, camadas
// costas/corpo/frente), então qualquer cena funciona com qualquer espécie. Nenhum logo de terceiros.
//   sabio (phi)          → coruja professora: asas no lugar dos braços, capelo, óculos
//   cristal (gemma)      → golem de cristal: corpo facetado, núcleo pulsando, braços de prisma, estilhaços orbitando
//   mergulhador (deepseek)→ polvo mergulhador: capacete de escafandro, tentáculos (dois são os braços)
//   bibliotecario (embed)→ traça de livro: corpo em gomos, óculos redondos, pilha de livros na cabeça
//   dragao (qwen)        → dragãozinho: barriga, cauda, asinhas batendo, chifres
//   ovelha (llama)       → alpaca: lã em nuvem, pescoço comprido, orelhas
//   robo (demais)        → robô de lata com antena
//   gato (mistral)       → gato malhado laranja (o "Le Chat")
//   cetaceo (deepseek)   → baleia azul em pé na cauda; var orca (preto e branco) e golfinho (focinho, barbatana)
//   pintinho (smollm)    → pintinho amarelo saindo da casca do ovo, asinhas
//   fantasma (whisper)   → fantasminha flutuando com fone de ouvido e ondas de som; var gota (lfm): gota d'água
//   arvore (bonsai)      → bonsai no vaso, tronco com cara, galhos de braço; var olmo: árvore alta sem vaso
//   variações: falcão (falcon) no corpo da coruja, granito (IBM granite) no do cristal

export type Pt = { x: number; y: number };
const PX = '"Press Start 2P", monospace';

const ik = (s: Pt, alvo: Pt, L1: number, L2: number) => {
  const dx = alvo.x - s.x, dy = alvo.y - s.y;
  const dist = Math.hypot(dx, dy) || 1;
  const d = Math.min(Math.max(dist, Math.abs(L1 - L2) + 1), L1 + L2 - 0.5);
  const a = Math.atan2(dy, dx);
  const b = Math.acos(Math.min(1, Math.max(-1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))));
  const c = [a + b, a - b].map((ang) => ({ x: s.x + L1 * Math.cos(ang), y: s.y + L1 * Math.sin(ang) }));
  return { cot: c[0].y > c[1].y ? c[0] : c[1], mao: { x: s.x + (dx / dist) * d, y: s.y + (dy / dist) * d } };
};

// ---------- olhos e boca compartilhados ----------
const Olho: React.FC<{ x: number; y: number; r: number; olhar: Pt; estado: Olhos; f: number; aro?: string }> = ({ x, y, r, olhar, estado, f, aro }) => {
  const pisca = f % 95 > 90 || estado === "fechados";
  if (pisca) return <g><path d={`M${x - r},${y} q${r},${r * 0.7} ${r * 2},0`} fill="none" stroke="#111" strokeWidth={r * 0.32} strokeLinecap="round" />{aro ? <circle cx={x} cy={y} r={r + 3} fill="none" stroke={aro} strokeWidth={2.5} /> : null}</g>;
  const susto = estado === "susto";
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill="#fff" stroke="#111" strokeWidth={2} />
      <circle cx={x + olhar.x * r * 0.42} cy={y + olhar.y * r * 0.42} r={r * (susto ? 0.25 : 0.48)} fill="#111" />
      <circle cx={x + olhar.x * r * 0.42 + r * 0.16} cy={y + olhar.y * r * 0.42 - r * 0.18} r={r * 0.16} fill="#fff" />
      {aro ? <circle cx={x} cy={y} r={r + 3} fill="none" stroke={aro} strokeWidth={2.5} /> : null}
    </g>
  );
};
const Boca: React.FC<{ x: number; y: number; w: number; abre: number; cor?: string }> = ({ x, y, w, abre, cor = "#3a1a1a" }) =>
  abre > 0.05 ? <ellipse cx={x} cy={y} rx={w / 2} ry={2 + abre * w * 0.45} fill={cor} /> : <path d={`M${x - w / 2},${y} q${w / 2},${w * 0.3} ${w},0`} fill="none" stroke={cor} strokeWidth={2.5} strokeLinecap="round" />;

// ---------- membros por espécie ----------
const Membro: React.FC<{ arq: Perfil["arq"]; s: Pt; cot: Pt; mao: Pt; p: Perfil; f: number; frente: boolean }> = ({ arq, s, cot, mao, p, f, frente }) => {
  if (arq === "sabio") { // asa: penas em leque ao longo do braço
    const ang = Math.atan2(mao.y - cot.y, mao.x - cot.x);
    return (
      <g strokeLinejoin="round">
        <path d={`M${s.x},${s.y - 8} Q${cot.x},${cot.y - 6} ${mao.x},${mao.y} Q${cot.x + 6},${cot.y + 14} ${s.x},${s.y + 16} Z`} fill={frente ? p.cor : p.escuro} stroke={p.escuro} strokeWidth={3} />
        {[0, 1, 2].map((k) => <path key={k} d={`M${mao.x},${mao.y} l${Math.cos(ang + 0.5 + k * 0.35) * 16},${Math.sin(ang + 0.5 + k * 0.35) * 16}`} stroke={p.escuro} strokeWidth={5} strokeLinecap="round" />)}
      </g>
    );
  }
  if (arq === "mergulhador") { // tentáculo: curva com ventosas
    const d = `M${s.x},${s.y} Q${cot.x + Math.sin(f / 7) * 6},${cot.y} ${mao.x},${mao.y}`;
    return (
      <g>
        <path d={d} fill="none" stroke={p.escuro} strokeWidth={17} strokeLinecap="round" />
        <path d={d} fill="none" stroke={p.cor} strokeWidth={12} strokeLinecap="round" />
        {[0.3, 0.55, 0.8].map((t, k) => { const x = (1 - t) * (1 - t) * s.x + 2 * (1 - t) * t * cot.x + t * t * mao.x; const y = (1 - t) * (1 - t) * s.y + 2 * (1 - t) * t * cot.y + t * t * mao.y; return <circle key={k} cx={x} cy={y + 3} r={2.6} fill={p.claro} />; })}
        <circle cx={mao.x} cy={mao.y} r={7} fill={p.cor} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    );
  }
  if (arq === "cristal") { // prismas facetados
    const seg = (a: Pt, b: Pt, w: number) => { const ang = Math.atan2(b.y - a.y, b.x - a.x); const nx = -Math.sin(ang) * w, ny = Math.cos(ang) * w;
      return <polygon points={`${a.x + nx},${a.y + ny} ${(a.x + b.x) / 2 + nx * 1.4},${(a.y + b.y) / 2 + ny * 1.4} ${b.x + nx * 0.7},${b.y + ny * 0.7} ${b.x - nx * 0.7},${b.y - ny * 0.7} ${(a.x + b.x) / 2 - nx * 1.4},${(a.y + b.y) / 2 - ny * 1.4} ${a.x - nx},${a.y - ny}`} fill={p.cor} stroke={p.escuro} strokeWidth={2.5} />; };
    return <g>{seg(s, cot, 6)}{seg(cot, mao, 5)}<polygon points={`${mao.x},${mao.y - 9} ${mao.x + 8},${mao.y} ${mao.x},${mao.y + 9} ${mao.x - 8},${mao.y}`} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} /></g>;
  }
  if (arq === "cetaceo") { // nadadeira
    const ang = (Math.atan2(mao.y - cot.y, mao.x - cot.x) * 180) / Math.PI;
    return (
      <g strokeLinecap="round">
        <polyline points={`${s.x},${s.y} ${cot.x},${cot.y} ${mao.x},${mao.y}`} fill="none" stroke={p.escuro} strokeWidth={17} />
        <polyline points={`${s.x},${s.y} ${cot.x},${cot.y} ${mao.x},${mao.y}`} fill="none" stroke={frente ? p.cor : p.escuro} strokeWidth={12} />
        <ellipse cx={mao.x} cy={mao.y} rx={15} ry={8} transform={`rotate(${ang} ${mao.x} ${mao.y})`} fill={p.cor} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    );
  }
  if (arq === "pintinho") { // asinha
    return <path d={`M${s.x},${s.y - 6} Q${cot.x},${cot.y} ${mao.x},${mao.y} Q${cot.x + 4},${cot.y + 12} ${s.x},${s.y + 12} Z`} fill={frente ? p.cor : p.escuro} stroke={p.escuro} strokeWidth={2.5} strokeLinejoin="round" />;
  }
  if (arq === "arvore") { // galho com folhinha na ponta
    return (
      <g strokeLinecap="round">
        <polyline points={`${s.x},${s.y} ${cot.x},${cot.y} ${mao.x},${mao.y}`} fill="none" stroke="#5a3a1e" strokeWidth={9} />
        <path d={`M${mao.x},${mao.y} q8,-10 16,-4 q-6,10 -16,4 Z`} fill={p.cor} stroke={p.escuro} strokeWidth={2} />
        <path d={`M${mao.x},${mao.y} q-10,-6 -10,-16 q10,2 10,16 Z`} fill={p.cor} stroke={p.escuro} strokeWidth={2} />
      </g>
    );
  }
  const larg = arq === "bibliotecario" ? 9 : arq === "fantasma" ? 11 : 13;
  const cor = arq === "ovelha" ? "#fffaf0" : arq === "fantasma" && p.var !== "gota" ? "#f6f3ff" : p.cor;
  return (
    <g strokeLinecap="round" strokeLinejoin="round">
      <polyline points={`${s.x},${s.y} ${cot.x},${cot.y} ${mao.x},${mao.y}`} fill="none" stroke={p.escuro} strokeWidth={larg + 5} />
      <polyline points={`${s.x},${s.y} ${cot.x},${cot.y} ${mao.x},${mao.y}`} fill="none" stroke={cor} strokeWidth={larg} />
      {arq === "robo" ? <circle cx={cot.x} cy={cot.y} r={5} fill={p.escuro} /> : null}
      <circle cx={mao.x} cy={mao.y} r={arq === "dragao" ? 7 : 8} fill={arq === "dragao" ? p.cor : p.claro} stroke={p.escuro} strokeWidth={2.5} />
      {arq === "gato" ? <g>{[-4, 0, 4].map((k) => <circle key={k} cx={mao.x + k} cy={mao.y + 5} r={1.8} fill={p.escuro} />)}</g> : null}
      {arq === "dragao" ? [0, 1, 2].map((k) => <path key={k} d={`M${mao.x - 5 + k * 5},${mao.y + 6} l0,5`} stroke="#fff" strokeWidth={2} />) : null}
    </g>
  );
};

// ---------- corpos ----------
type Monta = { p: Perfil; f: number; x: number; chao: number; lean?: number; maoD: Pt; maoE: Pt; olhar?: Pt; olhos?: Olhos; boca?: number; pulo?: number };

export const montar = (o: Monta) => {
  const { p, f } = o;
  const lean = o.lean ?? 0, pulo = o.pulo ?? 0;
  const bx = o.x + lean, topo = o.chao - 190 + pulo;
  const arq = p.arq;
  // ombros por espécie
  const om = ({ sabio: [34, 70, -30, 72], cristal: [36, 64, -34, 66], mergulhador: [30, 92, -30, 94], bibliotecario: [22, 86, -18, 88], dragao: [30, 68, -26, 70], ovelha: [30, 82, -28, 84], robo: [28, 62, -24, 64], gato: [30, 86, -28, 88], cetaceo: [40, 98, -38, 100], pintinho: [40, 110, -38, 112], fantasma: [34, 86, -32, 88], arvore: [14, 96, -12, 98] } as Record<string, number[]>)[arq];
  const ombroD = { x: bx + om[0], y: topo + om[1] }, ombroE = { x: bx + om[2], y: topo + om[3] };
  const L1 = 54, L2 = 52;
  const d = ik(ombroD, o.maoD, L1, L2), e = ik(ombroE, o.maoE, L1, L2);
  const alvo = o.olhar ?? o.maoD;
  const cabY = topo + 22 + Math.sin(f / 9) * 1.5;
  const ang = Math.atan2(alvo.y - cabY, alvo.x - bx);
  const olhar = { x: Math.cos(ang), y: Math.sin(ang) };
  const est = o.olhos ?? "foco", boca = o.boca ?? 0;
  const inc = `rotate(${lean * 0.3} ${bx} ${topo + 170})`;

  let corpo: React.ReactNode;
  const falcao = p.var === "falcao", granito = p.var === "granito";
  if (arq === "sabio") { // CORUJA (ou FALCÃO)
    corpo = (
      <g transform={inc}>
        <ellipse cx={bx} cy={topo + 108} rx={52} ry={70} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <ellipse cx={bx} cy={topo + 124} rx={34} ry={46} fill={p.claro} />
        {[0, 1, 2, 3].flatMap((r) => [-1, 0, 1].map((c) => <path key={`${r}${c}`} d={`M${bx + c * 14 - 5},${topo + 102 + r * 14} l5,5 l5,-5`} fill="none" stroke={p.escuro} strokeWidth={2} opacity={0.6} />))}
        {falcao ? null : <g>
          <polygon points={`${bx - 40},${topo + 40} ${bx - 30},${topo + 10} ${bx - 18},${topo + 40}`} fill={p.escuro} />
          <polygon points={`${bx + 40},${topo + 40} ${bx + 30},${topo + 10} ${bx + 18},${topo + 40}`} fill={p.escuro} />
        </g>}
        <ellipse cx={bx} cy={topo + 56} rx={46} ry={34} fill={p.cor} stroke={p.escuro} strokeWidth={3} />
        {falcao ? <g>
          {/* falcão: capuz escuro, "bigode" embaixo dos olhos, aro amarelo e bico de gancho */}
          <path d={`M${bx - 46},${topo + 52} Q${bx},${topo + 4} ${bx + 46},${topo + 52} Q${bx},${topo + 36} ${bx - 46},${topo + 52} Z`} fill={p.escuro} />
          {[-1, 1].map((d) => <path key={d} d={`M${bx + d * 24},${topo + 62} q${d * 4},18 ${d * -2},28 q${d * -8},-10 ${d * -6},-26 Z`} fill={p.escuro} />)}
          {[-1, 1].map((d) => <circle key={`a${d}`} cx={bx + d * 18} cy={topo + 56} r={14} fill="#f2c14e" />)}
          <Olho x={bx - 18} y={topo + 56} r={10} olhar={olhar} estado={est} f={f} /><Olho x={bx + 18} y={topo + 56} r={10} olhar={olhar} estado={est} f={f} />
          <path d={`M${bx - 7},${topo + 66} L${bx + 7},${topo + 66} Q${bx + 8},${topo + 80 + boca * 4} ${bx - 1},${topo + 84 + boca * 4} Q${bx + 2},${topo + 76} ${bx - 7},${topo + 72} Z`} fill="#f2c14e" stroke="#5a3a10" strokeWidth={2} />
        </g> : <g>
          <ellipse cx={bx - 18} cy={topo + 56} rx={19} ry={19} fill={p.claro} /><ellipse cx={bx + 18} cy={topo + 56} rx={19} ry={19} fill={p.claro} />
          <Olho x={bx - 18} y={topo + 56} r={12} olhar={olhar} estado={est} f={f} aro="#222" /><Olho x={bx + 18} y={topo + 56} r={12} olhar={olhar} estado={est} f={f} aro="#222" />
          <line x1={bx - 3} y1={topo + 54} x2={bx + 3} y2={topo + 54} stroke="#222" strokeWidth={2.5} />
          <polygon points={`${bx - 6},${topo + 70} ${bx + 6},${topo + 70} ${bx},${topo + 82 + boca * 4}`} fill="#f2a541" stroke="#7a4a10" strokeWidth={2} />
          <polygon points={`${bx - 40},${topo + 22} ${bx},${topo + 6} ${bx + 40},${topo + 22} ${bx},${topo + 34}`} fill="#222" />
          <rect x={bx - 18} y={topo + 20} width={36} height={10} fill="#222" />
          <line x1={bx + 32} y1={topo + 22} x2={bx + 40} y2={topo + 44} stroke="#f2a541" strokeWidth={2.5} /><circle cx={bx + 40} cy={topo + 46} r={3.5} fill="#f2a541" />
        </g>}
        {[-14, 14].map((dx) => <g key={dx}>{[-6, 0, 6].map((k) => <line key={k} x1={bx + dx} y1={topo + 176} x2={bx + dx + k} y2={topo + 188} stroke="#f2a541" strokeWidth={4} strokeLinecap="round" />)}</g>)}
      </g>
    );
  } else if (arq === "cristal") { // GOLEM DE CRISTAL
    const pulsa = 0.6 + 0.4 * Math.abs(Math.sin(f / 10));
    corpo = (
      <g transform={inc}>
        {granito ? null : [0, 1, 2].map((k) => { const a = f / 25 + (k * Math.PI * 2) / 3; return <polygon key={k} points="0,-7 5,0 0,7 -5,0" fill={p.claro} stroke={p.escuro} strokeWidth={1.5} transform={`translate(${bx + Math.cos(a) * 70} ${topo + 90 + Math.sin(a) * 22}) rotate(${f * 3})`} opacity={0.85} />; })}
        <polygon points={`${bx - 22},${topo + 186} ${bx - 26},${topo + 150} ${bx - 6},${topo + 150} ${bx - 8},${topo + 186}`} fill={p.escuro} />
        <polygon points={`${bx + 8},${topo + 186} ${bx + 6},${topo + 150} ${bx + 26},${topo + 150} ${bx + 22},${topo + 186}`} fill={p.escuro} />
        <polygon points={`${bx},${topo + 52} ${bx + 44},${topo + 74} ${bx + 38},${topo + 140} ${bx},${topo + 160} ${bx - 38},${topo + 140} ${bx - 44},${topo + 74}`} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        {granito
          // granito: pedra salpicada e rachada, sem brilho
          ? <g>{[[-24, 84], [18, 80], [-8, 110], [26, 116], [-28, 128], [6, 140], [14, 98], [-16, 96]].map(([dx, dy], k) => <circle key={k} cx={bx + dx} cy={topo + dy} r={k % 3 ? 3 : 4.5} fill={k % 2 ? p.escuro : "#f4efe6"} opacity={0.8} />)}
              <path d={`M${bx + 4},${topo + 60} l-8,22 l10,10 l-6,20`} fill="none" stroke={p.escuro} strokeWidth={2.5} /></g>
          : <g><polygon points={`${bx},${topo + 52} ${bx + 14},${topo + 100} ${bx},${topo + 160} ${bx - 14},${topo + 100}`} fill="#fff" opacity={0.25} />
              <circle cx={bx} cy={topo + 102} r={16 * pulsa} fill={p.claro} opacity={0.9} /><circle cx={bx} cy={topo + 102} r={8} fill="#fff" /></g>}
        <text x={bx} y={topo + 148} textAnchor="middle" fontFamily={PX} fontSize={8} fill={p.escuro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
        <polygon points={`${bx},${topo - 2} ${bx + 30},${topo + 24} ${bx + 22},${topo + 52} ${bx - 22},${topo + 52} ${bx - 30},${topo + 24}`} fill={p.cor} stroke={p.escuro} strokeWidth={3.5} />
        {granito ? [[-12, 12], [14, 16], [4, 6]].map(([dx, dy], k) => <circle key={k} cx={bx + dx} cy={topo + dy} r={2.5} fill={p.escuro} opacity={0.7} />)
          : <polygon points={`${bx},${topo - 2} ${bx + 8},${topo + 24} ${bx},${topo + 52} ${bx - 8},${topo + 24}`} fill="#fff" opacity={0.3} />}
        <Olho x={bx - 11} y={topo + 28} r={7} olhar={olhar} estado={est} f={f} /><Olho x={bx + 11} y={topo + 28} r={7} olhar={olhar} estado={est} f={f} />
        <Boca x={bx} y={topo + 43} w={10} abre={boca} />
      </g>
    );
  } else if (arq === "mergulhador") { // POLVO MERGULHADOR
    corpo = (
      <g transform={inc}>
        {[-3, -2, -1, 1, 2, 3].map((k) => { const x0 = bx + k * 11, w = Math.sin(f / 6 + k) * 10;
          return <path key={k} d={`M${x0},${topo + 130} q${w + k * 6},28 ${k * 10},${56} q${-w},10 ${k * 4 + 8},4`} fill="none" stroke={p.cor} strokeWidth={13} strokeLinecap="round" />; })}
        <ellipse cx={bx} cy={topo + 104} rx={44} ry={38} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        {[0, 1, 2].map((k) => <circle key={k} cx={bx - 20 + k * 20} cy={topo + 122} r={4} fill={p.claro} />)}
        {/* capacete de escafandro */}
        <circle cx={bx} cy={topo + 44} r={44} fill="#c9a14a" stroke="#6a4a12" strokeWidth={4} />
        <circle cx={bx} cy={topo + 46} r={30} fill="#bfe6ff" stroke="#6a4a12" strokeWidth={4} />
        <circle cx={bx} cy={topo + 46} r={30} fill={p.cor} opacity={0.75} />
        <Olho x={bx - 11} y={topo + 42} r={8} olhar={olhar} estado={est} f={f} /><Olho x={bx + 11} y={topo + 42} r={8} olhar={olhar} estado={est} f={f} />
        <Boca x={bx} y={topo + 60} w={9} abre={boca} />
        <path d={`M${bx - 22},${topo + 30} q8,-10 20,-8`} stroke="#fff" strokeWidth={3} fill="none" opacity={0.7} />
        {[0, 90, 180, 270].map((a) => <circle key={a} cx={bx + Math.cos((a * Math.PI) / 180) * 37} cy={topo + 44 + Math.sin((a * Math.PI) / 180) * 37} r={3.5} fill="#6a4a12" />)}
        <circle cx={bx + 30 + Math.sin(f / 10) * 4} cy={topo - 6 - ((f * 1.2) % 40)} r={4} fill="none" stroke="#bfe6ff" strokeWidth={2} opacity={1 - ((f * 1.2) % 40) / 40} />
        <text x={bx} y={topo + 112} textAnchor="middle" fontFamily={PX} fontSize={8} fill={p.claro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
      </g>
    );
  } else if (arq === "bibliotecario") { // TRAÇA DE LIVRO
    const gomos = [0, 1, 2, 3, 4].map((k) => ({ x: bx - 20 + k * 3 + Math.sin(f / 10 + k) * 3, y: topo + 176 - k * 26, r: 26 - k * 1.5 }));
    corpo = (
      <g transform={inc}>
        {gomos.map((g, k) => <g key={k}><circle cx={g.x} cy={g.y} r={g.r} fill={k % 2 ? p.cor : p.claro} stroke={p.escuro} strokeWidth={3} />{k < 4 ? <circle cx={g.x - g.r + 6} cy={g.y + g.r - 4} r={4} fill={p.escuro} /> : null}</g>)}
        <circle cx={bx} cy={topo + 46} r={34} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <Olho x={bx - 12} y={topo + 44} r={9} olhar={olhar} estado={est} f={f} aro="#222" /><Olho x={bx + 12} y={topo + 44} r={9} olhar={olhar} estado={est} f={f} aro="#222" />
        <line x1={bx - 1} y1={topo + 44} x2={bx + 1} y2={topo + 44} stroke="#222" strokeWidth={3} />
        <Boca x={bx} y={topo + 64} w={12} abre={boca} />
        <path d={`M${bx - 14},${topo + 14} q-8,-20 -20,-18 M${bx + 14},${topo + 14} q8,-20 20,-18`} fill="none" stroke={p.escuro} strokeWidth={3} />
        <circle cx={bx - 34} cy={topo - 4} r={4} fill={p.escuro} /><circle cx={bx + 34} cy={topo - 4} r={4} fill={p.escuro} />
        {[0, 1, 2].map((k) => <rect key={k} x={bx - 18 + k * 3} y={topo + 2 - k * 8} width={34} height={8} rx={1.5} fill={["#e4572e", "#3a7ca5", "#2f6f5e"][k]} stroke="#222" strokeWidth={1.5} />)}
        <polygon points={`${bx - 8},${topo + 84} ${bx},${topo + 80} ${bx + 8},${topo + 84} ${bx},${topo + 88}`} fill="#e4572e" />
      </g>
    );
  } else if (arq === "ovelha") { // ALPACA
    corpo = (
      <g transform={inc}>
        {[[-30, 120], [0, 108], [30, 120], [-36, 146], [36, 146], [0, 150], [-16, 132], [16, 132]].map(([dx, dy], k) => <circle key={k} cx={bx + dx} cy={topo + dy} r={24} fill="#fffaf0" stroke={p.escuro} strokeWidth={2.5} />)}
        <rect x={bx - 26} y={topo + 160} width={12} height={28} rx={5} fill={p.escuro} /><rect x={bx + 14} y={topo + 160} width={12} height={28} rx={5} fill={p.escuro} />
        <rect x={bx - 12} y={topo + 40} width={24} height={70} rx={12} fill="#fffaf0" stroke={p.escuro} strokeWidth={2.5} />
        <ellipse cx={bx + 4} cy={topo + 40} rx={26} ry={24} fill={p.claro} stroke={p.escuro} strokeWidth={3} />
        <ellipse cx={bx - 16} cy={topo + 12} rx={6} ry={13} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} /><ellipse cx={bx + 22} cy={topo + 12} rx={6} ry={13} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
        {[0, 1, 2].map((k) => <circle key={k} cx={bx - 8 + k * 9} cy={topo + 18} r={7} fill="#fffaf0" />)}
        <Olho x={bx - 6} y={topo + 36} r={6} olhar={olhar} estado={est} f={f} /><Olho x={bx + 14} y={topo + 36} r={6} olhar={olhar} estado={est} f={f} />
        <Boca x={bx + 6} y={topo + 54} w={10} abre={boca} />
      </g>
    );
  } else if (arq === "dragao") { // DRAGÃOZINHO
    const asa = Math.sin(f / 4) * 14;
    corpo = (
      <g transform={inc}>
        <path d={`M${bx - 30},${topo + 150} q-50,10 -60,-20 q${Math.sin(f / 8) * 10},-10 8,-6`} fill="none" stroke={p.cor} strokeWidth={14} strokeLinecap="round" />
        <polygon points={`${bx - 86},${topo + 124} ${bx - 96},${topo + 112} ${bx - 78},${topo + 116}`} fill={p.escuro} />
        <path d={`M${bx - 20},${topo + 80} l-50,${-30 - asa} l20,30 l-16,10 Z`} fill={p.claro} stroke={p.escuro} strokeWidth={3} />
        <rect x={bx - 22} y={topo + 158} width={14} height={30} rx={6} fill={p.escuro} /><rect x={bx + 8} y={topo + 158} width={14} height={30} rx={6} fill={p.escuro} />
        <ellipse cx={bx} cy={topo + 116} rx={40} ry={50} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <ellipse cx={bx + 4} cy={topo + 124} rx={22} ry={34} fill={p.claro} />
        {[0, 1, 2, 3].map((k) => <line key={k} x1={bx - 14} y1={topo + 104 + k * 12} x2={bx + 22} y2={topo + 104 + k * 12} stroke={p.cor} strokeWidth={2} opacity={0.6} />)}
        <ellipse cx={bx + 6} cy={topo + 46} rx={36} ry={30} fill={p.cor} stroke={p.escuro} strokeWidth={3.5} />
        <ellipse cx={bx + 32} cy={topo + 56} rx={16} ry={12} fill={p.cor} stroke={p.escuro} strokeWidth={3} />
        <circle cx={bx + 40} cy={topo + 52} r={2} fill={p.escuro} />
        <polygon points={`${bx - 14},${topo + 22} ${bx - 22},${topo - 2} ${bx - 4},${topo + 18}`} fill="#f2e6c9" stroke={p.escuro} strokeWidth={2} />
        <polygon points={`${bx + 14},${topo + 20} ${bx + 12},${topo - 4} ${bx + 26},${topo + 18}`} fill="#f2e6c9" stroke={p.escuro} strokeWidth={2} />
        <Olho x={bx - 4} y={topo + 40} r={8} olhar={olhar} estado={est} f={f} /><Olho x={bx + 16} y={topo + 40} r={8} olhar={olhar} estado={est} f={f} />
        <Boca x={bx + 30} y={topo + 64} w={12} abre={boca} />
        {boca > 0.5 ? <circle cx={bx + 52} cy={topo + 60} r={4 + boca * 4} fill="#f2a541" opacity={0.6} /> : null}
      </g>
    );
  } else if (arq === "gato") { // GATO MALHADO
    const rabo = Math.sin(f / 9) * 12;
    corpo = (
      <g transform={inc}>
        <path d={`M${bx + 30},${topo + 160} q40,-6 38,-46 q${rabo},-20 -8,-34`} fill="none" stroke={p.escuro} strokeWidth={17} strokeLinecap="round" />
        <path d={`M${bx + 30},${topo + 160} q40,-6 38,-46 q${rabo},-20 -8,-34`} fill="none" stroke={p.cor} strokeWidth={12} strokeLinecap="round" />
        {[-1, 1].map((d) => <g key={d}><rect x={bx + (d < 0 ? -26 : 8)} y={topo + 156} width={18} height={30} rx={8} fill={p.cor} stroke={p.escuro} strokeWidth={3} />
          <ellipse cx={bx + (d < 0 ? -17 : 17)} cy={topo + 186} rx={12} ry={6} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} /></g>)}
        <ellipse cx={bx} cy={topo + 118} rx={38} ry={46} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <ellipse cx={bx} cy={topo + 126} rx={22} ry={32} fill={p.claro} />
        {[0, 1, 2].map((k) => [-1, 1].map((d) => <path key={`${k}${d}`} d={`M${bx + d * 36},${topo + 96 + k * 18} q${d * -10},4 ${d * -14},12`} fill="none" stroke={p.escuro} strokeWidth={3.5} strokeLinecap="round" />))}
        <text x={bx} y={topo + 132} textAnchor="middle" fontFamily={PX} fontSize={8} fill={p.escuro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
        {[-1, 1].map((d) => <g key={`o${d}`}>
          <polygon points={`${bx + d * 38},${topo + 30} ${bx + d * 32},${topo - 6} ${bx + d * 10},${topo + 14}`} fill={p.cor} stroke={p.escuro} strokeWidth={3} strokeLinejoin="round" />
          <polygon points={`${bx + d * 32},${topo + 22} ${bx + d * 30},${topo + 4} ${bx + d * 18},${topo + 15}`} fill="#f4a6a6" /></g>)}
        <ellipse cx={bx} cy={topo + 42} rx={42} ry={34} fill={p.cor} stroke={p.escuro} strokeWidth={3.5} />
        {[-8, 0, 8].map((dx) => <line key={dx} x1={bx + dx} y1={topo + 12} x2={bx + dx} y2={topo + 24} stroke={p.escuro} strokeWidth={3.5} strokeLinecap="round" />)}
        <ellipse cx={bx} cy={topo + 58} rx={17} ry={11} fill={p.claro} />
        <Olho x={bx - 16} y={topo + 38} r={9} olhar={olhar} estado={est} f={f} /><Olho x={bx + 16} y={topo + 38} r={9} olhar={olhar} estado={est} f={f} />
        <polygon points={`${bx - 5},${topo + 51} ${bx + 5},${topo + 51} ${bx},${topo + 56}`} fill="#e46a7a" />
        <Boca x={bx} y={topo + 62} w={10} abre={boca} />
        {[-1, 1].map((d) => [0, 1].map((k) => <line key={`b${d}${k}`} x1={bx + d * 14} y1={topo + 57 + k * 5} x2={bx + d * 42} y2={topo + 52 + k * 10} stroke={p.escuro} strokeWidth={1.6} opacity={0.7} />))}
      </g>
    );
  } else if (arq === "cetaceo") { // BALEIA (ou ORCA / GOLFINHO), em pé na cauda
    const orca = p.var === "orca", golfinho = p.var === "golfinho";
    const jato = (f % 110) < 50;
    corpo = (
      <g transform={inc}>
        {/* cauda (nadadeira) no chão */}
        <path d={`M${bx},${topo + 166} q-28,0 -46,22 q26,-6 46,-10 q20,4 46,10 q-18,-22 -46,-22 Z`} fill={p.escuro} stroke={p.escuro} strokeWidth={3} strokeLinejoin="round" />
        {orca || golfinho ? <polygon points={`${bx - 40},${topo + (golfinho ? 96 : 70)} ${bx - (golfinho ? 70 : 80)},${topo + (golfinho ? 76 : 34)} ${bx - 46},${topo + 124}`} fill={p.escuro} stroke={p.escuro} strokeWidth={2} strokeLinejoin="round" /> : null}
        <ellipse cx={bx} cy={topo + 98} rx={golfinho ? 42 : 52} ry={80} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <ellipse cx={bx} cy={topo + 124} rx={golfinho ? 26 : 34} ry={50} fill={p.claro} />
        {orca || golfinho ? null : [0, 1, 2, 3, 4].map((k) => <line key={k} x1={bx - 26 + Math.abs(k - 2) * 4} y1={topo + 96 + k * 14} x2={bx + 26 - Math.abs(k - 2) * 4} y2={topo + 96 + k * 14} stroke={p.cor} strokeWidth={2.5} opacity={0.55} />)}
        {orca ? [-1, 1].map((d) => <ellipse key={d} cx={bx + d * 24} cy={topo + 44} rx={14} ry={8} transform={`rotate(${d * -20} ${bx + d * 24} ${topo + 44})`} fill={p.claro} />) : null}
        <text x={bx} y={topo + 166} textAnchor="middle" fontFamily={PX} fontSize={8} fill={p.escuro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
        {golfinho ? <ellipse cx={bx} cy={topo + 78} rx={16} ry={10} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} /> : null}
        <Olho x={bx - 17} y={topo + 58} r={8} olhar={olhar} estado={est} f={f} /><Olho x={bx + 17} y={topo + 58} r={8} olhar={olhar} estado={est} f={f} />
        <Boca x={bx} y={topo + (golfinho ? 90 : 82)} w={golfinho ? 14 : 24} abre={boca} />
        {/* respiro: a baleia solta um jato de vez em quando */}
        {!golfinho && jato ? <g fill="#bfe6ff" stroke="#3a7ca5" strokeWidth={1.5}>
          {[-1, 0, 1].map((d) => <ellipse key={d} cx={bx + d * 12} cy={topo + 4 - (f % 110) * 0.5 - Math.abs(d) * 4} rx={5} ry={7} opacity={1 - (f % 110) / 55} />)}
        </g> : null}
      </g>
    );
  } else if (arq === "pintinho") { // PINTINHO SAINDO DO OVO
    const pisca = Math.sin(f / 6) * 3;
    corpo = (
      <g transform={inc}>
        {/* metade de baixo da casca, com a borda quebrada em zigue-zague */}
        <path d={`M${bx - 50},${topo + 130} L${bx - 38},${topo + 118} L${bx - 26},${topo + 132} L${bx - 12},${topo + 116} L${bx},${topo + 130} L${bx + 12},${topo + 116} L${bx + 26},${topo + 132} L${bx + 38},${topo + 118} L${bx + 50},${topo + 130} Q${bx + 54},${topo + 190} ${bx},${topo + 190} Q${bx - 54},${topo + 190} ${bx - 50},${topo + 130} Z`} fill="#fffaf0" stroke="#6b5a3a" strokeWidth={3.5} strokeLinejoin="round" />
        {[[-24, 160], [16, 170], [30, 148]].map(([dx, dy], k) => <circle key={k} cx={bx + dx} cy={topo + dy} r={4} fill="#e8dcc0" />)}
        <circle cx={bx} cy={topo + 96} r={50} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <path d={`M${bx - 50},${topo + 130} L${bx - 38},${topo + 118} L${bx - 26},${topo + 132} L${bx - 12},${topo + 116} L${bx},${topo + 130} L${bx + 12},${topo + 116} L${bx + 26},${topo + 132} L${bx + 38},${topo + 118} L${bx + 50},${topo + 130} L${bx + 50},${topo + 146} L${bx - 50},${topo + 146} Z`} fill="#fffaf0" />
        <path d={`M${bx - 50},${topo + 130} L${bx - 38},${topo + 118} L${bx - 26},${topo + 132} L${bx - 12},${topo + 116} L${bx},${topo + 130} L${bx + 12},${topo + 116} L${bx + 26},${topo + 132} L${bx + 38},${topo + 118} L${bx + 50},${topo + 130}`} fill="none" stroke="#6b5a3a" strokeWidth={3.5} strokeLinejoin="round" />
        {/* topetinho */}
        {[-8, 0, 8].map((dx, k) => <path key={k} d={`M${bx + dx},${topo + 48} q${-6 + k * 6 + pisca},-22 ${4 + k * 2},-26`} fill="none" stroke={p.escuro} strokeWidth={4} strokeLinecap="round" />)}
        <Olho x={bx - 17} y={topo + 82} r={9} olhar={olhar} estado={est} f={f} /><Olho x={bx + 17} y={topo + 82} r={9} olhar={olhar} estado={est} f={f} />
        <polygon points={`${bx - 10},${topo + 96} ${bx + 10},${topo + 96} ${bx},${topo + 108 + boca * 8}`} fill="#f2873a" stroke="#8a3d10" strokeWidth={2} strokeLinejoin="round" />
        {[-1, 1].map((d) => <ellipse key={d} cx={bx + d * 32} cy={topo + 100} rx={7} ry={4} fill="#f4a6a6" opacity={0.8} />)}
        <text x={bx} y={topo + 176} textAnchor="middle" fontFamily={PX} fontSize={8} fill="#6b5a3a">{p.params >= 1 ? `${p.params}B` : `${Math.round(p.params * 1000)}M`}</text>
      </g>
    );
  } else if (arq === "fantasma") { // FANTASMINHA DE FONE (ou GOTA D'ÁGUA)
    const gota = p.var === "gota";
    const flut = Math.sin(f / 10) * 6;
    const barra = Array.from({ length: 5 }, (_, k) => `q${10},${(k % 2 ? -1 : 1) * 12 + Math.sin(f / 5 + k) * 4} 20,0`).join(" ");
    const pele = gota ? p.cor : "#f6f3ff";
    corpo = (
      <g transform={`${inc} translate(0 ${flut})`}>
        <ellipse cx={bx} cy={topo + 190 - flut} rx={36} ry={6} fill="#000" opacity={0.15} />
        {gota
          ? <path d={`M${bx},${topo - 4} C${bx + 20},${topo + 40} ${bx + 54},${topo + 80} ${bx + 54},${topo + 120} A54 54 0 0 1 ${bx - 54},${topo + 120} C${bx - 54},${topo + 80} ${bx - 20},${topo + 40} ${bx},${topo - 4} Z`} fill={pele} stroke={p.escuro} strokeWidth={4} />
          : <path d={`M${bx - 50},${topo + 168} L${bx - 50},${topo + 60} A50 50 0 0 1 ${bx + 50},${topo + 60} L${bx + 50},${topo + 168} ${barra.replace(/q10/g, "q-10").replace(/ 20,0/g, " -20,0")} Z`} fill={pele} stroke={p.escuro} strokeWidth={4} strokeLinejoin="round" />}
        {gota ? <path d={`M${bx + 30},${topo + 96} q10,14 4,34`} fill="none" stroke="#fff" strokeWidth={6} strokeLinecap="round" opacity={0.7} /> : null}
        <Olho x={bx - 17} y={topo + 86} r={10} olhar={olhar} estado={est} f={f} /><Olho x={bx + 17} y={topo + 86} r={10} olhar={olhar} estado={est} f={f} />
        <Boca x={bx} y={topo + 112} w={gota ? 12 : 9} abre={boca} cor={p.escuro} />
        {[-1, 1].map((d) => <ellipse key={d} cx={bx + d * 32} cy={topo + 104} rx={7} ry={4} fill="#f4a6a6" opacity={0.7} />)}
        {gota ? null : <g>
          {/* fone de ouvido + ondas de som (ele ouve o áudio e escreve o que ouviu) */}
          <path d={`M${bx - 50},${topo + 66} Q${bx - 50},${topo - 4} ${bx},${topo - 4} Q${bx + 50},${topo - 4} ${bx + 50},${topo + 66}`} fill="none" stroke="#2a2a2e" strokeWidth={7} />
          {[-1, 1].map((d) => <rect key={d} x={bx + d * 50 - 11} y={topo + 50} width={22} height={34} rx={9} fill={p.cor} stroke="#2a2a2e" strokeWidth={3} />)}
          {[0, 1, 2].map((k) => { const t = ((f + k * 14) % 42) / 42; return <path key={k} d={`M${bx + 68 + t * 30},${topo + 52} q10,15 0,30`} fill="none" stroke={p.cor} strokeWidth={3} strokeLinecap="round" opacity={1 - t} />; })}
        </g>}
      </g>
    );
  } else if (arq === "arvore") { // BONSAI NO VASO (ou OLMO)
    const olmo = p.var === "olmo";
    const vento = Math.sin(f / 16) * 4;
    const copa = olmo ? [[-34, 20, 30], [0, 6, 34], [34, 20, 30], [-18, 44, 28], [20, 44, 28]] : [[-40, 30, 22], [-6, 14, 26], [30, 26, 22], [44, 6, 16]];
    corpo = (
      <g transform={inc}>
        {olmo ? <g>{[-1, 1].map((d) => <path key={d} d={`M${bx + d * 12},${topo + 182} q${d * 12},2 ${d * 22},8`} stroke="#5a3a1e" strokeWidth={7} strokeLinecap="round" fill="none" />)}</g>
          : <g><polygon points={`${bx - 44},${topo + 160} ${bx + 44},${topo + 160} ${bx + 34},${topo + 190} ${bx - 34},${topo + 190}`} fill="#c25a34" stroke="#5a2a10" strokeWidth={3} strokeLinejoin="round" />
              <rect x={bx - 50} y={topo + 152} width={100} height={12} rx={3} fill="#a8492a" stroke="#5a2a10" strokeWidth={3} /></g>}
        <path d={`M${bx - 20},${topo + (olmo ? 186 : 154)} C${bx - 26},${topo + 120} ${bx + 10},${topo + 110} ${bx - 6},${topo + 64} L${bx + 18},${topo + 64} C${bx + 30},${topo + 110} ${bx - 2},${topo + 120} ${bx + 22},${topo + (olmo ? 186 : 154)} Z`} fill="#7a4f2a" stroke="#3e2410" strokeWidth={3.5} strokeLinejoin="round" />
        {[0, 1, 2].map((k) => <path key={k} d={`M${bx - 8 + k * 6},${topo + 128 + k * 8} q4,6 0,12`} fill="none" stroke="#3e2410" strokeWidth={2} opacity={0.6} />)}
        <g transform={`translate(${vento} 0)`}>
          {copa.map(([dx, dy, r], k) => <ellipse key={k} cx={bx + dx} cy={topo + dy + 10} rx={r * 1.35} ry={r} fill={k % 2 ? p.cor : p.escuro} stroke={p.escuro} strokeWidth={3} />)}
          {copa.map(([dx, dy, r], k) => <ellipse key={`l${k}`} cx={bx + dx - r * 0.3} cy={topo + dy + 4} rx={r * 0.6} ry={r * 0.35} fill={p.claro} opacity={0.6} />)}
        </g>
        <Olho x={bx - 6} y={topo + 96} r={7} olhar={olhar} estado={est} f={f} /><Olho x={bx + 12} y={topo + 96} r={7} olhar={olhar} estado={est} f={f} />
        <Boca x={bx + 3} y={topo + 112} w={9} abre={boca} />
        {olmo ? null : <text x={bx} y={topo + 180} textAnchor="middle" fontFamily={PX} fontSize={8} fill="#fff">{p.params >= 1 ? `${p.params}B` : "EMB"}</text>}
      </g>
    );
  } else { // ROBÔ
    corpo = (
      <g transform={inc}>
        <rect x={bx - 26} y={topo + 130} width={20} height={58} rx={4} fill={p.escuro} /><rect x={bx + 6} y={topo + 130} width={20} height={58} rx={4} fill={p.escuro} />
        <rect x={bx - 34} y={topo + 52} width={68} height={86} rx={8} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <rect x={bx - 18} y={topo + 68} width={36} height={26} rx={4} fill="#1b1b1f" />
        {[0, 1, 2].map((k) => <rect key={k} x={bx - 12 + k * 9} y={topo + 74} width={6} height={14} fill={(f / 5 + k) % 3 < 1.5 ? "#43b04a" : "#2a2a2e"} />)}
        <text x={bx} y={topo + 118} textAnchor="middle" fontFamily={PX} fontSize={8} fill={p.escuro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
        <rect x={bx - 4} y={topo - 10} width={8} height={18} fill={p.escuro} /><circle cx={bx} cy={topo - 12} r={6} fill={f % 30 < 15 ? "#ffd84a" : p.claro} />
        <rect x={bx - 30} y={topo + 4} width={60} height={50} rx={8} fill={p.cor} stroke={p.escuro} strokeWidth={4} />
        <Olho x={bx - 12} y={topo + 26} r={8} olhar={olhar} estado={est} f={f} /><Olho x={bx + 12} y={topo + 26} r={8} olhar={olhar} estado={est} f={f} />
        <rect x={bx - 12} y={topo + 42} width={24} height={6} rx={2} fill="#1b1b1f" />
        {boca > 0.1 ? <rect x={bx - 10} y={topo + 43} width={20 * boca} height={4} fill="#43b04a" /> : null}
      </g>
    );
  }
  return {
    maoD: d.mao, maoE: e.mao,
    costas: <Membro arq={arq} s={ombroE} cot={e.cot} mao={e.mao} p={p} f={f} frente={false} />,
    corpo,
    frente: <Membro arq={arq} s={ombroD} cot={d.cot} mao={d.mao} p={p} f={f} frente />,
  };
};
