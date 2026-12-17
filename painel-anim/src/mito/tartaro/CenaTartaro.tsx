import React, { useMemo, useRef } from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, SANS } from "../Palco";
import { camera, enquadra, entre, fase, Foco, freia, Legenda, Selo, suave, tremor, type Camera } from "../cinema";
import { Heroi, type Traje } from "../oficios/Heroi";
import { dirige, haQuanto, ROTEIRO_VAZIO, type Roteiro } from "../oficios/logs";
import { Chamas, curto, L, Papiro, Rotulo, semente } from "../oficios/pecas";
import { armaDe, type ArmaDoArsenal } from "../prometeu/dados";
import { NaMao } from "../prometeu/Lutadores";
import { calado, milhar, planta, quemErrou, type Abismo, type Banido, type Cela, type Lugar } from "./dados";
import { Alma, Briareu, Furia, Morador } from "./Moradores";

// O Tártaro: um abismo de dois andares visto por Hades. A câmera desce até a cela do erro da vez, o erro cai em chamas,
// o morador reage e o selo mostra o tamanho do estrago. Erro novo no log fura a fila e vira a próxima visita.

export const DUR = 420;
const CAI = 48, BATE = 86, PENA = 196, SELO = 214, SAI = 384;
const HADES: Traje = { manto: "#6d28d9", cabelo: "#64748b", barba: true, pele: "#dbe4f0", cabeca: "raios", tunica: "#334155" };
const TOM = { solto: ["#9a3412", "#3f0d12"], preso: ["#4c4468", "#221d38"], pedra: ["#59616e", "#2b303a"] } as const;
const Bidente: React.FC<{ f: number; aceso: number }> = ({ f, aceso }) => <g {...L}><path d="M-4,120 V-60 H4 V120 Z" fill="#475569" /><path d="M-26,-128 V-84 Q-26,-58 0,-58 Q26,-58 26,-84 V-128 L16,-104 V-86 Q16,-70 0,-70 Q-16,-70 -16,-86 V-104 Z" fill="#94a3b8" />{aceso > 0 ? <g transform="translate(0 -84)" opacity={aceso}><Chamas f={f} s={0.7} /></g> : null}</g>;

/** Jaula pendurada com a arma do modelo banido. */
const Jaula: React.FC<{ b: Banido; x: number; f: number; k: number; arma: ArmaDoArsenal | undefined }> = ({ b, x, f, k, arma }) => (
  <g transform={`translate(${x} -130) rotate(${Math.sin(f / 26 + k) * 5} 0 -150)`} {...L}>
    <path d="M0,-260 V-66" stroke={LINHA} strokeWidth={11} /><path d="M0,-260 V-66" stroke="#94a3b8" strokeWidth={5} strokeDasharray="9 6" /><path d="M-48,-30 Q0,-96 48,-30 V50 H-48 Z" fill="#1a0c14" fillOpacity={0.75} />
    <g transform={`translate(0 30) rotate(${20 + Math.sin(f / 9 + k) * 4}) scale(0.66)`}><NaMao a={arma?.arma ?? armaDe("")} f={f} puxa={0} /></g>
    {[-32, -11, 11, 32].map((q) => <path key={q} d={`M${q},${-58 + Math.abs(q) * 0.5} V50`} stroke="#64748b" strokeWidth={6} />)}<path d="M-52,-28 H52 M-54,52 H54" stroke="#64748b" strokeWidth={9} strokeLinecap="round" /><Rotulo x={0} y={76} texto={curto(b.modelo, 18)} tam={17} cor="#b91c1c" claro />
  </g>
);

const Abrigo: React.FC<{ q: Lugar; f: number; a: number; foco: boolean; letra: number }> = ({ q, f, a, foco, letra }) => {
  const { c, w } = q, [luz, breu] = TOM[c.estado], m = w / 2 - 12, parado = c.estado === "pedra", cor = c.estado === "solto" ? "#f97316" : c.estado === "preso" ? "#a5b4fc" : "#cbd5e1", id = `tar-c-${c.tipo}`;
  const s = (c.grave === 3 ? 1.12 : 1) * (0.94 + c.bando * 0.02), texto = `${c.erro} · ${milhar(c.vezes)}x`, t2 = Math.min(15 * letra, (w - 40) / (texto.length * 0.56));
  return (
    <g transform={`translate(${q.x} ${q.y})`}>
      <defs><radialGradient id={id} cx="0.5" cy="0.75" r="0.8"><stop offset="0" stopColor={luz} /><stop offset="1" stopColor={breu} /></radialGradient></defs>
      <path d={`M${-m},2 V-200 Q${-m},-290 0,-298 Q${m},-290 ${m},-200 V2 Z`} fill={`url(#${id})`} {...L} strokeWidth={5} />
      <clipPath id={`${id}-k`}><rect x={-w / 2 + 14} y={-330} width={w - 28} height={336} /></clipPath><g clipPath={`url(#${id}-k)`}>
      {c.estado === "solto" ? Array.from({ length: 9 }, (_, j) => { const z = ((f * (0.6 + semente(j) * 0.6) + j * 33) % 130) / 130; return <circle key={j} cx={(semente(j + c.vezes) - 0.5) * (w - 60) + Math.sin(z * 7 + j) * 8} cy={-z * 250} r={3.4 * (1 - z) + 1} fill="#fdba74" opacity={Math.sin(z * Math.PI)} />; }) : null}
      <g style={parado ? { filter: "grayscale(1) brightness(1.05)" } : c.estado === "preso" ? { filter: "saturate(0.6) brightness(0.86)" } : undefined}><g transform={`scale(${s})`}><Morador tipo={c.tipo} f={parado ? 40 : c.estado === "preso" ? Math.floor(f / 3) : f} v={c.bando} a={parado ? 0 : c.estado === "preso" ? 0 : 0.15 + a * 0.85} /></g></g>
      {c.estado === "preso" ? <Briareu f={f} w={w - 24} puxa={foco ? a : 0} /> : null}
      {parado ? <path d="M-60,-30 l14,-22 l-8,-20 M52,-90 l-12,-20 l10,-16 M10,-40 l10,-16" stroke="#1f2937" strokeWidth={3.5} fill="none" opacity={0.65} /> : null}
      {c.praga ? [0, 1].map((j) => <g key={j} transform={`translate(${Math.sin(f / 26 + j * 3.1) * (w / 2 - 70)} ${-262 + Math.cos(f / 19 + j) * 10})`}><Furia f={f} qual={j} s={0.46} vira={Math.cos(f / 26 + j * 3.1) > 0 ? 1 : -1} /></g>) : null}
      </g>
      {[-1, 1].map((d) => <g key={d} transform={`translate(${d * (w / 2)} 0)`} {...L}><rect x={-15} y={-300} width={30} height={304} fill="#3a1c26" /><path d="M-15,-230 h30 M-15,-150 h30 M-15,-70 h30" stroke="#000" strokeOpacity={0.4} strokeWidth={3} />{c.estado === "solto" ? <g transform={`translate(${-d * 22} -196)`}><path d="M-7,22 L-4,0 H4 L7,22 Z" fill="#7a4a20" /><Chamas f={f} s={0.5} k={d} /></g> : null}</g>)}
      <g transform="translate(0 10)"><rect x={-Math.min(w / 2 - 18, 60 + 74 * letra)} y={0} width={2 * Math.min(w / 2 - 18, 60 + 74 * letra)} height={47 * letra ** 0.8} rx={7} fill="#1c0b12" stroke={cor} strokeWidth={4} /><text y={22 * letra} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={21 * letra} fill={cor}>{c.nome}</text><text y={22 * letra + t2 * 1.12} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={t2} fill="#fff7ed">{texto}</text></g>
    </g>
  );
};

/** Portão de bronze nas pontas de cada andar (no mito, o Tártaro é cercado de bronze). */
const Portao: React.FC<{ x: number; y: number; f: number }> = ({ x, y, f }) => (
  <g transform={`translate(${x} ${y})`} {...L} strokeWidth={5}>
    <path d="M-190,2 V-240 Q0,-380 190,-240 V2 Z" fill="#3a1c26" /><path d="M-140,2 V-212 Q0,-312 140,-212 V2 Z" fill="#8a5a2b" /><path d="M0,-262 V2" />
    {[-1, 1].flatMap((d) => [0, 1, 2].map((k) => <g key={`${d}${k}`}><rect x={d * 70 - 46} y={-196 + k * 66} width={92} height={52} rx={4} fill="#6f431d" strokeWidth={3.5} /><circle cx={d * 70} cy={-170 + k * 66} r={9} fill="#d4a017" strokeWidth={3} /></g>))}
    <g transform="translate(0 -236)"><path d="M-30,6 C-38,-40 38,-40 30,6 L18,14 V28 H-18 V14 Z" fill="#e7e0cf" strokeWidth={4} />{[-12, 12].map((q) => <g key={q}><circle cx={q} cy={-4} r={8} fill={LINHA} stroke="none" /><circle cx={q} cy={-4} r={3 + Math.sin(f / 8)} fill="#f97316" stroke="none" /></g>)}<path d="M-8,16 V27 M0,16 V27 M8,16 V27" strokeWidth={3} /></g>
  </g>
);

type Memoria = { r: Roteiro; id: string; de: Camera | null; ate: Camera | null };
export const CenaTartaro: React.FC<{ ab: Abismo; armas: ArmaDoArsenal[]; agora?: number }> = ({ ab, armas, agora = Date.now() / 1000 }) => {
  const f = useCurrentFrame(), { lugares, larg } = useMemo(() => planta(ab.celas), [ab.celas]), vazio = ab.celas.length === 0;
  const mem = useRef<Memoria>({ r: ROTEIRO_VAZIO(), id: "", de: null, ate: null });
  mem.current.r = dirige(mem.current.r, ab.eventos, f, DUR);
  const { e, em, novo } = mem.current.r, t = e ? f - em : f;
  const um = new Set(lugares.map((q) => q.y)).size === 1, zG = Math.min(um ? 0.78 : 0.4, 950 / (um ? lugares.reduce((s, q) => s + q.w, 420) : larg + 40)), geral: Camera = { x: larg / 2 - 16 / zG, y: um ? lugares[0].y - 100 / zG : 338, z: zG };
  const lug = e ? lugares.find((q) => q.c.tipo === e.tipo) : undefined, c: Cela | null = lug?.c ?? null, iB = e?.tipo === "banido" ? ab.banidos.findIndex((b) => b.modelo === e.alvo) : -1;
  const xB = (k: number) => larg / 2 + (k - (ab.banidos.length - 1) / 2) * 190, cheia = !lug && iB < 0;
  const z = lug ? (c!.grave === 3 ? 0.94 : 1.1) : 1.2, alvo: Camera = lug ? { x: lug.x, y: lug.y - 90 / z, z } : iB >= 0 ? { x: xB(iB), y: -132, z } : geral;
  const chave = `${e?.id}@${em}`;
  if (mem.current.id !== chave) { mem.current.de = mem.current.ate; mem.current.ate = alvo; mem.current.id = chave; }
  const de = mem.current.de ?? geral, longe = Math.hypot(de.x - alvo.x, de.y - alvo.y) > 420, meio = { x: (de.x + alvo.x) / 2, y: (de.y + alvo.y) / 2, z: Math.max(zG, Math.min(de.z, alvo.z) * (longe ? 0.62 : 0.9)) };
  const passeio: Camera[] = [{ x: larg * 0.3, y: 560, z: 0.62 }, { x: larg * 0.72, y: 560, z: 0.62 }];
  const cam = camera(t, cheia && !vazio ? [{ t: 0, ...de }, { t: 44, ...geral }, { t: 170, ...geral }, ...(um ? [] : [{ t: 235, ...passeio[0] }, { t: 350, ...passeio[1] }]), { t: DUR, ...geral }]
    : [{ t: 0, ...de }, { t: 22, ...(cheia ? alvo : meio) }, { t: CAI, ...alvo }, { t: BATE, ...alvo }, { t: SAI, ...alvo, z: alvo.z * (cheia ? 1 : 1.05) }, { t: DUR, ...alvo }]);
  const solto = c?.estado === "solto", cai = solto ? fase(t, CAI, BATE) : 0, b = solto ? t - BATE : -1, sacode = solto ? tremor(t, BATE, 9, 16) : { x: 0, y: 0 };
  const forca = !lug ? 0.2 : solto ? (b < 0 ? 0.1 : 1 - 0.55 * fase(b, 40, 130)) : fase(t, 60, 90) * (1 - fase(t, 300, 340));
  const meiaX = 700 / cam.z, meiaY = 330 / cam.z, ve = (x: number, y: number) => Math.abs(x - cam.x) < meiaX + 250 && Math.abs(y - 130 - cam.y) < meiaY + 170, letra = Math.min(1.75, Math.max(1, 0.72 / cam.z));
  const soltos = ab.celas.filter((x) => x.estado === "solto").length, segunda = t >= PENA;
  const frase = vazio ? "O Tártaro está vazio: nenhum erro guardado." : !e ? "" : !segunda ? e.fato : c && !solto ? `${e.acao.split(". ")[0].replace(/\.?$/, ".")} ${calado(c)}` : c ? `${e.acao}${c.em24h > 1 ? ` São ${c.em24h} erros diferentes nas últimas 24 horas.` : ""}` : e.acao;
  const quem = !e || vazio ? "HADES" : c ? (segunda ? c.nome.toUpperCase() : e.quando ? `${novo ? "ACABOU DE CAIR" : c.erro.toUpperCase()} · ${haQuanto(e.quando, agora)}` : c.erro.toUpperCase()) : iB >= 0 ? `MODELO BANIDO · ${haQuanto(e.quando, agora)}` : "HADES";
  const cor = !c ? "#7e22ce" : solto ? "#dc2626" : c.estado === "preso" ? "#6366f1" : "#64748b", selo = c ? (solto ? `${milhar(c.vezes)} ${c.vezes === 1 ? "VEZ" : "VEZES"}` : c.estado === "preso" ? "ACORRENTADO" : "VIROU PEDRA") : iB >= 0 ? "BANIDO" : "";
  const fala = t % PENA < 74 ? 0.15 + 0.6 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1)) : 0, bate = suave(fase(t, SELO - 16, SELO)) * (1 - suave(fase(t, SELO + 10, SELO + 40)));
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <defs><linearGradient id="tar-ceu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#12060f" /><stop offset="0.6" stopColor="#3b0d17" /><stop offset="1" stopColor="#8f2410" /></linearGradient><clipPath id="tar-tela"><rect x={-20} y={-20} width={1320} height={346} /></clipPath></defs>
      <rect width={1280} height={400} fill="url(#tar-ceu)" />
      <g clipPath="url(#tar-tela)"><g transform={`translate(${sacode.x} ${sacode.y})`}>
        {/* paredes do abismo ao longe, com almas caindo */}
        <g transform={enquadra(cam, 0.3)}>{Array.from({ length: 16 }, (_, k) => <path key={k} d={`M${-420 + k * 160},-420 l${38 + semente(k) * 40},${250 + semente(k + 9) * 230} l${46 + semente(k + 4) * 30},${-240 - semente(k + 9) * 230} Z`} fill="#1d0a16" opacity={0.8} />)}{Array.from({ length: 6 }, (_, k) => <g key={k} opacity={0.35}><Alma x={60 + k * 230} y={-260 + ((f * (0.7 + semente(k) * 0.5) + k * 170) % 1000)} f={f} k={k} s={0.7} /></g>)}</g>
        <g transform={enquadra(cam)}>
          <rect x={-2400} y={300} width={larg + 4800} height={92} fill="#2a121b" {...L} strokeWidth={5} /><rect x={-2400} y={690} width={larg + 4800} height={96} fill="#2a121b" {...L} strokeWidth={5} />
          {Array.from({ length: Math.ceil(larg / 170) + 8 }, (_, k) => { const x = -640 + k * 170; return ve(x, 480) ? <path key={k} d={`M${x},392 l${14 + semente(k) * 16},${26 + semente(k + 3) * 34} l${18 + semente(k + 5) * 14},${-26 - semente(k + 3) * 34} Z`} fill="#2a121b" {...L} /> : null; })}
          {/* Flegetonte, o rio de fogo */}
          <path d={`M-2400,1700 V792 ${Array.from({ length: Math.ceil((larg + 4800) / 120) }, (_, k) => `q30,${Math.sin(f / 12 + k) * 12 - 8} 60,0 q30,${8 - Math.sin(f / 12 + k) * 12} 60,0`).join(" ")} V1700 Z`} fill="#f97316" {...L} strokeWidth={5} />
          {[300, 690].flatMap((y) => { const l = lugares.filter((q) => q.y === y); return l.length ? [[l[0].x - l[0].w / 2 - 205, y], [l[l.length - 1].x + l[l.length - 1].w / 2 + 205, y]] : []; }).filter(([x, y]) => ve(x, y)).map(([x, y]) => <Portao key={`${x}${y}`} x={x} y={y} f={f} />)}
          {ve(larg / 2, 0) || cam.y < 120 ? ab.banidos.map((x, k) => <Jaula key={x.modelo} b={x} x={xB(k)} f={f} k={k} arma={armas.find((w) => w.modelo === x.modelo)} />) : null}
          {lugares.filter((q) => ve(q.x, q.y)).map((q) => <Abrigo key={q.c.tipo} q={q} f={f} foco={q === lug} a={q === lug ? forca : 0.1} letra={letra} />)}
          {lug && cai > 0 && cai < 1 ? (() => { const p = { x: entre(lug.x + 190, lug.x + 8, cai), y: entre(lug.y - 350, lug.y - 96, cai * cai) }; return <g transform={`translate(${p.x} ${p.y})`}><g transform="translate(0 26) rotate(30)"><Chamas f={f} s={2.5} /></g><Papiro s={1.3} giro={-16 + cai * 30} texto={curto(quemErrou(e!.agente), 14)} /></g>; })() : null}
          {lug && b >= 0 && b < 26 ? <g transform={`translate(${lug.x + 8} ${lug.y - 92})`}><circle r={20 + freia(b / 26) * 120} fill="none" stroke="#fde68a" strokeWidth={14 * (1 - b / 26)} />{Array.from({ length: 14 }, (_, j) => <circle key={j} cx={Math.cos(j * 0.45) * freia(b / 26) * (90 + semente(j) * 70)} cy={Math.sin(j * 0.45) * freia(b / 26) * 90 + (b * b) / 12} r={9 * (1 - b / 26)} fill={j % 2 ? "#f97316" : "#fde047"} {...L} strokeWidth={2} />)}</g> : null}
        </g>
      </g></g>
      <Foco id="tar-foco" p={{ x: 770, y: 170 }} raio={lug ? 640 : 1000} forca={lug ? 0.75 * fase(t, 20, CAI) : 0.2} />
      <defs><linearGradient id="tar-lado"><stop offset="0" stopColor="#0b0409" stopOpacity={0.94} /><stop offset="0.6" stopColor="#0b0409" stopOpacity={0.72} /><stop offset="1" stopColor="#0b0409" stopOpacity={0} /></linearGradient></defs><rect width={400} height={326} fill="url(#tar-lado)" />
      <clipPath id="tar-had"><rect x={-60} y={-80} width={720} height={406} /></clipPath>
      <g clipPath="url(#tar-had)"><g transform="translate(132 404) scale(1.1)"><Heroi f={f} tr={HADES} a={{ mao: { x: entre(98, 128, bate), y: entre(-132, -176, bate) + Math.sin(f / 13) * 3 }, maoE: { x: -72, y: -92 }, testa: solto ? -0.8 : -0.3, boca: fala, inclina: bate * 5, olhar: 1 }} naMao={<Bidente f={f} aceso={Math.max(bate, solto ? 0.6 : 0)} />} /></g><path d="M-10,340 V304 l40,-9 l52,7 l60,-9 l70,8 l58,-5 l24,44 Z" fill="#2a121b" {...L} /></g>
      {selo ? <Selo texto={selo} cor={solto ? "#b91c1c" : c ? (c.estado === "preso" ? "#4f46e5" : "#57534e") : "#b91c1c"} t={t - SELO} x={1106} y={64} tam={17} giro={-7} /> : null}
      {novo && c && t > BATE && t < PENA ? <Rotulo x={770} y={30} texto="ERRO NOVO NO LOG" cor="#dc2626" tam={17} claro /> : null}
      <Legenda quem={quem} cor={cor} texto={frase} t={segunda ? t - PENA : t - 8} />
      <g transform="translate(14 12)"><rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} /><text x={12} y={17} fontFamily={SANS} fontWeight={900} letterSpacing={1} fontSize={14} fill={LINHA}>TÁRTARO</text><text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{vazio ? "sem erros guardados" : `${soltos} à solta · ${milhar(ab.vezes)} erros`}</text></g>
    </svg>
  );
};
