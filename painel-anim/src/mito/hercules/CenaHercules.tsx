import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, OURO, PX, SANS, useDesde } from "../Palco";
import { Legenda, Selo, entre, estala, fase, tremor } from "../cinema";
import { Heroi, type Atuacao, type Traje } from "../oficios/Heroi";
import { Morador } from "../tartaro/Moradores";
import { Chamas } from "../oficios/pecas";
import type { Fim, Luta, Monstro } from "./dados";

// 💪 Hércules, do Olimpo ao Tártaro. À esquerda o céu dos deuses, à direita o abismo; no meio ele luta, de pele de leão
// e clava, contra o monstro do erro que mais pesa (o mesmo morador da cela do Tártaro). Em cima, os 12 trabalhos:
// medalhões com os monstros; os vencidos viram troféus de ouro. Ao vivo a cena segue a etapa real do trabalho.

export type PropsHercules = { l: Luta; inicio?: number };
const CHAO = 318;
const XH = 400, XM = 930;
const TRAJE: Traje = { manto: "#b45309", cabelo: "#3b2416", barba: true, nu: true, pele: "#d9a074", tunica: "#fde68a" };
const FIM: Record<Fim, { cor: string; texto: string }> = {
  vencido: { cor: "#ca8a04", texto: "VENCIDO" }, aplicado: { cor: "#0f766e", texto: "FERIDO · 1 DIA" }, parcial: { cor: "#0f766e", texto: "FERIDO" },
  sem_efeito: { cor: "#7c2d12", texto: "ESCAPOU" }, revertido: { cor: "#7c3aed", texto: "DESFEITO" }, reprovado: { cor: "#b91c1c", texto: "BARRADO NAS TRAVAS" },
  sem_mudanca: { cor: "#475569", texto: "NÃO É CÓDIGO" }, esperando: { cor: "#b45309", texto: "ESPERANDO ARQUIVO" }, erro: { cor: "#7f1d1d", texto: "ERRO" },
};
const ETAPA = {
  testando_antes: "aquece: roda os testes antes de mexer, para saber o que já falhava",
  trabalhando: "luta: lê o código do Gateway, acha a causa e conserta, numa cópia separada",
  testando: "confere: roda a suíte inteira, nenhum teste que passava pode falhar",
  aplicando: "leva o conserto para o Gateway de verdade",
  reiniciando: "o Gateway reinicia com a fila parada",
};
const IOLAU: Traje = { manto: "#1d4ed8", cabelo: "#7c4a1e", tunica: "#bfdbfe", pele: "#e8b48a" };
/** Iolau, o sobrinho que ajudou Hércules contra a Hidra com uma tocha: é o Claude (N2) quando o N1 pede ajuda. */
const Iolau: React.FC<{ f: number; t: number }> = ({ f, t }) => {
  const k = fase(t, 0, 24);
  return (
    <g transform={`translate(${entre(-90, XH - 150, k)} ${CHAO})`} opacity={k}>
      <ellipse cx={0} cy={2} rx={44} ry={7} fill="#000" opacity={0.22} />
      <g transform="scale(0.6)"><Heroi f={f} tr={IOLAU} a={{ mao: { x: 70, y: -190 }, maoE: { x: -60, y: -96 }, testa: 0.3, boca: 0, inclina: 4, olhar: 1 }}
        naMao={<g><rect x={-4} y={-60} width={8} height={70} rx={3} fill="#8b5a2b" stroke={LINHA} strokeWidth={3} /><g transform="translate(0 -62)"><Chamas f={f} s={0.7} k={1} /></g></g>} /></g>
      <g transform="translate(0 -170)"><rect x={-60} y={-13} width={120} height={24} rx={8} fill="#fff7ed" stroke={LINHA} strokeWidth={2.4} />
        <text y={4} textAnchor="middle" fontFamily={PX} fontSize={7} fill="#9a3412">IOLAU · CLAUDE</text></g>
    </g>
  );
};
const mil = (n: number) => Math.round(n).toLocaleString("pt-BR");

// ---------------------------------------------------------------- cenário
const Mundo: React.FC<{ f: number }> = React.memo(({ f }) => (
  <g>
    <defs>
      <linearGradient id="her-ceu" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#8ecdf3" /><stop offset="0.38" stopColor="#f8e7b9" /><stop offset="0.62" stopColor="#8a2b12" /><stop offset="1" stopColor="#1c0505" />
      </linearGradient>
      <linearGradient id="her-chao" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#efe6d6" /><stop offset="0.45" stopColor="#d6c3a1" /><stop offset="0.6" stopColor="#4a1a0e" /><stop offset="1" stopColor="#210707" /></linearGradient>
    </defs>
    <rect x={0} y={0} width={1280} height={400} fill="url(#her-ceu)" />
    {/* Olimpo: nuvens e templo pequeno */}
    {[[70, 120, 1], [210, 170, 0.8], [130, 230, 0.7]].map(([x, y, s], k) => <g key={k} transform={`translate(${x + Math.sin(f / 60 + k) * 6} ${y}) scale(${s})`} opacity={0.9}><circle r={26} fill="#fff" /><circle cx={28} cy={6} r={20} fill="#fff" /><circle cx={-26} cy={8} r={18} fill="#fff" /></g>)}
    <g transform="translate(150 200)" stroke={LINHA} strokeWidth={2.5}>
      <polygon points="-60,-4 0,-40 60,-4" fill="#fbf6ea" />
      {[-44, -15, 15, 44].map((x) => <rect key={x} x={x - 6} y={-4} width={12} height={58} fill="#fbf6ea" />)}
      <rect x={-66} y={54} width={132} height={10} fill="#fbf6ea" />
    </g>
    {/* Tártaro: rachaduras de lava e brasas subindo */}
    {[[820, 300], [1010, 260], [1180, 310], [1100, 200]].map(([x, y], k) => <path key={k} d={`M${x},${y} l14,-22 l-6,-12 l18,-26`} fill="none" stroke="#f97316" strokeWidth={3} opacity={0.5 + 0.4 * Math.abs(Math.sin(f / 9 + k))} />)}
    {Array.from({ length: 14 }, (_, k) => { const t = ((f + k * 31) % 140) / 140; return <circle key={k} cx={800 + ((k * 97) % 470) + Math.sin(t * 6 + k) * 8} cy={CHAO - t * 260} r={2.2} fill="#fdba74" opacity={1 - t} />; })}
    <rect x={0} y={CHAO} width={1280} height={82} fill="url(#her-chao)" />
    <line x1={0} y1={CHAO} x2={1280} y2={CHAO} stroke={LINHA} strokeWidth={3} />
  </g>
));

/** Pele do leão de Nemeia: juba atrás da cabeça e a cabeça do leão por cima, como capuz. */
const Juba: React.FC<{ f: number }> = ({ f }) => (
  <g transform="translate(3 -206)">
    {Array.from({ length: 16 }, (_, k) => { const a = (k / 16) * Math.PI * 2, r = 50 + (k % 2) * 8 + Math.sin(f / 9 + k) * 1.5; return <circle key={k} cx={Math.cos(a) * r * 0.82} cy={Math.sin(a) * r * 0.72 - 4} r={17} fill={k % 2 ? "#b45309" : "#d97706"} stroke={LINHA} strokeWidth={2.4} />; })}
    <path d="M-48,40 Q-60,100 -46,150 L-30,150 Q-36,96 -26,40 Z" fill="#c2711b" stroke={LINHA} strokeWidth={2.6} />
  </g>
);
const Capuz: React.FC = () => (
  <g transform="translate(3 -238)">
    <path d="M-36,10 Q-38,-26 0,-30 Q38,-26 36,10 Q20,-2 0,-2 Q-20,-2 -36,10 Z" fill="#d97706" stroke={LINHA} strokeWidth={3} />
    {[-1, 1].map((d) => <g key={d}><circle cx={d * 26} cy={-22} r={8} fill="#d97706" stroke={LINHA} strokeWidth={2.4} /><circle cx={d * 26} cy={-22} r={3.5} fill="#7c2d12" /></g>)}
    {[-1, 1].map((d) => <ellipse key={d} cx={d * 12} cy={-12} rx={4} ry={3} fill={LINHA} />)}
    <path d="M-6,-4 L0,2 L6,-4 Z" fill={LINHA} />
  </g>
);
const Clava: React.FC = () => (
  <g transform="rotate(-8)">
    <path d="M-5,20 L-9,-80 Q0,-104 13,-82 L6,20 Z" fill="#8b5a2b" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
    {[[-4, -62], [5, -74], [-2, -40], [6, -50]].map(([x, y], k) => <circle key={k} cx={x} cy={y} r={3.2} fill="#5b3a1a" stroke={LINHA} strokeWidth={1.4} />)}
  </g>
);

const Medalhao: React.FC<{ m: Monstro; x: number; f: number; k: number }> = ({ m, x, f, k }) => {
  const venc = m.estado === "vencido", luta = m.estado === "lutando", id = `her-med-${k}`;
  return (
    <g transform={`translate(${x} 38)`}>
      <title>{`${m.nome} · ${m.erro} · ${m.quem} · ${mil(m.pontos)} pontos`}</title>
      <clipPath id={id}><circle r={19} /></clipPath>
      {luta ? <circle r={27} fill="#ef4444" opacity={0.35 + 0.3 * Math.abs(Math.sin(f / 6))} /> : null}
      <circle r={22} fill={venc ? OURO : luta ? "#7f1d1d" : "#2b1010"} stroke={LINHA} strokeWidth={3} />
      <g clipPath={`url(#${id})`}><circle r={19} fill={venc ? "#fef3c7" : "#3f1414"} />
        <g transform="translate(0 30) scale(0.17)" style={venc ? { filter: "grayscale(1) sepia(0.6) brightness(1.1)" } : undefined}><Morador tipo={m.tipo} f={venc ? 0 : f + k * 20} v={1} a={luta ? 0.8 : 0.1} /></g></g>
      {venc ? <g transform="translate(14 14)"><circle r={8} fill="#16a34a" stroke={LINHA} strokeWidth={2} /><path d="M-4,0 l3,3 l5,-6" fill="none" stroke="#fff" strokeWidth={2.4} strokeLinecap="round" /></g> : null}
      <text y={36} textAnchor="middle" fontFamily={PX} fontSize={6} fill={venc ? "#fde68a" : "#fff"} stroke={LINHA} strokeWidth={2} paintOrder="stroke">{String(k + 1)}</text>
    </g>
  );
};

// ---------------------------------------------------------------- a cena
export const CenaHercules: React.FC<PropsHercules> = ({ l, inicio }) => {
  const f = useCurrentFrame();
  const d0 = useDesde(l.chave + (l.etapa ?? "")), t = inicio == null ? d0 : Math.max(0, f - inicio);
  const vivo = l.modo === "ao_vivo", luta = vivo && l.etapa === "trabalhando";
  // golpe de clava a cada 46 quadros enquanto luta
  const g = luta ? (t % 46) / 46 : 0, bate = luta && t % 46 >= 30 && t % 46 < 34;
  const ergue = luta ? (g < 0.65 ? fase(g, 0, 0.65) : 1 - fase(g, 0.65, 0.74)) : vivo && l.etapa === "testando_antes" ? 0.5 + 0.5 * Math.sin(f / 14) : 0;
  const A: Atuacao = { mao: { x: entre(84, 30, ergue), y: entre(-120, -232, ergue) }, maoE: { x: 66, y: -110 }, testa: luta ? 0.9 : 0.2, boca: bate ? 0.6 : 0,
    inclina: luta ? entre(-2, 10, fase(g, 0.65, 0.74)) : 0, olhar: 1, feliz: l.fim === "vencido" && t > 50 };
  const golpe = luta ? Math.floor(t / 46) * 46 + 31 : -99;
  const tr = tremor(t, golpe, 9, 14);
  const m = l.alvo;
  const des = l.modo === "replay" && l.fim ? FIM[l.fim] : null;
  const pedra = m?.estado === "vencido" && (l.modo !== "replay" || t > 40);
  const filtro = pedra ? "grayscale(1) brightness(1.15)" : m?.estado === "ferido" && t > 40 ? "saturate(0.55) brightness(0.9)" : undefined;

  // legenda
  let quem = "HÉRCULES", cor = "#b45309", texto = "O Tártaro está vazio. Nenhum monstro para enfrentar. 🏆";
  const quemLuta = l.motor === "n2" ? "com a ajuda do Claude (N2)" : l.motor === "n1" ? "com o Kimi da NVIDIA" : "";
  if (l.motor === "n2") { quem = "HÉRCULES + CLAUDE"; }
  if (vivo && l.etapa && m) { texto = `${quemLuta ? quemLuta + ", " : ""}contra ${m.nome} (${m.erro}, de ${m.quem}): ${ETAPA[l.etapa]}. Há ${Math.floor(l.desde / 60)} min.`; }
  else if (l.modo === "replay" && m) {
    cor = des?.cor ?? cor;
    texto = (l.motor === "n2" ? "O Kimi pediu ajuda e o Claude entrou na luta. " : "") + (l.fim === "vencido" ? `${m.nome} vencido: a família de erro de ${m.quem} parou de acontecer. ${l.mudanca}`
      : l.fim === "aplicado" ? `Golpe dado em ${m.nome}: ${(l.mudanca || l.causa).replace(/[.\s]+$/, "")}. Em 1 dia o Tártaro diz se ele caiu.`
      : l.fim === "parcial" ? `${m.nome} ferido: o erro caiu, mas ainda acontece. ${l.mudanca}`
      : l.fim === "sem_mudanca" ? `${m.nome} não se vence no código: ${l.causa || "a causa está fora do Gateway"}.`
      : l.fim === "reprovado" ? `O conserto contra ${m.nome} foi barrado nas travas: ${l.erro}`
      : l.fim === "revertido" ? `O conserto contra ${m.nome} foi desfeito: ${l.erro || "o Tártaro piorou"}.`
      : l.fim === "esperando" ? `Conserto pronto contra ${m.nome}, esperando outra sessão largar o arquivo.`
      : l.fim === "sem_efeito" ? `${m.nome} escapou: o conserto não mudou o erro. Ele volta a tentar em 3 dias.`
      : `Deu erro na luta contra ${m.nome}: ${l.erro}`);
  } else if (m) { texto = `O Olimpo manda: próximo trabalho é ${m.nome} (${m.erro}, de ${m.quem})${m.motivo ? `. ${m.motivo}` : ""}. Trabalha o tempo todo, um por vez.`; }
  const l0 = useDesde(quem + texto), tLeg = inicio == null ? l0 : 999;
  const pct = l.perguntas ? Math.round((100 * l.elogios) / l.perguntas) : 0;

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%" style={{ display: "block" }}>
      <Mundo f={f} />
      {/* os 12 trabalhos */}
      <g>
        <rect x={262} y={8} width={1008} height={74} rx={14} fill="#120606" opacity={0.55} />
        <text x={276} y={34} fontFamily={PX} fontSize={8} fill="#fde68a">OS 12</text><text x={276} y={48} fontFamily={PX} fontSize={8} fill="#fde68a">TRABALHOS</text>
        <text x={276} y={68} fontFamily={PX} fontSize={6.5} fill="#86efac">{`${l.vencidos} VENCIDO${l.vencidos === 1 ? "" : "S"}`}</text>
        {Array.from({ length: 12 }, (_, k) => { const x = 410 + k * 76, mm = l.doze[k]; return mm ? <Medalhao key={k} m={mm} x={x} f={f} k={k} /> : <g key={k} transform={`translate(${x} 38)`}><circle r={22} fill="#fef3c7" stroke={LINHA} strokeWidth={3} opacity={0.5} /><text y={4} textAnchor="middle" fontFamily={PX} fontSize={9} fill={LINHA} opacity={0.5}>★</text></g>; })}
      </g>
      {/* placa */}
      <g transform="translate(16 12)">
        <rect x={0} y={0} width={236} height={50} rx={10} fill="#fffaf0" stroke={LINHA} strokeWidth={3} />
        <rect x={0} y={0} width={10} height={50} rx={4} fill="#b45309" stroke={LINHA} strokeWidth={3} />
        <text x={22} y={22} fontFamily={PX} fontSize={11} fill={LINHA}>HÉRCULES</text>
        <text x={22} y={40} fontFamily={SANS} fontSize={12} fill="#4b4453">Kimi (NVIDIA) · ajuda: Claude</text>
      </g>
      {/* placar: o que falta */}
      <g transform="translate(16 72)">
        <rect x={0} y={0} width={236} height={58} rx={10} fill="#1c0707" stroke={LINHA} strokeWidth={2.5} opacity={0.92} />
        <text x={12} y={22} fontFamily={SANS} fontSize={13} fontWeight={800} fill="#fca5a5">{`🌋 ${mil(l.abertos)} erros no Tártaro`}</text>
        <text x={12} y={44} fontFamily={SANS} fontSize={13} fontWeight={800} fill={pct >= 50 ? "#86efac" : "#fde68a"}>{`🗣️ Sócrates elogia ${pct}%`}</text>
      </g>

      {/* o monstro */}
      {m ? (
        <g transform={`translate(${XM + tr.x} ${CHAO + tr.y})`}>
          <ellipse cx={0} cy={2} rx={110} ry={12} fill="#000" opacity={0.35} />
          <g style={filtro ? { filter: filtro } : undefined}><g transform="scale(0.85)"><Morador tipo={m.tipo} f={pedra ? 0 : f} v={2} a={vivo ? (bate ? 1 : 0.6) : 0.2} /></g></g>
          <g transform="translate(0 -250)">
            <rect x={-110} y={-15} width={220} height={30} rx={9} fill={pedra ? "#fef3c7" : "#fee2e2"} stroke={LINHA} strokeWidth={2.6} />
            <text y={-1} textAnchor="middle" fontFamily={SANS} fontSize={14} fontWeight={900} fill={LINHA}>{m.nome}</text>
            <text y={11} textAnchor="middle" fontFamily={PX} fontSize={6} fill="#7f1d1d">{`${m.erro.toUpperCase()} · ${m.quem.toUpperCase()}`}</text>
          </g>
        </g>
      ) : null}
      {bate ? <g transform={`translate(${XM - 120} ${CHAO - 150})`}>{Array.from({ length: 9 }, (_, k) => { const a = (k / 9) * Math.PI * 2; return <line key={k} x1={Math.cos(a) * 14} y1={Math.sin(a) * 14} x2={Math.cos(a) * 44} y2={Math.sin(a) * 44} stroke={OURO} strokeWidth={5} strokeLinecap="round" />; })}<text textAnchor="middle" y={8} fontFamily={PX} fontSize={14} fill="#fff" stroke={LINHA} strokeWidth={3} paintOrder="stroke">POW</text></g> : null}

      {l.motor === "n2" ? <Iolau f={f} t={l.modo === "ao_vivo" ? t : t + 30} /> : null}
      {/* Hércules */}
      <g transform={`translate(${XH + (luta ? entre(0, 60, fase(g, 0.62, 0.74)) - entre(0, 60, fase(g, 0.8, 1)) : 0)} ${CHAO})`}>
        <ellipse cx={0} cy={2} rx={70} ry={10} fill="#000" opacity={0.25} />
        <g transform="scale(0.8)"><Heroi f={f} tr={TRAJE} a={A} atras={<Juba f={f} />} naMao={<Clava />} /><Capuz /></g>
      </g>

      {/* etapas que não são luta */}
      {vivo && l.etapa === "testando" ? <g transform={`translate(${XH + 120} 150)`}>{Array.from({ length: 10 }, (_, k) => { const k2 = fase((t % 120) - k * 8, 0, 10); return k2 > 0 ? <g key={k} transform={`translate(${(k % 5) * 30} ${Math.floor(k / 5) * 30}) scale(${estala(k2)})`}><circle r={11} fill="#16a34a" stroke={LINHA} strokeWidth={2} /><path d="M-5,0 l3,4 l6,-8" fill="none" stroke="#fff" strokeWidth={2.6} strokeLinecap="round" /></g> : null; })}</g> : null}
      {vivo && (l.etapa === "aplicando" || l.etapa === "reiniciando") ? <g transform={`translate(${(XH + XM) / 2} 160) rotate(${f * 6})`}><path d="M-26,0 A26,26 0 1,1 0,26" fill="none" stroke="#fff" strokeWidth={8} strokeLinecap="round" /><path d="M-26,0 A26,26 0 1,1 0,26" fill="none" stroke="#0f766e" strokeWidth={4.5} strokeLinecap="round" /></g> : null}
      {vivo ? <g transform="translate(1160 140)"><rect x={-84} y={-14} width={168} height={28} rx={9} fill="#7f1d1d" stroke={LINHA} strokeWidth={2.4} /><circle cx={-68} cy={0} r={5} fill="#fca5a5" opacity={0.5 + 0.5 * Math.abs(Math.sin(f / 6))} /><text x={6} y={4} textAnchor="middle" fontFamily={PX} fontSize={7.5} fill="#fff">{(l.etapa ?? "").replace("_", " ").toUpperCase()}</text></g> : null}
      {des && m ? <Selo texto={des.texto} cor={des.cor} t={t - 30} x={XM} y={150} tam={12} giro={-7} /> : null}

      <Legenda quem={quem} cor={cor} texto={texto} t={tLeg} x={40} largura={1200} />
    </svg>
  );
};
