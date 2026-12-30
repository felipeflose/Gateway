// Os personagens do reino (Felipe, 30/12/2026), desenhados a partir das imagens de gateway/static/olimpo/cena:
// cabelo, barba, roupa, cor e o objeto de cada um. Só se mexe quem está trabalhando: parado, o desenho não muda.
// Origem nos pés, ~230 de altura (a mesma do Deus das abas).
import React from "react";

const L = "#24160c";
type Cabelo = "curto" | "cacheado" | "longo" | "coque" | "calvo";
type Roupa = "toga" | "vestido" | "armadura" | "pele" | "avental" | "manto" | "tronco";
type Cabeca = "louros" | "capacete" | "coroa" | "capuz" | "lua" | "chapeu" | "flores" | "nada";
type Objeto = "raio" | "lira" | "lanterna" | "tocha" | "mapa" | "globo" | "escudo" | "tigela" | "caduceu" | "clava" | "cajado" | "livro" | "trigo" | "compasso" | "lanca" | "balanca" | "chave" | "teia" | "moedas" | "nada";
type Traje = { pele?: string; cabelo?: string; estilo?: Cabelo; barba?: "curta" | "cheia" | "longa"; corBarba?: string; roupa: Roupa; cor: string; faixa?: string; cabeca?: Cabeca; objeto?: Objeto; asas?: boolean };

export const TRAJES: Record<string, Traje> = {
  zeus: { cabelo: "#c9c6c0", estilo: "longo", barba: "longa", roupa: "tronco", cor: "#efe7d4", faixa: "#c9a227", cabeca: "louros", objeto: "raio", pele: "#d59a72" },
  olimpo: { cabelo: "#d9a94a", estilo: "cacheado", roupa: "toga", cor: "#f4eedd", faixa: "#c9a227", cabeca: "louros" },
  socrates: { cabelo: "#d8d5cf", estilo: "calvo", barba: "longa", roupa: "toga", cor: "#8e2b25", cabeca: "nada", objeto: "lanterna" },
  prometeu: { cabelo: "#6b4226", estilo: "cacheado", barba: "cheia", roupa: "tronco", cor: "#efe7d4", objeto: "tocha", pele: "#c98a63" },
  odisseu: { cabelo: "#4a2f1d", estilo: "curto", barba: "curta", roupa: "armadura", cor: "#8a5a2b", faixa: "#d8b877", objeto: "mapa" },
  atlas: { cabelo: "#7a3f22", estilo: "cacheado", barba: "cheia", roupa: "tronco", cor: "#7a4a2a", objeto: "globo", pele: "#c07e55" },
  iris: { cabelo: "#2d1c14", estilo: "longo", roupa: "vestido", cor: "#e58fc0", faixa: "#8fd0e5", asas: true },
  investigador: { cabelo: "#3b2414", estilo: "curto", barba: "curta", roupa: "armadura", cor: "#9a6b34", faixa: "#b23a2a", objeto: "escudo" },
  falador: { cabelo: "#6b4226", estilo: "cacheado", roupa: "toga", cor: "#f4eedd", faixa: "#c9a227", cabeca: "louros", objeto: "lira" },
  obsidian: { cabelo: "#b9b4aa", estilo: "calvo", barba: "cheia", roupa: "avental", cor: "#8a6a45", objeto: "teia" },
  semideus: { cabelo: "#5a3a20", estilo: "curto", roupa: "armadura", cor: "#7d6238", cabeca: "capacete", objeto: "lanca" },
  hestia: { cabelo: "#8a3f1d", estilo: "coque", roupa: "vestido", cor: "#d9782a", faixa: "#f4c46a", objeto: "tigela" },
  hermes: { cabelo: "#8a5a2b", estilo: "cacheado", roupa: "toga", cor: "#f4eedd", faixa: "#a4702f", cabeca: "chapeu", objeto: "caduceu" },
  hercules: { cabelo: "#2d1c14", estilo: "cacheado", barba: "cheia", roupa: "pele", cor: "#c79a52", objeto: "clava", pele: "#b97a52" },
  cura: { cabelo: "#b8b0a4", estilo: "cacheado", barba: "cheia", roupa: "toga", cor: "#f4eedd", faixa: "#c9a227", objeto: "cajado" },
  mnemosine: { cabelo: "#2d1c14", estilo: "coque", roupa: "vestido", cor: "#6d3b8a", faixa: "#c9a227", cabeca: "coroa", objeto: "livro" },
  demeter: { cabelo: "#a8692f", estilo: "longo", roupa: "vestido", cor: "#e3b75a", faixa: "#f4e2a0", cabeca: "flores", objeto: "trigo" },
  arquimedes: { cabelo: "#cfcac0", estilo: "calvo", barba: "cheia", roupa: "toga", cor: "#efe7d4", objeto: "compasso" },
  argos: { cabelo: "#5a3a20", estilo: "longo", barba: "cheia", roupa: "armadura", cor: "#8a5a2b", faixa: "#6b4a2a", objeto: "lanca" },
  nemesis: { cabelo: "#a8692f", estilo: "longo", roupa: "vestido", cor: "#f4f1ea", faixa: "#d8b877", objeto: "balanca", asas: true },
  caronte: { cabelo: "#d8d5cf", estilo: "curto", barba: "longa", roupa: "manto", cor: "#3d4f66", cabeca: "capuz", objeto: "moedas", pele: "#c9b49a" },
  talos: { cabelo: "#6b4a1a", estilo: "curto", barba: "cheia", roupa: "tronco", cor: "#7d5a22", faixa: "#caa04a", cabeca: "capacete", objeto: "clava", pele: "#b0813a" },
  jano: { cabelo: "#5a3a20", estilo: "curto", barba: "curta", roupa: "manto", cor: "#a8521a", faixa: "#f4e2c0", cabeca: "coroa", objeto: "chave" },
};

const Obj: React.FC<{ o: Objeto; t: number; on: boolean }> = ({ o, t, on }) => {
  const brilha = on ? 0.55 + 0.45 * Math.abs(Math.sin(t / 4)) : 0.25;
  const s = { stroke: L, strokeWidth: 3.5, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };
  switch (o) {
    case "raio": return <g><circle r={34} fill="#ffe66b" opacity={on ? brilha * 0.5 : 0} /><path d="M6,-48 L-14,2 H2 L-10,44 L20,-10 H4 L18,-48 Z" fill="#ffd93b" {...s} /></g>;
    case "lira": return <g {...s}><path d="M-22,-30 Q-30,18 0,22 Q30,18 22,-30" fill="none" stroke="#c9a227" strokeWidth={8} /><path d="M-22,-22 H22" fill="none" />{[-9, 0, 9].map((x) => <path key={x} d={`M${x + (on ? Math.sin(t / 1.5 + x) * 1.5 : 0)},-22 L${x},18`} stroke="#8a6a1d" strokeWidth={1.8} />)}</g>;
    case "lanterna": return <g {...s}><circle r={30} fill="#ffcf5a" opacity={brilha * 0.55} /><path d="M0,-30 V-14" fill="none" /><rect x={-13} y={-14} width={26} height={32} rx={5} fill="#c9a227" /><rect x={-7} y={-7} width={14} height={18} fill="#fff0b0" /></g>;
    case "tocha": return <g {...s}><rect x={-6} y={-12} width={12} height={52} rx={4} fill="#7a4a22" /><path d={`M-15,-14 Q${-20 + (on ? Math.sin(t / 2) * 8 : 0)},-46 ${on ? Math.sin(t / 3) * 6 : 0},${on ? -66 - Math.sin(t / 2.5) * 6 : -54} Q20,-44 15,-14 Z`} fill="#ff8a1f" /><path d="M-7,-16 Q-8,-34 0,-42 Q9,-32 7,-16 Z" fill="#ffd93b" /></g>;
    case "mapa": return <g {...s}><path d="M-28,-22 L-9,-14 L9,-22 L28,-14 V24 L9,16 L-9,24 L-28,16 Z" fill="#eed9a6" /><path d="M-18,6 q10,-20 18,-4 t16,-6" fill="none" stroke="#8e2b25" strokeDasharray="5 5" /></g>;
    case "tigela": return <g {...s}><path d="M-10,-4 Q-14,-30 0,-40 Q16,-26 10,-4 Z" fill="#ff8a1f" transform={on ? `scale(1 ${1 + Math.sin(t / 2) * 0.2})` : undefined} /><path d="M-24,-4 H24 Q20,18 0,18 Q-20,18 -24,-4 Z" fill="#a4702f" /></g>;
    case "caduceu": return <g {...s}><path d="M0,-44 V40" stroke="#c9a227" strokeWidth={7} fill="none" /><path d="M0,28 q-18,-10 0,-22 q18,-12 0,-24 q-14,-8 0,-18 M0,28 q18,-10 0,-22 q-18,-12 0,-24" fill="none" stroke="#3f7d4a" strokeWidth={4} /><path d="M0,-40 q-30,-16 -34,4 q18,-4 34,4 q16,-8 34,-4 q-4,-20 -34,-4" fill="#fff" /></g>;
    case "clava": return <path d="M-6,34 L-8,-4 Q-24,-24 -16,-46 Q0,-62 16,-46 Q24,-24 8,-4 L6,34 Z" fill="#8a5a2b" {...s} />;
    case "cajado": return <g {...s}><path d="M0,-50 V56" stroke="#7a4a22" strokeWidth={8} fill="none" /><path d="M2,34 q-20,-8 -2,-20 q20,-12 0,-24 q-18,-12 2,-22 q14,-6 14,4" fill="none" stroke="#4f8a3f" strokeWidth={5} /></g>;
    case "livro": return <g {...s}><path d="M-28,-16 Q-12,-26 0,-14 Q12,-26 28,-16 V18 Q12,8 0,20 Q-12,8 -28,18 Z" fill="#f4e7c5" /><path d="M0,-14 V20" fill="none" />{on && [0, 1, 2].map((k) => <rect key={k} x={-24 + k * 18} y={-34 - ((t + k * 9) % 30)} width={12} height={15} fill="#cdb4e8" transform={`rotate(${Math.sin(t / 5 + k) * 20} ${-18 + k * 18} -40)`} />)}</g>;
    case "trigo": return <g {...s}>{[-12, 0, 12].map((x) => <g key={x} transform={`rotate(${x + (on ? Math.sin(t / 5) * 6 : 0)})`}><path d="M0,34 V-30" stroke="#a07c1f" fill="none" />{[-34, -24, -14].map((y) => <ellipse key={y} cx={0} cy={y} rx={6} ry={9} fill="#e6bd3c" strokeWidth={2} />)}</g>)}</g>;
    case "compasso": return <g {...s} fill="none"><g transform={on ? `rotate(${(t * 4) % 360} -2 -28)` : undefined}><path d="M-2,-28 L-18,30 M-2,-28 L14,30" stroke="#8a6a1d" strokeWidth={6} /></g><circle cx={-2} cy={-28} r={7} fill="#c9a227" /></g>;
    case "lanca": return <g {...s}><path d="M0,-92 V80" stroke="#7a4a22" strokeWidth={6} fill="none" /><path d="M-9,-92 L0,-118 L9,-92 Z" fill="#cbd2da" /></g>;
    case "balanca": return <g {...s} fill="none"><path d="M0,-34 V26" stroke="#c9a227" strokeWidth={5} /><g transform={`rotate(${on ? Math.sin(t / 5) * 14 : 0} 0 -30)`}><path d="M-32,-30 H32" stroke="#c9a227" strokeWidth={5} />{[-32, 32].map((x) => <g key={x}><path d={`M${x},-30 l-11,22 M${x},-30 l11,22`} strokeWidth={2} /><path d={`M${x - 13},-8 q13,13 26,0 Z`} fill="#e58fc0" /></g>)}</g></g>;
    case "chave": return <g {...s} fill="none" stroke="#c9a227" strokeWidth={8} transform={on ? `rotate(${Math.sin(t / 4) * 40})` : undefined}><circle cy={-20} r={13} /><path d="M0,-7 V38 M0,22 H14 M0,36 H12" /></g>;
    case "teia": return <g stroke="#e6bd3c" strokeWidth={2.4} fill="none" opacity={on ? 1 : 0.6}>{[[-30, -30], [26, -36], [34, 8], [-8, 30], [-36, 12]].map(([x, y], k, a) => <g key={k}><path d={`M0,0 L${x},${y} L${a[(k + 1) % 5][0]},${a[(k + 1) % 5][1]}`} /><circle cx={x} cy={y} r={on ? 5 + Math.abs(Math.sin(t / 4 + k)) * 4 : 5} fill="#ffd93b" /></g>)}</g>;
    case "moedas": return <g {...s}>{[[0, 4], [14, -2], [6, -12]].map(([x, y], k) => <circle key={k} cx={x} cy={y - (on ? Math.abs(Math.sin(t / 4 + k)) * 8 : 0)} r={9} fill="#ffd93b" />)}</g>;
    case "globo": return <g {...s} fill="none"><circle r={52} fill="#c9962f" />{[0, 60, 120].map((a) => <ellipse key={a} rx={52} ry={18} transform={`rotate(${a + (on ? t * 2 : 0)})`} stroke="#6b4a10" strokeWidth={4} />)}<circle r={60} stroke="#e6bd3c" strokeWidth={6} /></g>;
    case "escudo": return <g {...s}><circle r={36} fill="#c08a3e" /><circle r={24} fill="#dcae62" /><circle r={8} fill="#f4dca0" />{on && <path d="M-22,-10 Q-8,-24 6,-22" stroke="#fff" strokeWidth={5} fill="none" />}</g>;
    default: return null;
  }
};

export const Personagem: React.FC<{ id: string; t: number; on: boolean; erro?: boolean; fala?: boolean }> = ({ id, t, on, erro, fala }) => {
  const r = TRAJES[id];
  if (!r) return null;
  const pele = r.pele || "#e2ab80", cab = r.cabelo || "#4a2f1d", barba = r.corBarba || cab, o = r.objeto || "nada", globo = o === "globo";
  const T = on ? t : 0, pula = on ? Math.abs(Math.sin(T / 5)) * 6 : 0, braco = on ? -26 + Math.sin(T / 5) * 14 : 0;
  const s = { stroke: L, strokeWidth: 4, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };
  const membro = (d: string, cor: string, w: number) => <g fill="none" strokeLinecap="round" strokeLinejoin="round"><path d={d} stroke={L} strokeWidth={w + 7} /><path d={d} stroke={cor} strokeWidth={w} /></g>;
  const longo = r.roupa === "vestido" || r.roupa === "toga" || r.roupa === "manto";
  const mao: [number, number] = globo ? [40, -205] : [62, -92 + braco], maoE: [number, number] = globo ? [-40, -205] : [-52, -74];
  return (
    <g transform={`translate(0 ${-pula})`}>
      {r.asas && [-1, 1].map((d) => <path key={d} transform={`scale(${d} 1) rotate(${on ? Math.sin(T / 4) * 9 : 0} 14 -130)`} d="M14,-134 Q58,-214 108,-186 Q92,-172 100,-158 Q82,-150 86,-134 Q66,-132 66,-116 Q40,-108 16,-108 Z" fill="#f7f5f0" {...s} />)}
      {globo && <g transform={`translate(0 -268)`}><Obj o="globo" t={T} on={on} /></g>}
      {r.estilo === "longo" && <path d="M-36,-190 Q-52,-130 -34,-118 H34 Q52,-130 36,-190 Z" fill={cab} {...s} />}
      {[-18, 18].map((x) => <g key={x}>{membro(`M${x},-62 L${x},-8`, pele, 14)}<path d={`M${x - 13},-2 q0,-11 13,-11 q14,0 14,11 Z`} fill="#6b3a1a" {...s} /></g>)}
      {membro(`M-28,-128 Q-50,-104 ${maoE[0]},${maoE[1]}`, r.roupa === "manto" ? r.cor : pele, 13)}
      {r.roupa === "tronco" ? <>
        <path d="M-34,-140 Q0,-152 34,-140 L28,-78 H-28 Z" fill={pele} {...s} />
        <path d="M-20,-122 q20,12 40,0 M0,-112 V-86" fill="none" stroke={L} strokeWidth={2} opacity={0.45} />
        <path d="M-30,-84 H30 L40,-26 Q0,-14 -40,-26 Z" fill={r.cor} {...s} />
        <path d="M-32,-142 L-14,-146 L26,-84 L6,-80 Z" fill={r.cor} {...s} />
      </> : <path d={`M-32,-142 Q0,-154 32,-142 L${longo ? 46 : 36},${longo ? -14 : -40} Q0,${longo ? -2 : -30} ${longo ? -46 : -36},${longo ? -14 : -40} Z`} fill={r.roupa === "pele" ? pele : r.cor} {...s} />}
      {longo && [-18, 0, 18].map((x) => <path key={x} d={`M${x * 0.6},-78 L${x},-20`} stroke={L} strokeWidth={2} opacity={0.35} />)}
      {r.roupa === "vestido" || r.roupa === "toga" ? <><path d="M-31,-90 Q0,-80 31,-90" fill="none" stroke={r.faixa || "#c9a227"} strokeWidth={8} /><path d="M-26,-143 L24,-92" fill="none" stroke={r.faixa || "#c9a227"} strokeWidth={6} opacity={0.85} /></> : null}
      {r.roupa === "armadura" && <><path d="M-30,-138 Q0,-148 30,-138 L24,-90 H-24 Z" fill="#c08a3e" {...s} /><path d="M0,-134 V-94 M-18,-116 q18,10 36,0" fill="none" stroke={L} strokeWidth={2.5} />{[-24, -8, 8, 24].map((x) => <rect key={x} x={x - 7} y={-90} width={14} height={36} rx={3} fill={r.faixa || "#8a5a2b"} {...s} strokeWidth={3} />)}</>}
      {r.roupa === "pele" && <><path d="M-34,-142 L8,-150 L34,-106 L30,-56 L16,-68 L6,-48 L-8,-66 L-30,-52 Z" fill={r.cor} {...s} /><path d="M-34,-142 q-12,26 2,44 l14,-10" fill={r.cor} {...s} /></>}
      {r.roupa === "avental" && <path d="M-20,-128 H20 L28,-44 H-28 Z" fill="#5a3a20" {...s} />}
      <g transform={on ? `rotate(${Math.sin(T / 9) * 5} 0 -148)` : undefined}>
        <circle cx={0} cy={-184} r={37} fill={pele} {...s} />
        {r.estilo === "calvo" ? [-1, 1].map((d) => <path key={d} d={`M${d * 36},-192 q${d * 14},14 ${d * 2},30 q${d * -8},-8 ${d * -6},-22 Z`} fill={cab} {...s} strokeWidth={3} />)
          : <path d="M-38,-182 Q-42,-228 0,-226 Q42,-228 38,-182 Q30,-206 8,-206 Q-10,-192 -30,-200 Q-36,-194 -38,-182 Z" fill={cab} {...s} />}
        {r.estilo === "cacheado" && [-34, -22, -8, 8, 22, 34].map((x, k) => <circle key={x} cx={x} cy={-206 - (k > 0 && k < 5 ? 14 : 0)} r={11} fill={cab} {...s} strokeWidth={3} />)}
        {r.estilo === "coque" && <circle cx={0} cy={-230} r={17} fill={cab} {...s} />}
        {[-13, 13].map((x) => <g key={x}>
          <ellipse cx={x} cy={-186} rx={6} ry={erro ? 8 : 6} fill="#fff" {...s} strokeWidth={2} /><circle cx={x} cy={-185} r={3.2} fill={L} />
          <path d={`M${x - 8},${erro ? -200 + (x > 0 ? 5 : -1) : -197} L${x + 8},${erro ? -200 + (x > 0 ? -1 : 5) : -197}`} stroke={L} strokeWidth={3.5} fill="none" />
        </g>)}
        <path d="M0,-183 l-4,12 h7" fill="none" stroke={L} strokeWidth={2.5} />
        {r.barba && <path d={r.barba === "longa" ? "M-33,-176 Q-42,-120 0,-108 Q42,-120 33,-176 Q16,-160 0,-164 Q-16,-160 -33,-176 Z" : r.barba === "cheia" ? "M-34,-178 Q-36,-138 0,-134 Q36,-138 34,-178 Q16,-160 0,-164 Q-16,-160 -34,-178 Z" : "M-30,-170 Q-24,-146 0,-145 Q24,-146 30,-170 Q14,-158 0,-160 Q-14,-158 -30,-170 Z"} fill={barba} {...s} strokeWidth={3} />}
        {fala && on && Math.sin(T / 2) > 0 ? <ellipse cx={0} cy={-160} rx={7} ry={7} fill="#7a1f1f" {...s} strokeWidth={2} /> : <path d={erro ? "M-10,-157 q10,-9 20,0" : "M-10,-162 q10,8 20,0"} fill="none" stroke={L} strokeWidth={3} />}
        {r.cabeca === "louros" && [-1, 1].map((d) => [0, 1, 2, 3].map((k) => <ellipse key={`${d}${k}`} cx={d * (36 - k * 9)} cy={-200 - k * 9} rx={11} ry={5} fill="#d8b23a" transform={`rotate(${d * (-55 + k * 14)} ${d * (36 - k * 9)} ${-200 - k * 9})`} {...s} strokeWidth={2} />))}
        {r.cabeca === "coroa" && <path d="M-28,-212 L-30,-240 L-14,-226 L0,-248 L14,-226 L30,-240 L28,-212 Q0,-222 -28,-212 Z" fill="#d8b23a" {...s} />}
        {r.cabeca === "capacete" && <><path d="M-42,-190 Q-44,-236 0,-236 Q44,-236 42,-190 L28,-200 H-28 Z" fill="#c08a3e" {...s} /><path d="M-6,-232 Q-4,-268 34,-256 Q18,-248 14,-232 Z" fill="#b23a2a" {...s} /></>}
        {r.cabeca === "capuz" && <path d="M-46,-150 Q-60,-244 0,-244 Q60,-244 46,-150 L34,-164 Q42,-214 0,-214 Q-42,-214 -34,-164 Z" fill={r.cor} {...s} />}
        {r.cabeca === "chapeu" && <><path d="M-42,-206 Q0,-250 42,-206 Q0,-216 -42,-206 Z" fill="#b08d57" {...s} />{[-1, 1].map((d) => <path key={d} d={`M${d * 36},-212 q${d * 30},-26 ${d * 26},2 q${d * -10},-4 ${d * -18},6 Z`} fill="#fff" {...s} strokeWidth={3} />)}</>}
        {r.cabeca === "flores" && [-30, -15, 0, 15, 30].map((x, k) => <circle key={x} cx={x} cy={-212 - (k === 2 ? 10 : k % 2 ? 7 : 0)} r={8} fill={k % 2 ? "#e6bd3c" : "#d4453a"} {...s} strokeWidth={2.5} />)}
      </g>
      {membro(globo ? `M28,-132 Q62,-160 ${mao[0]},${mao[1]}` : `M28,-130 Q58,-106 ${mao[0]},${mao[1]}`, r.roupa === "manto" ? r.cor : pele, 13)}
      {!globo && <g transform={`translate(${mao[0] + 4} ${mao[1] - (o === "lanterna" ? -22 : 4)})`}><Obj o={o} t={T} on={on} /></g>}
      <circle cx={mao[0]} cy={mao[1]} r={8.5} fill={pele} {...s} strokeWidth={3} />
      <circle cx={maoE[0]} cy={maoE[1]} r={8.5} fill={pele} {...s} strokeWidth={3} />
    </g>
  );
};

/** Quíron, o centauro da imagem do Gateway. */
export const Centauro: React.FC<{ t: number; on: boolean }> = ({ t, on }) => {
  const T = on ? t : 0, s = { stroke: L, strokeWidth: 4, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };
  return (
    <g transform={`translate(0 ${on ? -Math.abs(Math.sin(T / 5)) * 6 : 0})`}>
      <path d={`M-58,-92 q-44,${on ? Math.sin(T / 4) * 16 : 0} -38,54`} fill="none" stroke="#4a2f1d" strokeWidth={15} />
      {[-48, -26, 14, 38].map((x, k) => <g key={x}><path d={`M${x},-66 L${x + (on && k === 3 ? Math.sin(T / 3) * 14 : 0)},-6`} stroke={L} strokeWidth={19} fill="none" /><path d={`M${x},-66 L${x + (on && k === 3 ? Math.sin(T / 3) * 14 : 0)},-6`} stroke="#8a5a2b" strokeWidth={12} fill="none" /></g>)}
      <ellipse cx={-10} cy={-84} rx={58} ry={30} fill="#8a5a2b" {...s} />
      <g transform="translate(34 -20) scale(.82)"><path d="M-30,-140 Q0,-152 30,-140 L22,-76 H-22 Z" fill="#c98a63" {...s} /><path d="M-30,-142 L-12,-146 L22,-82 L4,-78 Z" fill="#efe7d4" {...s} />
        <circle cy={-180} r={34} fill="#c98a63" {...s} /><path d="M-36,-180 Q-40,-222 0,-220 Q40,-222 36,-180 Q20,-204 -36,-180 Z" fill="#6b4226" {...s} />
        <path d="M-30,-170 Q-30,-132 0,-130 Q30,-132 30,-170 Q0,-154 -30,-170 Z" fill="#6b4226" {...s} />{[-12, 12].map((x) => <circle key={x} cx={x} cy={-184} r={4} fill={L} />)}
        <path d="M58,-214 V-20" stroke="#7a4a22" strokeWidth={8} fill="none" /><path d="M24,-130 Q52,-100 58,-116" stroke="#c98a63" strokeWidth={14} fill="none" /></g>
    </g>
  );
};

/** Pégaso: o cavalo alado da imagem das Pílulas. */
export const Pegaso: React.FC<{ t: number; on: boolean }> = ({ t, on }) => {
  const T = on ? t : 0, s = { stroke: L, strokeWidth: 4, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };
  return (
    <g transform={`translate(0 ${on ? -16 - Math.sin(T / 5) * 14 : 0})`}>
      <path d="M-52,-96 q-50,0 -44,56 q22,-6 28,-30" fill="#e9e6df" {...s} />
      {[-40, -20, 18, 40].map((x) => <path key={x} d={`M${x},-70 L${x + (on ? Math.sin(T / 3 + x) * 14 : 0)},-4`} stroke="#d9d5cc" strokeWidth={13} fill="none" strokeLinecap="round" />)}
      <ellipse cy={-86} rx={60} ry={32} fill="#f7f5f0" {...s} />
      <path d="M28,-102 L58,-178 L84,-172 L106,-140 L92,-126 L70,-144 L56,-78 Z" fill="#f7f5f0" {...s} /><path d="M58,-178 l4,-24 l14,26" fill="#f7f5f0" {...s} />
      <path d="M58,-180 Q34,-150 32,-102" fill="none" stroke="#cbb98a" strokeWidth={13} strokeLinecap="round" /><circle cx={76} cy={-160} r={5} fill={L} />
      <path transform={`rotate(${on ? Math.sin(T / 4) * 26 : 0} -4 -100)`} d="M-4,-100 Q-44,-210 -112,-206 Q-92,-186 -100,-170 Q-78,-166 -80,-148 Q-58,-148 -54,-130 Q-34,-112 20,-94 Z" fill="#fff" {...s} />
    </g>
  );
};

/** A égide (escudo de Medusa com raios roxos) e o portão de ferro do Tártaro, como nas imagens. */
export const EgideEscudo: React.FC<{ t: number; on: boolean }> = ({ t, on }) => (
  <g stroke={L} strokeWidth={5} strokeLinejoin="round">
    {on && [0, 1, 2, 3, 4].map((k) => <path key={k} transform={`rotate(${k * 72 + t * 3} 0 -100)`} d="M0,-190 l12,-18 l-6,-4 l14,-24" fill="none" stroke="#b98cff" strokeWidth={6} />)}
    <circle cy={-100} r={90} fill="#b9872f" /><circle cy={-100} r={68} fill="#d8ab55" /><circle cy={-100} r={38} fill="#8a6420" />
    {[-60, -30, 0, 30, 60].map((a) => <path key={a} transform={`rotate(${a} 0 -100)`} d={`M0,-134 q${-14 + (on ? Math.sin(t / 3 + a) * 8 : 0)},-12 0,-24 q12,-8 4,-18`} fill="none" stroke="#5a7d2a" strokeWidth={7} />)}
    {[-13, 13].map((x) => <circle key={x} cx={x} cy={-104} r={7} fill={on ? "#c9a2ff" : "#f4dca0"} />)}<path d="M-16,-82 q16,14 32,0" fill="none" />
  </g>
);
export const Portao: React.FC<{ t: number; on: boolean }> = ({ t, on }) => (
  <g strokeLinecap="round">
    {Array.from({ length: 7 }, (_, k) => <path key={k} d={`M${k * 14 - 8},${-6} Q${k * 14 - 14},-30 ${k * 14 - 6},${-42 - (on ? Math.abs(Math.sin(t / 3 + k)) * 34 : (k % 3) * 7)} Q${k * 14 + 6},-26 ${k * 14 + 4},-6 Z`} transform="translate(-36 0)" fill={k % 2 ? "#ff7a1f" : "#ffbf3a"} opacity={on ? 1 : 0.55} />)}
    {[-48, -24, 0, 24, 48].map((x) => <g key={x}><path d={`M${x},-4 V-150`} stroke="#14100f" strokeWidth={11} /><path d={`M${x - 8},-150 L${x},-176 L${x + 8},-150 Z`} fill="#14100f" /></g>)}
    <path d="M-54,-128 H54 M-54,-52 H54" stroke="#14100f" strokeWidth={10} />
    <path d={`M-48,-116 Q0,${-62 + (on ? Math.sin(t / 4) * 14 : 0)} 48,-116`} fill="none" stroke="#8d8d96" strokeWidth={7} strokeDasharray="10 7" />
  </g>
);
