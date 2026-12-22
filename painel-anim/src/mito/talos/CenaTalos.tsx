import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, MARMORE, MARMORE_SOMBRA, OURO, PX, SANS, useDesde } from "../Palco";
import { Legenda, Selo, entre, estala, fase, freia, suave, tremor, type Pt } from "../cinema";
import { gb, type CenaTalosDados, type Navio } from "./dados";

// 🗿 Talos, o gigante de bronze que dava voltas em Creta e atirava pedras nos navios que chegavam. Aqui Creta guarda o
// Mac mini; a maré é o swap (a corda vermelha é o limite do freio); os navios do horizonte são os programas que ocupam
// memória; a veia de icor muda de cor com a pressão. Quando a regra freou a fila, ele reencena: planta o pé e atira.

export type PropsTalos = { t: CenaTalosDados; inicio?: number };
export const EP = 300;                                    // quadros de cada fala
const ILHA: Pt = { x: 610, y: 262 }, TIRO: Pt = { x: 420, y: 306 }, ALVO: Pt = { x: 890, y: 296 };
const SOLTA = 96, CAI = 124;
const BRONZE = "#b8702e", CLARO = "#e8a85a", ESCURO = "#7a4318";
const ICOR = ["#ffe27a", "#ff9d2e", "#ff4b3a"], CEU = [["#1b2a5e", "#e8925a"], ["#2a2350", "#d9622f"], ["#190b1c", "#8f1d1d"]], MAR = [["#1f6f9c", "#0d3557"], ["#2a5f86", "#0f2c48"], ["#3b3550", "#160f26"]];

const onda = (y: number, f: number, amp: number, passo: number, vel: number) => {
  let d = `M-40,${y}`;
  for (let x = -40; x <= 1320; x += 20) d += ` L${x},${(y + Math.sin(x / passo + f / vel) * amp + Math.sin(x / (passo * 0.43) - f / (vel * 1.4)) * amp * 0.4).toFixed(1)}`;
  return d + " L1320,400 L-40,400 Z";
};

type Corpo = { f: number; andar: number; brilho: string; mao: Pt; maoE: Pt; inclina: number; pedra: boolean; bravo: boolean };
/** Corpo de bronze: pés em (0,0), ~230 de altura, olhando para a direita. */
const Gigante: React.FC<Corpo> = ({ f, andar, brilho, mao, maoE, inclina, pedra, bravo }) => {
  const s = Math.sin(f / 9) * andar, pulso = 0.65 + 0.35 * Math.sin(f / 7);
  const perna = (x: number, k: number, atras: boolean) => {
    const pe = { x: x + k * 30, y: -Math.max(0, k) * 12 }, jo = { x: x + k * 20 + 8, y: -46 - Math.max(0, k) * 8 };
    return (
      <g strokeLinecap="round" strokeLinejoin="round" fill="none">
        <path d={`M${x},-92 L${jo.x},${jo.y} L${pe.x},${pe.y - 8}`} stroke={LINHA} strokeWidth={33} />
        <path d={`M${x},-92 L${jo.x},${jo.y} L${pe.x},${pe.y - 8}`} stroke={atras ? ESCURO : BRONZE} strokeWidth={26} />
        <circle cx={jo.x} cy={jo.y} r={10} fill={CLARO} stroke={LINHA} strokeWidth={3} />
        <path d={`M${pe.x - 17},${pe.y} h38 q2,-15 -14,-16 h-24 Z`} fill={ESCURO} stroke={LINHA} strokeWidth={3.5} />
      </g>
    );
  };
  const braco = (o: Pt, m: Pt, atras: boolean) => {
    const c = { x: (o.x + m.x) / 2 + (atras ? -10 : 12), y: (o.y + m.y) / 2 + 12 };
    return (
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d={`M${o.x},${o.y} L${c.x},${c.y} L${m.x},${m.y}`} stroke={LINHA} strokeWidth={28} />
        <path d={`M${o.x},${o.y} L${c.x},${c.y} L${m.x},${m.y}`} stroke={atras ? ESCURO : BRONZE} strokeWidth={21} />
        {atras ? null : <path d={`M${o.x},${o.y} L${c.x},${c.y} L${m.x},${m.y}`} stroke={brilho} strokeWidth={4} opacity={pulso} />}
        <circle cx={o.x} cy={o.y} r={19} fill={CLARO} stroke={LINHA} strokeWidth={3.5} />
        <circle cx={m.x} cy={m.y} r={13} fill={BRONZE} stroke={LINHA} strokeWidth={3.5} />
      </g>
    );
  };
  return (
    <g>
      {perna(-15, -s, true)}
      <g transform={`rotate(${inclina} 0 -92)`}>
        {braco({ x: -34, y: -160 }, maoE, true)}
        {/* tronco em placas rebitadas */}
        <path d="M-45,-170 Q0,-190 45,-170 L34,-88 Q0,-76 -34,-88 Z" fill={BRONZE} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d="M12,-181 Q36,-178 45,-170 L34,-88 Q24,-83 14,-82 Z" fill={ESCURO} opacity={0.55} />
        <path d="M-36,-166 Q-14,-176 4,-176" stroke="#ffe0ac" strokeWidth={5} fill="none" strokeLinecap="round" opacity={0.75} />
        <path d="M-38,-134 Q0,-122 39,-134 M-35,-108 Q0,-97 36,-108" stroke={LINHA} strokeWidth={2.5} fill="none" opacity={0.7} />
        {[[-33, -146], [33, -146], [-30, -119], [30, -119], [-27, -96], [27, -96]].map(([x, y], k) => <circle key={k} cx={x} cy={y} r={2.8} fill={CLARO} stroke={LINHA} strokeWidth={1.2} />)}
        <path d="M-35,-94 L35,-94 L42,-60 L22,-68 L12,-54 L0,-68 L-12,-54 L-22,-68 L-42,-60 Z" fill={ESCURO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        {/* a veia única de icor: corre do pescoço ao calcanhar */}
        <path d="M0,-178 L0,-152 L-13,-140 L8,-122 L-4,-98" fill="none" stroke={brilho} strokeWidth={12} opacity={0.28 * pulso} strokeLinejoin="round" />
        <path d="M0,-178 L0,-152 L-13,-140 L8,-122 L-4,-98" fill="none" stroke={brilho} strokeWidth={5} strokeLinejoin="round" strokeLinecap="round" opacity={0.55} />
        <path d="M0,-178 L0,-152 L-13,-140 L8,-122 L-4,-98" fill="none" stroke="#fff" strokeWidth={3} strokeDasharray="9 19" strokeDashoffset={-f * 1.3} strokeLinejoin="round" opacity={0.9} />
        {/* cabeça com elmo coríntio */}
        <g transform="translate(3 -203)">
          <path d="M-9,-22 Q-34,-58 -52,-10 Q-46,14 -31,20 Q-37,-8 -14,-18 Z" fill="#a3282b" stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
          <path d="M-25,20 Q-31,-29 0,-31 Q30,-29 28,3 L27,25 L12,29 L10,8 L3,8 L1,29 L-19,28 Z" fill={BRONZE} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
          <path d="M-18,-8 Q-15,-24 2,-25" stroke="#ffe0ac" strokeWidth={4.5} fill="none" strokeLinecap="round" opacity={0.8} />
          <path d={bravo ? "M-6,-7 L25,1 L24,9 L-4,6 Z" : "M-7,-4 Q10,-10 26,-3 L25,8 Q10,4 -5,8 Z"} fill={LINHA} />
          <ellipse cx={4} cy={2} rx={4.5} ry={f % 130 < 5 ? 0.6 : 3.4} fill={brilho} /><ellipse cx={19} cy={2} rx={4} ry={f % 130 < 5 ? 0.6 : 3.4} fill={brilho} />
          <circle cx={11} cy={2} r={19} fill={brilho} opacity={0.14 * pulso} />
        </g>
      </g>
      {perna(17, s, false)}
      <g transform={`rotate(${inclina} 0 -92)`}>
        {pedra ? <Pedra x={mao.x + 4} y={mao.y - 24} g={0} /> : null}
        {braco({ x: 36, y: -160 }, mao, false)}
      </g>
    </g>
  );
};
const Pedra: React.FC<Pt & { g: number }> = ({ x, y, g }) => (
  <g transform={`translate(${x} ${y}) rotate(${g})`}>
    <path d="M-25,5 L-17,-19 L6,-25 L25,-10 L22,14 L2,24 L-18,19 Z" fill="#7d7468" stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
    <path d="M-15,-13 L4,-19 L15,-8 L-4,-2 Z" fill="#b3a895" />
  </g>
);

const Vela: React.FC<{ n: Navio; x: number; y: number; s: number; f: number; vira?: number; cor?: string }> = ({ n, x, y, s, f, vira = 1, cor = "#f4e3c0" }) => (
  <g transform={`translate(${x} ${y + Math.sin(f / 22 + x) * 2.5}) rotate(${Math.sin(f / 27 + x) * 2.5}) scale(${s})`}>
    <g transform={`scale(${vira} 1)`}>
      <line x1={0} y1={0} x2={0} y2={-86} stroke={LINHA} strokeWidth={5} />
      <path d="M-46,-6 Q-54,-24 -62,-28 L-52,2 Q0,18 48,2 L60,-20 Q48,-8 44,-6 Z" fill="#6b3a1a" stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
      {[-26, -8, 10, 28].map((k) => <line key={k} x1={k} y1={2} x2={k - 9 + Math.sin(f / 9) * 6} y2={18} stroke="#4a260f" strokeWidth={3} />)}
    </g>
    <path d={`M-40,-80 L40,-80 Q${50 + Math.sin(f / 14) * 4},-50 38,-20 Q0,-10 -38,-20 Q${-30 + Math.sin(f / 14) * 4},-50 -40,-80 Z`} fill={cor} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
    <text y={-50} textAnchor="middle" fontFamily={SANS} fontSize={n.nome.length > 9 ? 11 : 14} fontWeight={800} fill="#4a1d0a">{n.nome}</text>
    {n.gb > 0 ? <text y={-31} textAnchor="middle" fontFamily={SANS} fontSize={15} fontWeight={800} fill="#a3282b">{gb(n.gb)}</text> : null}
  </g>
);

const Ilha: React.FC<{ f: number; brilho: string }> = ({ f, brilho }) => (
  <g transform={`translate(${ILHA.x} ${ILHA.y})`}>
    <path d="M-205,62 Q-196,4 -140,-8 L-104,-46 L-46,-58 L40,-60 L96,-44 L142,-6 Q196,8 208,62 Z" fill="#8a6b45" stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
    <path d="M-150,-2 L-104,-46 L-46,-58 L40,-60 L96,-44 L146,-2 Q90,-24 40,-16 Q-20,-30 -70,-12 Q-110,-18 -150,-2 Z" fill="#6f9a45" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
    <path d="M-92,14 l14,34 M-20,4 l-8,44 M66,10 l10,40 M128,18 l-6,28" stroke="#5e4527" strokeWidth={4} strokeLinecap="round" />
    {[-122, 124].map((x) => <g key={x} transform={`translate(${x} -20)`}><rect x={-4} y={-14} width={8} height={20} fill="#6b3a1a" stroke={LINHA} strokeWidth={2} /><ellipse cx={Math.sin(f / 30 + x) * 2} cy={-28} rx={15} ry={20} fill="#3f7a3a" stroke={LINHA} strokeWidth={3} /></g>)}
    {/* templo com o Mac mini no altar */}
    <g transform="translate(0 -56)">
      <rect x={-88} y={-8} width={176} height={12} fill={MARMORE} stroke={LINHA} strokeWidth={3} />
      {[-72, 72].map((x) => <g key={x}><rect x={x - 9} y={-74} width={18} height={66} fill={MARMORE} stroke={LINHA} strokeWidth={3} /><path d={`M${x - 2},-70 v58 M${x + 4},-70 v58`} stroke={MARMORE_SOMBRA} strokeWidth={2.5} /></g>)}
      <path d="M-94,-74 H94 L0,-112 Z" fill={MARMORE} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
      <circle cx={0} cy={-88} r={8} fill={OURO} stroke={LINHA} strokeWidth={2.5} />
      <ellipse cx={0} cy={-34} rx={56} ry={30} fill={brilho} opacity={0.16 + 0.08 * Math.sin(f / 12)} />
      <rect x={-30} y={-20} width={60} height={12} fill={MARMORE_SOMBRA} stroke={LINHA} strokeWidth={2.5} />
      <rect x={-38} y={-46} width={76} height={26} rx={8} fill="#dfe3e8" stroke={LINHA} strokeWidth={3.5} />
      <path d="M-31,-41 H31" stroke="#fff" strokeWidth={3} strokeLinecap="round" />
      <text y={-28} textAnchor="middle" fontFamily={PX} fontSize={6.5} fill="#334155">MAC MINI</text>
      <circle cx={31} cy={-27} r={2.6} fill={brilho} />
    </g>
  </g>
);

const Barra: React.FC<{ y: number; nome: string; v: number; max: number; cor: string; marca?: number }> = ({ y, nome, v, max, cor, marca }) => (
  <g transform={`translate(14 ${y})`}>
    <text x={0} y={10} fontFamily={SANS} fontSize={12.5} fontWeight={700} fill="#f8ead0">{nome}</text>
    <rect x={52} y={0} width={150} height={12} rx={6} fill="#000" fillOpacity={0.5} />
    <rect x={52} y={0} width={Math.max(6, 150 * Math.min(1, v / max))} height={12} rx={6} fill={cor} />
    {marca === undefined ? null : <line x1={52 + (150 * marca) / max} x2={52 + (150 * marca) / max} y1={-3} y2={15} stroke="#ff4b3a" strokeWidth={3} />}
    <text x={257} y={11} textAnchor="end" fontFamily={SANS} fontSize={13} fontWeight={800} fill="#fff">{gb(v)}</text>
  </g>
);

export const CenaTalos: React.FC<PropsTalos> = ({ t, inicio }) => {
  const f = useCurrentFrame(), d0 = useDesde(t.chave), desde = inicio == null ? d0 : Math.max(0, f - inicio);
  const ep = t.episodios[Math.floor(desde / EP) % t.episodios.length], q = desde % EP;
  const lanca = ep.tipo === "decisao" && (ep.acao === "frear" || ep.acao === "soltar_modelos"), para = ep.tipo === "decisao";
  const brilho = ICOR[t.perigo], [c0, c1] = CEU[t.perigo], [m0, m1] = MAR[t.perigo];

  // ronda em volta da ilha; quando há decisão, vem para a frente, planta o pé e age
  const a = f / 150, k = para ? suave(fase(q, 0, 40)) * (1 - suave(fase(q, 232, 292))) : 0;
  const px = entre(ILHA.x + Math.cos(a) * 345, TIRO.x, k), prof = entre(Math.sin(a), 0.95, k);
  const py = entre(276 + Math.sin(a) * 30, TIRO.y, k), esc = 0.72 + prof * 0.15;
  const lado = k > 0.35 ? 1 : Math.sin(a) > 0 ? -1 : 1, parado = k > 0.97;
  // braço: arma (54..88), solta (96), relaxa
  const arma = suave(fase(q, 44, 84)), golpe = freia(fase(q, 88, SOLTA + 4)), volta = suave(fase(q, 130, 170));
  let mao: Pt = { x: 48 - Math.sin(f / 9) * 14 * (1 - k), y: -98 }, maoE: Pt = { x: -48 + Math.sin(f / 9) * 14 * (1 - k), y: -98 }, inclina = 3;
  if (lanca && k > 0) {
    const alto = { x: entre(48, 4, arma), y: entre(-98, -256, arma) }, frente = { x: entre(alto.x, 96, golpe), y: entre(alto.y, -168, golpe) };
    mao = { x: entre(frente.x, 48, volta), y: entre(frente.y, -98, volta) };
    maoE = { x: entre(-48, -66, arma * (1 - volta)), y: entre(-98, -128, arma * (1 - volta)) };
    inclina = entre(entre(3, -11, arma), 12, golpe) * (1 - volta) + 3 * volta;
  } else if (para && k > 0) mao = { x: entre(48, 40, arma), y: entre(-98, -214, arma * (1 - suave(fase(q, 200, 230)))) };   // olha o horizonte
  const treme = lanca ? tremor(q, CAI, 7, 16) : { x: 0, y: 0 };
  const corpo = (
    <g transform={`translate(${px} ${py}) scale(${esc * lado} ${esc})`}>
      <Gigante f={f} andar={parado ? 0 : 1 - k * 0.5} brilho={brilho} mao={mao} maoE={maoE} inclina={inclina} pedra={lanca && q >= 50 && q < SOLTA} bravo={para || t.perigo === 2} />
    </g>
  );
  const espuma = <g fill="none" stroke="#e6f7ff" strokeLinecap="round">{[0, 1].map((j) => { const r = ((f + j * 24) % 48) / 48; return <ellipse key={j} cx={px} cy={py - 4} rx={(34 + r * 34) * esc} ry={(8 + r * 8) * esc} strokeWidth={3} opacity={0.75 * (1 - r)} />; })}</g>;

  // pedra no ar e navio da fila
  const v = fase(q, SOLTA, CAI), mx = TIRO.x + 108, my = TIRO.y - 178, pedra = { x: entre(mx, ALVO.x - 72, v), y: entre(my, ALVO.y, v) - Math.sin(v * Math.PI) * 74 };
  const nx = q < CAI ? entre(1370, ALVO.x + 30, suave(fase(q, 0, CAI))) : entre(ALVO.x + 30, 1400, suave(fase(q, CAI + 22, 270)));
  const agua = fase(q, CAI, CAI + 34);
  // maré: 0 GB embaixo, 8 GB cobrindo a base da ilha
  const nivelDe = (g: number) => entre(330, 278, Math.min(1, g / 8)), mare = nivelDe(t.swap), corda = nivelDe(t.limite), amp = 2 + t.perigo * 2;
  const seloTxt = ep.acao === "frear" ? "FILA FREADA" : ep.acao === "soltar_modelos" ? "MODELOS SOLTOS" : ep.acao === "nada" ? "NADA A SOLTAR" : "NOVO LIMITE";

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%" style={{ display: "block" }}>
      <defs>
        <linearGradient id="tal-ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={c0} /><stop offset="1" stopColor={c1} /></linearGradient>
        <linearGradient id="tal-mar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={m0} /><stop offset="1" stopColor={m1} /></linearGradient>
        <radialGradient id="tal-sol"><stop offset="0" stopColor="#fff2c2" /><stop offset="0.35" stopColor="#ffd07a" stopOpacity={0.75} /><stop offset="1" stopColor="#ffb14a" stopOpacity={0} /></radialGradient>
      </defs>
      <rect width={1280} height={400} fill={c0} />
      <g transform={`translate(${treme.x} ${treme.y})`}>
        <rect x={-20} y={-20} width={1320} height={230} fill="url(#tal-ceu)" />
        {Array.from({ length: 22 }, (_, j) => <circle key={j} cx={(j * 197) % 1280} cy={8 + ((j * 47) % 84)} r={j % 3 ? 1.3 : 2} fill="#fff" opacity={0.25 + 0.4 * Math.abs(Math.sin(f / 28 + j))} />)}
        {t.perigo < 2 ? <circle cx={330} cy={192} r={120} fill="url(#tal-sol)" /> : f % 170 < 5 ? <g><rect x={-20} y={-20} width={1320} height={230} fill="#fff" opacity={0.3} /><path d="M300,0 L276,66 L302,62 L268,150" fill="none" stroke="#fff" strokeWidth={5} /></g> : null}
        {[0, 1, 2, 3].map((j) => { const x = ((j * 370 + f * (0.18 + j * 0.05)) % 1540) - 130; return <g key={j} transform={`translate(${x} ${60 + (j * 41) % 70})`} fill={t.perigo === 2 ? "#3a2030" : "#f7c9a5"} opacity={0.38}><ellipse rx={76} ry={13} /><ellipse cx={-26} cy={-9} rx={34} ry={14} /><ellipse cx={24} cy={-12} rx={40} ry={16} /></g>; })}
        <path d={onda(196, f, 1.5 + t.perigo, 46, 26)} fill="url(#tal-mar)" />
        {/* horizonte: quem ocupa a memória */}
        {t.navios.map((n, j) => <Vela key={n.nome} n={n} x={[92, 226, 1034, 1176][j]} y={[214, 236, 236, 214][j]} s={0.72 + Math.min(0.42, n.gb * 0.07)} f={f} vira={j < 2 ? 1 : -1} />)}
        {prof < 0 ? <g>{corpo}{espuma}</g> : null}
        <Ilha f={f} brilho={brilho} />
        <path d={onda(mare, f, amp, 38, 15)} fill={m0} fillOpacity={0.8} /><path d={onda(mare, f, amp, 38, 15).split(" L1320,400")[0]} fill="none" stroke="#e6f7ff" strokeWidth={2.5} opacity={0.75} />
        {/* corda do limite, presa em dois mastros */}
        <g>
          <path d={`M392,${corda} H838`} stroke="#ff4b3a" strokeWidth={3.5} strokeDasharray="12 8" strokeDashoffset={-f / 3} />
          <g transform={`translate(838 ${corda})`}><rect x={0} y={-12} width={104} height={22} rx={6} fill="#7f1d1d" stroke={LINHA} strokeWidth={2.5} /><text x={52} y={4} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={800} fill="#fff">freio {gb(t.limite)}</text></g>
        </g>
        {lanca ? <Vela n={{ nome: "FILA DE IA", gb: 0 }} x={nx} y={ALVO.y + 6} s={1.02} f={f} vira={q < CAI + 20 ? -1 : 1} cor="#dcd3f7" /> : null}
        {prof >= 0 ? <g>{corpo}{espuma}</g> : null}
        {lanca && q >= SOLTA && q < CAI ? <Pedra x={pedra.x} y={pedra.y} g={q * 17} /> : null}
        {lanca && agua > 0 && agua < 1 ? Array.from({ length: 11 }, (_, j) => { const r = freia(agua), an = Math.PI * (1.08 + j * 0.084); return <circle key={j} cx={ALVO.x - 72 + Math.cos(an) * r * 92} cy={ALVO.y + Math.sin(an) * r * (70 + (j % 3) * 30) + agua * agua * 70} r={8 * (1 - agua) + 2} fill="#e6f7ff" stroke={LINHA} strokeWidth={1.2} />; }) : null}
      </g>

      {/* placa */}
      <g transform="translate(20 16)">
        <rect width={270} height={56} rx={10} fill="#fff7e6" stroke={LINHA} strokeWidth={3} /><rect width={10} height={56} rx={4} fill={BRONZE} stroke={LINHA} strokeWidth={3} />
        <text x={24} y={26} fontFamily={PX} fontSize={14} fill={LINHA}>TALOS</text><text x={24} y={45} fontFamily={SANS} fontSize={14} fill="#4b4453">Semideus do Mac mini</text>
        <text x={256} y={26} textAnchor="end" fontFamily={SANS} fontSize={14} fontWeight={800} fill={t.naMeta === t.medidas ? "#15803d" : "#b45309"}>{t.naMeta}/{t.medidas} na meta</text>
      </g>
      {/* memória ao vivo */}
      <g transform="translate(976 14)">
        <rect width={284} height={98} rx={12} fill="#1b1022" fillOpacity={0.88} stroke={CLARO} strokeWidth={2.5} />
        <Barra y={12} nome="Livre" v={t.livre} max={t.total} cor="#4ade80" />
        <Barra y={42} nome="Swap" v={t.swap} max={8.5} cor={brilho} marca={t.limite} />
        <Barra y={72} nome="Presa" v={t.presa} max={t.total} cor="#c084fc" />
      </g>
      {para ? <Selo texto={seloTxt} cor={ep.acao === "nada" ? "#475569" : "#a3282b"} t={q - (lanca ? CAI : 70)} x={640} y={52} tam={13} giro={-4} /> : null}
      {para && ep.ajudou !== null && ep.ajudou !== undefined ? <Selo texto={ep.ajudou ? "ALIVIOU" : "NÃO ALIVIOU"} cor={ep.ajudou ? "#15803d" : "#7c2d12"} t={q - 176} x={825} y={82} tam={10} giro={5} /> : null}
      {ep.tipo === "claude" && ep.risco ? <Selo texto={`RISCO ${ep.risco.toUpperCase()}`} cor={ep.risco === "baixo" ? "#15803d" : ep.risco === "alto" ? "#a3282b" : "#b45309"} t={q - 20} x={640} y={42} tam={12} giro={-4} /> : null}
      <g opacity={estala(fase(q, 0, 6)) > 0 ? 1 : 0.9}><Legenda quem={ep.quem} cor={ep.tipo === "claude" ? "#7c3aed" : ep.tipo === "medida" ? "#a3282b" : "#b45309"} texto={ep.texto} t={q + 8} x={24} largura={1230} /></g>
    </svg>
  );
};
