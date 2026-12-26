// ⚡ Zeus no Olimpo, vendo a linha inteira como um tabuleiro de xadrez (Felipe, 24/12/2026).
// Cada peça é um card, cada casa uma etapa, cada lance um passo dos logs. A seta tracejada é o lance esperado.
import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export const W = 1280, H = 900, PASSO = 40, INTRO = 36, FIM = 110;
export type Peca = { id: string; app: string; linha: number; casa: number; falhou: boolean; feita: boolean; proxima: number | null; esperado_s: number | null; parado_s: number; atrasada: boolean };
export type Lance = { ts: number; peca?: string; de?: number; para?: number; falhou?: boolean; texto?: string; modelo?: string; zeus?: boolean; agente?: string; aprova?: boolean; quem?: string; pergunta?: string; porque?: string };
export type Dados = { casas: string[]; pecas: Peca[]; lances: Lance[]; sim: number; nao: number; skill: number };
export const duracao = (d: Dados) => INTRO + Math.max(1, d.lances.length) * PASSO + FIM;

const OURO = "#f5c542", TINTA = "#140f26", MARFIM = "#f6efe0";
const COR: Record<string, string> = { gateway: "#e7b53c", investigador: "#4cc3d9", falador: "#e56fa8", "mac-mini": "#8fd16a", sdlc: "#b99bff" };
const cor = (app: string) => COR[app] || "#d8d3c4";
const rnd = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const hora = (ts: number) => new Date(ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
const mix = (a: number, b: number, p: number) => a + (b - a) * p;

// ---------- o tabuleiro em perspectiva ----------
const TOPO = 470, BASE = 838, LT = 800, LB = 1190;
const ponto = (c: number, r: number) => {
  const v = r / 8, w = mix(LT, LB, v);
  return { x: W / 2 - w / 2 + (w * c) / 8, y: TOPO + (BASE - TOPO) * Math.pow(v, 1.12), e: 0.62 + 0.42 * v };
};
const casaPts = (c: number, r: number) => [ponto(c, r), ponto(c + 1, r), ponto(c + 1, r + 1), ponto(c, r + 1)].map((p) => `${p.x},${p.y}`).join(" ");
const assento = (c: number, linha: number) => ponto(c + 0.5, linha + 0.74);

// ---------- as peças ----------
const Forma: React.FC<{ tipo: string; fill: string }> = ({ tipo, fill }) => {
  const s = { fill, stroke: TINTA, strokeWidth: 2.4, strokeLinejoin: "round" as const };
  const base = <><ellipse cy={0} rx={21} ry={6} {...s} /><path d="M-18,-1 L-13,-9 H13 L18,-1 Z" {...s} /></>;
  if (tipo === "torre") return <g>{base}<path d="M-11,-9 L-9,-36 H9 L11,-9 Z" {...s} /><path d="M-15,-36 V-50 H-9 V-44 H-3 V-50 H3 V-44 H9 V-50 H15 V-36 Z" {...s} /></g>;
  if (tipo === "cavalo") return <g>{base}<path d="M-11,-9 C-12,-24 -2,-27 0,-33 L-14,-28 L-17,-36 L-3,-50 L-2,-58 L5,-51 C17,-45 17,-26 11,-9 Z" {...s} /><circle cx={0} cy={-43} r={2.2} fill={TINTA} /></g>;
  if (tipo === "bispo") return <g>{base}<path d="M-10,-9 L-6,-28 H6 L10,-9 Z" {...s} /><path d="M0,-58 C13,-48 13,-32 0,-28 C-13,-32 -13,-48 0,-58 Z" {...s} /><path d="M-3,-49 L5,-38" stroke={TINTA} strokeWidth={2.4} /><circle cy={-61} r={3.4} {...s} /></g>;
  if (tipo === "rainha") return <g>{base}<path d="M-11,-9 L-7,-34 H7 L11,-9 Z" {...s} /><path d="M-17,-52 L-8,-40 L0,-58 L8,-40 L17,-52 L11,-32 H-11 Z" {...s} />{[-17, 0, 17].map((x, i) => <circle key={x} cx={x} cy={i === 1 ? -61 : -55} r={3.6} fill={OURO} stroke={TINTA} strokeWidth={1.6} />)}</g>;
  return <g>{base}<path d="M-9,-9 C-4,-18 -4,-26 -6,-30 H6 C4,-26 4,-18 9,-9 Z" {...s} /><circle cy={-38} r={10} {...s} /></g>;
};
const tipoDe = (p: Peca) => p.feita ? "rainha" : p.app === "gateway" ? "torre" : p.app === "investigador" ? "cavalo" : p.app === "falador" ? "bispo" : "peao";

// ---------- o rei dos deuses ----------
const raio = (x1: number, y1: number, x2: number, y2: number, semente: number) => {
  let d = `M${x1},${y1}`;
  for (let i = 1; i < 9; i++) {
    const p = i / 9, j = (rnd(semente + i) - 0.5) * 46 * Math.sin(Math.PI * p);
    d += ` L${mix(x1, x2, p) + j},${mix(y1, y2, p) - j * 0.6}`;
  }
  return d + ` L${x2},${y2}`;
};
const MAO = { x: 838, y: 222 };

const Zeus: React.FC<{ f: number; olhar: { x: number; y: number }; furia: number }> = ({ f, olhar, furia }) => {
  const resp = Math.sin(f / 26) * 3;
  const dx = Math.max(-5, Math.min(5, (olhar.x - 640) / 90)), dy = Math.max(-2, Math.min(3.4, (olhar.y - 200) / 140));
  const pisca = (f % 137) < 5 ? 0.12 : 1;
  const pele = "#e9b98d", sombra = "#c68d63";
  return (
    <g>
      {[0, 1, 2].map((i) => <circle key={i} cx={640} cy={175} r={118 + i * 34 + Math.sin(f / 30 + i) * 6} fill="none" stroke={OURO} strokeOpacity={0.2 - i * 0.05 + furia * 0.12} strokeWidth={2} strokeDasharray={`${3 + i * 4} ${14 + i * 6}`} transform={`rotate(${(i % 2 ? -1 : 1) * f * 0.25} 640 175)`} />)}
      {/* trono */}
      <path d="M520,410 L532,130 Q640,42 748,130 L760,410 Z" fill="url(#marmore)" stroke={OURO} strokeWidth={4} />
      <path d="M548,150 Q640,82 732,150" fill="none" stroke={OURO} strokeWidth={3} />
      {[532, 748].map((x) => <circle key={x} cx={x} cy={130} r={13} fill={OURO} stroke={TINTA} strokeWidth={2} />)}
      <g transform={`translate(0,${resp})`}>
        {/* corpo e toga */}
        <path d="M560,418 C556,320 576,252 610,234 L670,234 C704,252 724,320 720,418 Z" fill={MARFIM} stroke={TINTA} strokeWidth={3} />
        <path d="M610,236 C640,280 690,320 716,400 L720,418 L668,418 C662,350 628,292 590,258 Z" fill="#6d4aff" stroke={TINTA} strokeWidth={2.4} />
        <path d="M590,300 Q600,360 586,416 M622,318 Q632,370 626,416 M700,330 Q690,370 696,412" fill="none" stroke="#c9bfa8" strokeWidth={3} />
        <circle cx={604} cy={248} r={11} fill={OURO} stroke={TINTA} strokeWidth={2} />
        {/* braço no apoio */}
        <path d="M584,262 C540,290 532,330 548,352" fill="none" stroke={pele} strokeWidth={30} strokeLinecap="round" />
        <circle cx={550} cy={355} r={17} fill={pele} stroke={TINTA} strokeWidth={2.4} />
        {/* braço erguido com o raio */}
        <path d={`M696,262 C752,286 792,276 ${MAO.x - 6},${MAO.y + 10}`} fill="none" stroke={pele} strokeWidth={30} strokeLinecap="round" />
        <path d={`M${MAO.x - 2},${MAO.y - 78} L${MAO.x + 26},${MAO.y - 70} L${MAO.x + 10},${MAO.y - 16} L${MAO.x + 30},${MAO.y - 14} L${MAO.x - 16},${MAO.y + 66} L${MAO.x - 4},${MAO.y + 6} L${MAO.x - 24},${MAO.y + 4} Z`} fill={OURO} stroke="#fff6c9" strokeWidth={3} filter="url(#brilho)" opacity={0.85 + 0.15 * Math.sin(f / 3)} />
        <circle cx={MAO.x - 2} cy={MAO.y + 6} r={17} fill={pele} stroke={TINTA} strokeWidth={2.4} />
        {/* cabelo, rosto, barba */}
        <path d="M576,178 C556,96 626,74 640,86 C660,70 724,100 704,180 C716,206 700,232 684,238 L596,238 C578,228 566,204 576,178 Z" fill="#e8e6f0" stroke={TINTA} strokeWidth={3} />
        <path d="M598,140 C604,112 676,112 682,140 L684,188 C676,214 604,214 596,188 Z" fill={pele} stroke={TINTA} strokeWidth={2.6} />
        {[618, 662].map((x) => (
          <g key={x} transform={`translate(${x},162) scale(1,${pisca})`}>
            <ellipse rx={12} ry={7} fill="#fff" stroke={TINTA} strokeWidth={2} />
            <circle cx={dx} cy={dy} r={4.6} fill={furia > 0.4 ? OURO : "#2b6cff"} /><circle cx={dx} cy={dy} r={2} fill={TINTA} />
          </g>
        ))}
        <path d={`M601,${148 + furia * 3} Q618,${139 + furia * 8} 634,${150 + furia * 6} M679,${148 + furia * 3} Q662,${139 + furia * 8} 646,${150 + furia * 6}`} fill="none" stroke="#f4f2fa" strokeWidth={8} strokeLinecap="round" />
        <path d="M640,160 L634,184 Q640,190 648,184" fill="none" stroke={sombra} strokeWidth={3} strokeLinecap="round" />
        <path d="M594,184 C600,200 622,186 640,192 C658,186 680,200 686,184 C700,232 680,262 666,268 C668,284 646,296 640,288 C634,296 612,284 614,268 C600,262 580,232 594,184 Z" fill="#f4f2fa" stroke={TINTA} strokeWidth={2.6} />
        <path d="M606,214 Q620,240 614,262 M640,222 Q636,252 640,278 M674,214 Q660,240 666,262" fill="none" stroke="#c7c3d8" strokeWidth={2.4} />
        <path d="M620,201 Q640,193 660,201" fill="none" stroke={TINTA} strokeWidth={3} strokeLinecap="round" />
        {/* louros */}
        {Array.from({ length: 13 }, (_, i) => { const a = Math.PI * (1.08 + (i / 12) * 0.84); return <ellipse key={i} cx={640 + Math.cos(a) * 52} cy={146 + Math.sin(a) * 40} rx={11} ry={5} fill={OURO} stroke={TINTA} strokeWidth={1.4} transform={`rotate(${(a * 180) / Math.PI + 90 + (i < 6 ? 40 : -40)} ${640 + Math.cos(a) * 52} ${146 + Math.sin(a) * 40})`} />; })}
      </g>
    </g>
  );
};

const Ceu: React.FC<{ f: number; clarao: number }> = ({ f, clarao }) => (
  <g>
    <rect width={W} height={H} fill="url(#ceu)" />
    {Array.from({ length: 90 }, (_, i) => <circle key={i} cx={rnd(i) * W} cy={rnd(i + 99) * 330} r={0.6 + rnd(i + 7) * 1.5} fill="#fff" opacity={0.25 + 0.6 * Math.abs(Math.sin(f / 22 + i))} />)}
    <path d="M0,470 L150,330 L250,392 L400,250 L520,370 L640,300 L770,372 L900,242 L1040,388 L1140,320 L1280,440 L1280,520 L0,520 Z" fill="#2a2257" />
    <path d="M400,250 L440,290 L418,286 L396,306 L382,268 Z M900,242 L944,292 L916,284 L890,302 L876,266 Z" fill="#e9e6ff" opacity={0.8} />
    {[70, 150, 1096, 1176].map((x) => (
      <g key={x}>
        <rect x={x} y={214} width={34} height={240} fill="url(#marmore)" stroke={TINTA} strokeWidth={2} />
        {[9, 17, 25].map((o) => <line key={o} x1={x + o} y1={222} x2={x + o} y2={446} stroke="#b9ae93" strokeWidth={2} />)}
        <rect x={x - 9} y={198} width={52} height={18} rx={3} fill="url(#marmore)" stroke={OURO} strokeWidth={2} />
      </g>
    ))}
    {Array.from({ length: 16 }, (_, i) => { const x = ((i * 137 + f * (0.35 + rnd(i) * 0.5)) % (W + 260)) - 130; const y = 356 + rnd(i + 3) * 96; return <g key={i} transform={`translate(${x},${y})`} opacity={0.55}><ellipse rx={70} ry={17} fill="#cfc8ff" /><ellipse cx={30} cy={-10} rx={38} ry={17} fill="#e6e1ff" /><ellipse cx={-28} cy={-7} rx={30} ry={13} fill="#ddd7ff" /></g>; })}
    <rect width={W} height={H} fill="#fff7cc" opacity={clarao * 0.16} />
  </g>
);

const Tabua: React.FC<{ x: number; titulo: string; valor: string; corV: string }> = ({ x, titulo, valor, corV }) => (
  <g transform={`translate(${x},120)`}>
    <rect x={-86} y={-36} width={172} height={84} rx={12} fill="#1d1740" stroke={OURO} strokeWidth={2.5} />
    <text y={-12} textAnchor="middle" fontSize={13} fill="#cfc8ff" fontWeight={700} letterSpacing={1.5}>{titulo}</text>
    <text y={30} textAnchor="middle" fontSize={34} fill={corV} fontWeight={800}>{valor}</text>
  </g>
);

export const Olimpo: React.FC<Dados> = (d) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const k = Math.min(d.lances.length - 1, Math.floor((f - INTRO) / PASSO));
  const t = f < INTRO ? 0 : Math.max(0, Math.min(1, (f - INTRO - k * PASSO) / PASSO));
  const lance = k >= 0 ? d.lances[k] : undefined;
  const acabou = f >= INTRO + d.lances.length * PASSO;
  const anda = interpolate(t, [0.05, 0.6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });

  // onde cada peça está neste quadro: parte da casa antes do primeiro lance e aplica os lances até o atual
  const estado = d.pecas.map((p) => {
    const meus = d.lances.map((l, i) => ({ l, i })).filter((x) => x.l.peca === p.id);
    let casa = meus.length ? meus[0].l.de! : p.casa, falhou = meus.length ? false : p.falhou, salto = 0, ativo = false;
    for (const { l, i } of meus) {
      if (acabou || i < k) { casa = l.para!; falhou = !!l.falhou; }
      else if (i === k) { casa = mix(l.de!, l.para!, anda); falhou = !!l.falhou && anda > 0.9; salto = Math.sin(Math.PI * anda) * (l.de === l.para ? 14 : 46); ativo = true; }
    }
    const restam = !acabou && meus.some((x) => x.i >= k);
    return { p, casa, falhou, salto, ativo, parada: !restam };
  });

  const ordem = !acabou && lance?.zeus ? lance : undefined;
  const lado = ordem ? (k % 2 ? 1 : -1) : 0;
  const alvoOrdem = { x: 640 + lado * 368, y: 318 };
  const andando = estado.find((e) => e.ativo);
  const olhar = ordem ? alvoOrdem : andando ? assento(andando.casa, andando.p.linha) : { x: 640 + Math.sin(f / 50) * 380, y: 640 };
  const golpe = ordem ? interpolate(t, [0, 0.12, 0.45, 0.6], [0, 1, 1, 0], { extrapolateRight: "clamp" }) : 0;
  const furia = ordem && !ordem.aprova ? golpe : 0;
  const entra = spring({ frame: f, fps, config: { damping: 14 } });

  const fala = ordem ? `${hora(ordem.ts)}  ·  ${ordem.agente} pergunta  →  ${ordem.aprova ? "autorizado" : "negado"}: ${ordem.porque || ordem.quem}`
    : !acabou && lance?.peca ? `${hora(lance.ts)}  ·  ${lance.peca}: ${d.casas[lance.de!]} → ${lance.falhou ? "caiu" : d.casas[lance.para!]}${lance.modelo ? "  ·  " + lance.modelo : ""}  ·  ${lance.texto || ""}`
      : acabou ? `Vejo ${d.pecas.filter((p) => p.proxima !== null).length} lances esperados e ${d.pecas.filter((p) => p.atrasada).length} atrasados.` : "Do alto do Olimpo, a linha inteira.";

  return (
    <AbsoluteFill style={{ background: TINTA, fontFamily: "-apple-system, Segoe UI, sans-serif" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="100%">
        <defs>
          <linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0c0824" /><stop offset="0.45" stopColor="#3a2a7c" /><stop offset="0.62" stopColor="#c26a8a" /><stop offset="1" stopColor="#140f26" /></linearGradient>
          <linearGradient id="marmore" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#fdf9ef" /><stop offset="1" stopColor="#c8bd9f" /></linearGradient>
          <filter id="brilho" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="6" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        <Ceu f={f} clarao={golpe} />
        <g transform={`translate(0,${(1 - entra) * -60})`} opacity={entra}><Zeus f={f} olhar={olhar} furia={furia} /></g>
        <Tabua x={300} titulo="AUTORIZOU HOJE" valor={String(d.sim)} corV="#7ee2a8" />
        <Tabua x={980} titulo="NEGOU HOJE" valor={String(d.nao)} corV={d.nao ? "#ff8a8a" : "#e9e6ff"} />

        {/* o tabuleiro */}
        <polygon points={[ponto(-0.14, -0.16), ponto(8.14, -0.16), ponto(8.14, 8.16), ponto(-0.14, 8.16)].map((p) => `${p.x},${p.y}`).join(" ")} fill="#4a2f1d" stroke={OURO} strokeWidth={4} />
        {Array.from({ length: 64 }, (_, i) => { const c = i % 8, r = Math.floor(i / 8); return <polygon key={i} points={casaPts(c, r)} fill={(c + r) % 2 ? "#4b3f72" : "#cfc3e6"} />; })}
        <polygon points={casaPts(7, 0).split(" ")[0] + " " + casaPts(7, 0).split(" ")[1] + " " + casaPts(7, 7).split(" ")[2] + " " + casaPts(7, 7).split(" ")[3]} fill={OURO} opacity={0.2 + 0.08 * Math.sin(f / 14)} />
        {d.casas.map((nome, c) => { const p = ponto(c + 0.5, 0); return <g key={nome} transform={`translate(${p.x},${TOPO - 18})`}><rect x={-44} y={-13} width={88} height={22} rx={11} fill="#1d1740" stroke={OURO} strokeWidth={1.4} /><text y={3} textAnchor="middle" fontSize={12.5} fontWeight={800} fill={MARFIM}>{nome.toUpperCase()}</text></g>; })}

        {/* o lance esperado de cada peça parada */}
        {estado.filter((e) => e.parada && e.p.proxima !== null && !e.falhou).map(({ p, casa }) => {
          const a = assento(casa, p.linha), b = assento(p.proxima!, p.linha), c = p.atrasada ? "#ff5d5d" : "#ffe58a";
          return <g key={p.id} opacity={0.55 + 0.4 * Math.sin(f / 9)}>
            <polygon points={casaPts(p.proxima!, p.linha)} fill={c} opacity={0.34} />
            <path d={`M${a.x + 18},${a.y - 6} L${b.x - 16},${b.y - 6}`} stroke={c} strokeWidth={3.5} strokeDasharray="8 7" strokeDashoffset={-f} fill="none" />
            <path d={`M${b.x - 18},${b.y - 13} L${b.x - 4},${b.y - 6} L${b.x - 18},${b.y + 1} Z`} fill={c} />
          </g>;
        })}

        {estado.slice().sort((a, b) => a.p.linha - b.p.linha).map(({ p, casa, falhou, salto, ativo, parada }) => {
          const a = assento(casa, p.linha);
          return <g key={p.id} transform={`translate(${a.x},${a.y})`}>
            {parada && p.atrasada ? <ellipse rx={30 * a.e + 5 * Math.sin(f / 5)} ry={10 * a.e} fill="none" stroke="#ff5d5d" strokeWidth={3} /> : null}
            {ativo ? <ellipse rx={32 * a.e} ry={11 * a.e} fill={OURO} opacity={0.55} filter="url(#brilho)" /> : <ellipse rx={23 * a.e} ry={6 * a.e} fill="#000" opacity={0.3} />}
            <g transform={`translate(0,${-salto}) scale(${a.e * 0.98}) rotate(${falhou ? 72 : 0})`} opacity={falhou ? 0.75 : 1}>
              <Forma tipo={tipoDe(p)} fill={falhou ? "#8c3b45" : cor(p.app)} />
            </g>
            <g transform={`translate(0,${11 * a.e})`}><rect x={-33} y={-8} width={66} height={14} rx={7} fill="#140f26" opacity={0.85} /><text y={3} textAnchor="middle" fontSize={9.5} fontWeight={800} fill={cor(p.app)}>{p.id}</text></g>
            {parada && p.atrasada ? <text x={22 * a.e} y={-44 * a.e} fontSize={22} fontWeight={900} fill="#ff5d5d">!</text> : null}
          </g>;
        })}

        {ordem ? (() => {
          const c = ordem.aprova ? OURO : "#ff5d5d";
          return <g>
            {t < 0.5 ? <path d={raio(MAO.x, MAO.y, alvoOrdem.x, alvoOrdem.y, k * 13 + Math.floor(f / 3))} fill="none" stroke={c} strokeWidth={5} opacity={golpe} filter="url(#brilho)" /> : null}
            <g transform={`translate(${alvoOrdem.x},${alvoOrdem.y}) scale(${interpolate(t, [0.05, 0.2], [0.4, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })})`}>
              <rect x={-104} y={-32} width={208} height={64} rx={14} fill="#1d1740" stroke={c} strokeWidth={3} />
              <text y={-7} textAnchor="middle" fontSize={17} fontWeight={800} fill={MARFIM}>{ordem.agente}</text>
              <text y={19} textAnchor="middle" fontSize={15} fontWeight={900} fill={c}>{ordem.aprova ? "✓ AUTORIZADO" : "✕ NEGADO"}</text>
            </g>
          </g>;
        })() : null}

        <rect x={40} y={14} width={W - 80} height={34} rx={17} fill="#1d1740" stroke={OURO} strokeWidth={1.6} />
        <text x={W / 2} y={36} textAnchor="middle" fontSize={15} fontWeight={700} fill={MARFIM}>{fala.length > 150 ? fala.slice(0, 149) + "…" : fala}</text>
      </svg>
    </AbsoluteFill>
  );
};
