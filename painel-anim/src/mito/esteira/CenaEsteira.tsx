import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, MARMORE, MARMORE_SOMBRA, OURO, PX, SANS, useDesde } from "../Palco";
import { Legenda, Selo, entre, estala, fase, freia, suave, type Pt } from "../cinema";
import type { CenaEsteiraDados } from "./dados";

// 🌍 Atlas, o titã condenado a carregar o céu. Aqui o céu é o card: ele leva o globo pelas cinco estações da esteira
// (card, código, testes, revisão, main). Na estação do código fica a ampulheta da fila de IA: a areia corre enquanto o
// pedido espera a vez. Falas: o card de agora, a fila, a última entrega (chega ao main ou cai onde parou) e o placar.

export type PropsEsteira = { d: CenaEsteiraDados; inicio?: number };
export const EP = 300;                                    // quadros de cada fala
export const XS = [170, 395, 620, 845, 1070];             // as cinco estações
const CHAO = 300, ESC = 0.75, ROTULO = ["CARD", "CÓDIGO", "TESTES", "REVISÃO", "MAIN"];
const PELE = "#c98a5a", PELE_ESC = "#9a5e36", TUNICA = "#3b5ba5", TUNICA_ESC = "#27407a", GLOBO = "#1d3f73";

/** O titã: pés em (0,0), ~175 de altura, olhando para a direita, braços no globo. */
export const Tita: React.FC<{ f: number; andar: number; carrega: boolean; curva: number }> = ({ f, andar, carrega, curva }) => {
  const s = Math.sin(f / 7) * andar, sobe = Math.abs(Math.sin(f / 7)) * 3 * andar;
  const perna = (x: number, k: number, atras: boolean) => {
    const pe = { x: x + k * 26, y: -Math.max(0, k) * 8 }, jo = { x: x + k * 16 + 7, y: -40 };
    return (
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d={`M${x},-78 L${jo.x},${jo.y} L${pe.x},${pe.y - 7}`} stroke={LINHA} strokeWidth={24} />
        <path d={`M${x},-78 L${jo.x},${jo.y} L${pe.x},${pe.y - 7}`} stroke={atras ? PELE_ESC : PELE} strokeWidth={17} />
        <path d={`M${pe.x - 13},${pe.y} h30 q1,-11 -11,-12 h-19 Z`} fill="#6b3a1a" stroke={LINHA} strokeWidth={3} />
      </g>
    );
  };
  const mao: Pt = carrega ? { x: 26, y: -204 } : { x: 34 + s * 6, y: -84 }, maoE: Pt = carrega ? { x: -24, y: -208 } : { x: -30 - s * 6, y: -84 };
  const braco = (o: Pt, m: Pt, atras: boolean) => {
    const c = carrega ? { x: o.x + (atras ? -26 : 28), y: o.y - 22 } : { x: (o.x + m.x) / 2 + (atras ? -6 : 8), y: (o.y + m.y) / 2 + 6 };
    return (
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d={`M${o.x},${o.y} L${c.x},${c.y} L${m.x},${m.y}`} stroke={LINHA} strokeWidth={22} />
        <path d={`M${o.x},${o.y} L${c.x},${c.y} L${m.x},${m.y}`} stroke={atras ? PELE_ESC : PELE} strokeWidth={15} />
        <circle cx={m.x} cy={m.y} r={9} fill={atras ? PELE_ESC : PELE} stroke={LINHA} strokeWidth={3} />
      </g>
    );
  };
  return (
    <g transform={`translate(0 ${-sobe})`}>
      {perna(-12, -s, true)}
      <g transform={`rotate(${curva} 0 -78)`}>
        {braco({ x: -22, y: -140 }, maoE, true)}
        <path d="M-34,-150 Q0,-166 34,-150 L28,-80 Q0,-70 -28,-80 Z" fill={PELE} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d="M-24,-128 Q-4,-118 18,-126 M-18,-104 Q0,-98 16,-104" stroke={PELE_ESC} strokeWidth={3} fill="none" strokeLinecap="round" />
        {/* túnica atravessada no peito */}
        <path d="M-36,-150 L22,-88 L30,-70 L-30,-62 L-34,-96 Z" fill={TUNICA} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        <path d="M-30,-62 L30,-70 L34,-46 Q0,-38 -34,-44 Z" fill={TUNICA_ESC} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        <path d="M-12,-58 l-3,16 M6,-60 l1,17 M22,-62 l3,16" stroke={LINHA} strokeWidth={2} opacity={0.5} />
        {/* cabeça curvada sob o peso, barba e faixa de louro */}
        <g transform={`translate(4 -168) rotate(${carrega ? 14 : 0})`}>
          <path d="M-18,6 Q-21,-24 2,-26 Q24,-24 22,2 Q22,16 12,22 L-8,22 Q-18,18 -18,6 Z" fill={PELE} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
          <path d="M-18,-4 Q-20,-30 4,-28 Q22,-27 22,-10 Q8,-18 -6,-12 Z" fill="#5b3a22" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          <path d="M-6,8 Q0,40 12,34 Q26,28 22,6 Q12,14 -6,8 Z" fill="#e7e2d8" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          <path d="M-16,-12 Q4,-22 22,-12" stroke="#3f9b5a" strokeWidth={5} fill="none" strokeLinecap="round" />
          <ellipse cx={13} cy={-1} rx={2.6} ry={f % 140 < 5 ? 0.5 : 2.6} fill={LINHA} />
          <path d="M8,-7 L18,-5" stroke={LINHA} strokeWidth={2.5} strokeLinecap="round" />
        </g>
      </g>
      {perna(14, s, false)}
      <g transform={`rotate(${curva} 0 -78)`}>{braco({ x: 24, y: -140 }, mao, false)}</g>
    </g>
  );
};

/** O globo do céu com o card escrito no equador. */
export const Globo: React.FC<{ x: number; y: number; r?: number; texto: string; f: number; giro?: number; brilho?: number }> = ({ x, y, r = 44, texto, f, giro = 0, brilho = 0 }) => (
  <g transform={`translate(${x} ${y}) rotate(${giro})`}>
    {brilho > 0 ? <circle r={r + 26} fill={OURO} opacity={0.25 * brilho} /> : null}
    <circle r={r} fill={GLOBO} stroke={LINHA} strokeWidth={4} />
    {[-0.55, 0, 0.55].map((k) => <ellipse key={k} cx={0} cy={0} rx={r * Math.abs(Math.cos(f / 40 + k * 2))} ry={r} fill="none" stroke="#7fa6dd" strokeWidth={1.6} opacity={0.7} />)}
    <path d={`M${-r},0 H${r} M${-r * 0.87},${-r / 2} H${r * 0.87} M${-r * 0.87},${r / 2} H${r * 0.87}`} stroke="#7fa6dd" strokeWidth={1.4} opacity={0.6} />
    {[[-18, -22], [14, -28], [24, 14], [-26, 18], [2, 30]].map(([a, b], k) => <circle key={k} cx={(a * r) / 44} cy={(b * r) / 44} r={2.2} fill="#fff4c2" opacity={0.6 + 0.4 * Math.sin(f / 9 + k)} />)}
    <rect x={-Math.max(r * 0.95, texto.length * 4.4 + 8)} y={-11} width={Math.max(r * 1.9, texto.length * 8.8 + 16)} height={22} rx={6} fill="#fffaf0" stroke={LINHA} strokeWidth={2.5} />
    <text y={5} textAnchor="middle" fontFamily={SANS} fontSize={13} fontWeight={900} fill={LINHA}>{texto || "—"}</text>
  </g>
);

/** Estação: um marco de pedra com o nome; a do código leva a ampulheta da fila; a última é o templo do main. */
const Estacao: React.FC<{ i: number; ativa: boolean; f: number }> = ({ i, ativa, f }) => {
  const x = XS[i];
  return (
    <g transform={`translate(${x} ${CHAO})`}>
      {ativa ? <ellipse cx={0} cy={-2} rx={66} ry={12} fill={OURO} opacity={0.35 + 0.15 * Math.sin(f / 10)} /> : null}
      {i === 4 ? (
        <g>
          <rect x={-58} y={-12} width={116} height={12} fill={MARMORE} stroke={LINHA} strokeWidth={3} />
          {[-44, 44].map((cx) => <g key={cx}><rect x={cx - 8} y={-100} width={16} height={88} fill={MARMORE} stroke={LINHA} strokeWidth={3} /><path d={`M${cx - 2},-96 v80 M${cx + 3},-96 v80`} stroke={MARMORE_SOMBRA} strokeWidth={2} /></g>)}
          <path d="M-64,-100 H64 L0,-132 Z" fill={MARMORE} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
          <rect x={-26} y={-34} width={52} height={22} fill={MARMORE_SOMBRA} stroke={LINHA} strokeWidth={2.5} />
        </g>
      ) : (
        <g>
          <path d="M-24,0 L-20,-38 L20,-38 L24,0 Z" fill="#9a8f80" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
          <rect x={-28} y={-46} width={56} height={10} fill="#b8ad9c" stroke={LINHA} strokeWidth={3} />
        </g>
      )}
    </g>
  );
};

const Nome: React.FC<{ i: number; ativa: boolean }> = ({ i, ativa }) => (
  <g transform={`translate(${XS[i]} ${CHAO + (i === 4 ? -146 : -60)})`}>
    <rect x={-40} y={-15} width={80} height={21} rx={5} fill={ativa ? OURO : "#fffaf0"} stroke={LINHA} strokeWidth={2.5} />
    <text y={0} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={900} fill={LINHA}>{ROTULO[i]}</text>
  </g>
);

/** Ampulheta da fila: a areia cai enquanto o pedido espera; quando o modelo escreve, ela fica de pé e brilha. */
const Ampulheta: React.FC<{ x: number; y: number; f: number; correndo: boolean; esc: number }> = ({ x, y, f, correndo, esc }) => {
  const k = correndo ? (f % 240) / 240 : 0.5;
  return (
    <g transform={`translate(${x} ${y}) scale(${esc})`}>
      <rect x={-20} y={-50} width={40} height={6} rx={2} fill="#6b3a1a" stroke={LINHA} strokeWidth={2.5} />
      <rect x={-20} y={0} width={40} height={6} rx={2} fill="#6b3a1a" stroke={LINHA} strokeWidth={2.5} />
      <path d="M-15,-44 Q-15,-26 -3,-22 Q-15,-18 -15,0 H15 Q15,-18 3,-22 Q15,-26 15,-44 Z" fill="#e8f4ff" fillOpacity={0.75} stroke={LINHA} strokeWidth={2.5} />
      <path d={`M${-12 + k * 9},${-42 + k * 17} H${12 - k * 9} L0,-24 Z`} fill="#e3b04b" />
      <path d={`M-13,-1 Q0,${-1 - k * 15} 13,-1 Z`} fill="#e3b04b" />
      {correndo ? <line x1={0} y1={-24} x2={0} y2={-3} stroke="#e3b04b" strokeWidth={2} strokeDasharray="3 3" strokeDashoffset={-f} /> : null}
    </g>
  );
};

/** Onde o Atlas está, o que leva e se anda, a cada quadro da fala. */
function marcha(d: CenaEsteiraDados, tipo: string, q: number) {
  const aqui = XS[d.card.estacao];
  if (tipo === "resultado" && d.ultima) {
    const ate = d.ultima.ok ? 4 : Math.min(3, Math.max(0, d.ultima.parada)), k = suave(fase(q, 16, 40 + ate * 40));
    return { x: entre(XS[0] - 80, XS[ate] - (ate === 4 ? 110 : 80), k), andar: k > 0 && k < 1 ? 1 : 0, texto: d.ultima.key, carrega: q < 40 + ate * 40 + 16 };
  }
  if (d.card.parado) return { x: XS[0] - 70, andar: 0, texto: d.card.alvo, carrega: false };
  const de = XS[Math.max(0, d.card.estacao - 1)] - 80, para = aqui - (d.card.estacao === 4 ? 110 : 80);
  const k = tipo === "agora" ? suave(fase(q, 10, 90)) : 1;
  const cai = d.card.fim === "falhou" && tipo === "agora";
  return { x: entre(de, para, k), andar: k > 0 && k < 1 ? 1 : 0, texto: d.card.alvo, carrega: !(cai && q > 110) && !(d.card.fim === "pronto" && q > 110 && tipo === "agora") };
}

export const CenaEsteira: React.FC<PropsEsteira> = ({ d, inicio }) => {
  const f = useCurrentFrame(), d0 = useDesde(d.chave), desde = inicio == null ? d0 : Math.max(0, f - inicio);
  const ep = d.episodios[Math.floor(desde / EP) % d.episodios.length], q = desde % EP;
  const m = marcha(d, ep.tipo, q);
  const ativa = ep.tipo === "resultado" && d.ultima ? (d.ultima.ok ? 4 : d.ultima.parada) : d.card.estacao;
  const esperando = d.fila.pedido === "esperando", zoomFila = ep.tipo === "fila" ? estala(fase(q, 6, 24)) : 0;

  // globo: nos ombros; solto quando chega ao main (fica no altar) ou quando cai (rola de volta)
  const ombro = { x: m.x + 2 * ESC, y: CHAO - 252 * ESC };
  let gx = ombro.x, gy = ombro.y, giro = 0, brilho = 0, selo: { texto: string; cor: string; t: number } | null = null;
  const chegada = ep.tipo === "resultado" && d.ultima ? 40 + (d.ultima.ok ? 4 : Math.min(3, Math.max(0, d.ultima.parada))) * 40 + 16 : 110;
  const ok = ep.tipo === "resultado" ? !!d.ultima?.ok : d.card.fim === "pronto";
  const caiu = ep.tipo === "resultado" ? !!d.ultima && !d.ultima.ok : d.card.fim === "falhou" && ep.tipo === "agora";
  const acabou = (ep.tipo === "resultado" && !!d.ultima) || (ep.tipo === "agora" && d.card.fim !== "" && !d.card.parado);
  if (acabou && q > chegada) {
    const k = freia(fase(q, chegada, chegada + 40));
    if (ok) { gx = entre(ombro.x, XS[4], k); gy = entre(ombro.y, CHAO - 80, k); brilho = fase(q, chegada + 30, chegada + 60); }
    else { const r = fase(q, chegada, chegada + 70); gx = ombro.x + 30 - r * 150; gy = r < 0.3 ? entre(ombro.y, CHAO - 44, r / 0.3) : CHAO - 44 - Math.abs(Math.sin(r * 9)) * 22 * (1 - r); giro = -r * 400; }
    selo = { texto: ok ? "NO MAIN" : `PAROU EM ${ROTULO[ep.tipo === "resultado" ? Math.min(3, Math.max(0, d.ultima?.parada ?? 2)) : d.card.estacao]}`, cor: ok ? "#15803d" : "#a3282b", t: q - chegada - 30 };
  } else if (!m.carrega) { gx = m.x + 70; gy = CHAO - 44; }
  if (ep.tipo === "fila") selo = { texto: esperando ? (d.fila.haMin < 1 ? "ACABOU DE ENTRAR NA FILA" : `NA FILA HÁ ${d.fila.haMin} MIN`) : d.fila.pedido === "escrevendo" ? (d.fila.estacao === 3 ? "O TECH LEAD REVISA" : "O MODELO ESCREVE") : "FILA LIVRE", cor: esperando ? "#b45309" : "#15803d", t: q - 30 };

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%" style={{ display: "block" }}>
      <defs>
        <linearGradient id="atl-ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0e1033" /><stop offset="1" stopColor="#5b3f7a" /></linearGradient>
        <linearGradient id="atl-monte" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7a5c8f" /><stop offset="1" stopColor="#3d2b52" /></linearGradient>
      </defs>
      <rect width={1280} height={400} fill="url(#atl-ceu)" />
      {Array.from({ length: 40 }, (_, j) => <circle key={j} cx={(j * 211) % 1280} cy={6 + ((j * 53) % 170)} r={j % 4 ? 1.2 : 2.1} fill="#fff" opacity={0.3 + 0.5 * Math.abs(Math.sin(f / 30 + j))} />)}
      {/* constelação das cinco estações */}
      <path d="M520,40 L580,62 L640,48 L700,70 L760,52" fill="none" stroke="#c7b8ff" strokeWidth={1.2} opacity={0.4} />
      {[520, 580, 640, 700, 760].map((x, j) => <circle key={x} cx={x} cy={[40, 62, 48, 70, 52][j]} r={j <= ativa ? 3.2 : 2} fill={j <= ativa ? OURO : "#c7b8ff"} />)}
      <path d="M-20,250 L120,200 L260,232 L420,180 L560,226 L720,170 L880,220 L1040,176 L1180,214 L1300,190 L1300,320 L-20,320 Z" fill="url(#atl-monte)" opacity={0.85} />
      {/* a estrada das estações */}
      <rect x={0} y={CHAO} width={1280} height={30} fill="#8a6b45" />
      <path d={`M0,${CHAO} H1280`} stroke={LINHA} strokeWidth={4} />
      <path d={`M40,${CHAO + 14} H1240`} stroke="#c9a878" strokeWidth={3} strokeDasharray="22 16" strokeDashoffset={m.andar ? -f * 2 : 0} />
      {XS.map((_, i) => <Estacao key={i} i={i} ativa={i === ativa} f={f} />)}
      <Ampulheta x={XS[d.fila.estacao] + 50 + zoomFila * 40} y={CHAO - 6 - zoomFila * 60} f={f} correndo={esperando} esc={0.8 + zoomFila * 0.9} />

      {/* o titã e o globo */}
      <g transform={`translate(${m.x} ${CHAO}) scale(${ESC})`}><Tita f={f} andar={m.andar} carrega={m.carrega && !(acabou && q > chegada)} curva={m.carrega ? 8 : 0} /></g>
      {d.card.parado && ep.tipo !== "resultado" ? <text x={m.x + 24} y={CHAO - 150 - (f % 60) / 3} fontFamily={PX} fontSize={14} fill="#fff" opacity={1 - (f % 60) / 60}>z</text> : null}
      <Globo x={gx} y={gy} r={m.carrega && !(acabou && q > chegada) ? 36 : 30} texto={m.texto} f={f} giro={giro} brilho={brilho} />
      {XS.map((_, i) => <Nome key={i} i={i} ativa={i === ativa} />)}
      {caiu && acabou && q > chegada ? <g transform={`translate(${m.x - 16} ${CHAO - 150})`} opacity={fase(q, chegada, chegada + 20)}><text fontFamily={PX} fontSize={18} fill="#ff8a7a">!</text></g> : null}

      {/* placa */}
      <g transform="translate(20 16)">
        <rect width={300} height={56} rx={10} fill="#fff7e6" stroke={LINHA} strokeWidth={3} /><rect width={10} height={56} rx={4} fill={TUNICA} stroke={LINHA} strokeWidth={3} />
        <text x={24} y={26} fontFamily={PX} fontSize={14} fill={LINHA}>ATLAS</text><text x={24} y={45} fontFamily={SANS} fontSize={14} fill="#4b4453">Titã que carrega a esteira</text>
        <text x={286} y={26} textAnchor="end" fontFamily={SANS} fontSize={14} fontWeight={800} fill={d.aplicados > 0 ? "#15803d" : "#b45309"}>{d.aplicados}/{d.cards} no main</text>
      </g>
      {/* fila ao vivo */}
      <g transform="translate(990 14)">
        <rect width={270} height={84} rx={12} fill="#1b1022" fillOpacity={0.88} stroke="#c7b8ff" strokeWidth={2.5} />
        <text x={14} y={24} fontFamily={PX} fontSize={10} fill="#c7b8ff">FILA DE IA</text>
        <text x={256} y={24} textAnchor="end" fontFamily={SANS} fontSize={13} fontWeight={800} fill={esperando ? "#fbbf24" : "#4ade80"}>{esperando ? (d.fila.haMin < 1 ? "entrou agora" : `esperando ${d.fila.haMin} min`) : d.fila.pedido === "escrevendo" ? `${d.fila.estacao === 3 ? "revisando" : "escrevendo"} ${d.fila.haMin} min` : "livre"}</text>
        <text x={14} y={50} fontFamily={SANS} fontSize={13} fill="#f8ead0">espera média (7 dias)</text>
        <text x={256} y={50} textAnchor="end" fontFamily={SANS} fontSize={14} fontWeight={800} fill="#fff">{d.fila.esperaMin} min</text>
        <text x={14} y={72} fontFamily={SANS} fontSize={13} fill="#f8ead0">chamadas que falharam</text>
        <text x={256} y={72} textAnchor="end" fontFamily={SANS} fontSize={14} fontWeight={800} fill={d.fila.falhasPct > 20 ? "#fca5a5" : "#fff"}>{d.fila.falhasPct}%</text>
      </g>
      {d.card.modelo && !d.card.parado && ep.tipo === "agora" ? <g transform={`translate(${XS[d.card.estacao] + 40} ${CHAO - 96})`} opacity={fase(q, 90, 110)}>
        <rect x={-((d.card.modelo.length + (d.card.volta ? 13 : 0)) * 3.6 + 12)} y={-16} width={(d.card.modelo.length + (d.card.volta ? 13 : 0)) * 7.2 + 24} height={22} rx={6} fill="#1b1022" stroke="#c7b8ff" strokeWidth={2} />
        <text y={0} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={700} fill="#fff">{d.card.modelo}{d.card.volta ? ` · tentativa ${d.card.volta}` : ""}</text>
      </g> : null}
      {selo ? <Selo texto={selo.texto} cor={selo.cor} t={selo.t} x={640} y={124} tam={13} giro={-4} /> : null}
      <Legenda quem={ep.quem} cor={ep.tipo === "fila" ? "#7c3aed" : ep.tipo === "resultado" ? (d.ultima?.ok ? "#15803d" : "#a3282b") : "#3b5ba5"} texto={ep.texto} t={q + 8} x={24} largura={1230} />
    </svg>
  );
};
