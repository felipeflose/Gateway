import React, { useRef } from "react";
import { useCurrentFrame } from "remotion";
import { Cerbero } from "../../cerbero";
import { Deus } from "../Deus";
import { VISUAL } from "../CenaGuardiao";
import { LINHA, OURO, PX, SANS } from "../Palco";
import { SEV } from "../oficinas";
import type { Guardiao } from "../dados";
import { Alfinete, Barbante, camera, CarimboSvg, enquadra, entre, estala, fase, Foco, freia, Legenda, naTela, quebra, suave, tremor, type Pt, type Tomada } from "../cinema";
import { Detetive, Moscardo, type Atuacao } from "./Detetive";
import { verdadeDe, type Caso, type Desfecho, type Quadro, type Suspeito } from "./dados";

// O escritório do detetive Sócrates. Cada métrica fora da meta é um caso no quadro: ele examina a ficha com a lupa, a
// câmera segue o barbante até o suspeito (o guardião), ele pergunta, o suspeito responde com a ação real e o carimbo
// diz no que deu. A VERDADE se monta com as métricas ok; com todas, o caso fecha.

export type PropsSocrates = { g: Guardiao | null; quadro: Quadro };

// marcações de um caso, em quadros (30 por segundo). Pergunta e resposta têm tempo de leitura.
export const T = { ficha: 46, lupa0: 52, lupa1: 138, fio0: 142, fio1: 178, pergunta: 182, resposta: 286, carimbo: 396, parceiro: 408, recuo: 440, fim: 500 };

export const DESFECHO: Record<Desfecho, { cor: string; texto: string }> = {
  resolvido: { cor: "#16a34a", texto: "RESPONDIDA" },
  parceiro: { cor: "#dc2626", texto: "SEM SOLUÇÃO" },
  esteira: { cor: "#2563eb", texto: "NA ESTEIRA" },
  ajuste: { cor: "#d97706", texto: "EM AJUSTE" },
};

const GERAL = { x: 770, y: 165, z: 1 };
const FICHA = { w: 152, h: 52 };
const PALAVRA = "VERDADE";
const letra = (k: number): Pt => ({ x: 622 + k * 48, y: 44 + (k % 2) * 4 });
const posSuspeito = (k: number, n: number): Pt => ({ x: n <= 1 ? 780 : 396 + (k * 780) / (n - 1), y: 128 });
const posFicha = (k: number, n: number): Pt => {
  const linha1 = Math.ceil(n / 2), l = k < linha1 ? 0 : 1, i = l ? k - linha1 : k, na = l ? n - linha1 : linha1;
  return { x: 790 + (i - (na - 1) / 2) * 172 + (l ? 20 : -8), y: l ? 284 : 220 };
};
const giro = (k: number) => [-3, 2, -1.5, 3, -2.2][k % 5];

// ---------------------------------------------------------------- cenário
const Parede: React.FC<{ f: number }> = React.memo(({ f }) => (
  <g>
    <rect x={-200} y={-200} width={1700} height={800} fill="#1f3140" />
    {Array.from({ length: 22 }, (_, k) => <rect key={k} x={-180 + k * 76} y={-200} width={36} height={800} fill="#233949" />)}
    {/* janela: noite, chuva e o Partenon */}
    <g transform="translate(28 34)">
      <rect x={-9} y={-9} width={238} height={206} rx={4} fill="#3b2412" stroke={LINHA} strokeWidth={4} />
      <rect width={220} height={188} fill="#0f1b3d" />
      <g transform="translate(-118 0)"><circle cx={168} cy={58} r={22} fill="#fef3c7" /><circle cx={160} cy={53} r={4} fill="#eadfae" /><circle cx={174} cy={66} r={5} fill="#eadfae" /></g>
      <path d="M0,148 Q60,112 112,120 Q170,112 220,150 L220,188 L0,188 Z" fill="#0a1128" />
      <g fill="#33477c"><polygon points="62,92 110,72 158,92" /><rect x={62} y={93} width={96} height={6} />{[0, 1, 2, 3, 4, 5].map((k) => <rect key={k} x={66 + k * 16} y={100} width={8} height={22} />)}<rect x={58} y={122} width={104} height={5} /></g>
      {Array.from({ length: 26 }, (_, k) => {
        const y = ((k * 53 + f * 7) % 210) - 20, x = (k * 41) % 216;
        return <line key={k} x1={x} y1={Math.max(0, y)} x2={x - 3} y2={Math.min(188, Math.max(0, y + 16))} stroke="#93c5fd" strokeWidth={1.4} opacity={0.5} />;
      })}
      {f % 420 < 5 || (f % 420 > 9 && f % 420 < 13) ? <rect width={220} height={188} fill="#e0e7ff" opacity={0.6} /> : null}
      <path d="M110,0 V188 M0,94 H220" stroke="#3b2412" strokeWidth={7} />
    </g>
  </g>
));

const Cortica: React.FC = React.memo(() => (
  <g>
    <rect x={306} y={-2} width={960} height={324} rx={5} fill="#000" opacity={0.35} transform="translate(6 8)" />
    <rect x={306} y={-2} width={960} height={324} rx={5} fill="#5b3417" stroke={LINHA} strokeWidth={4} />
    <rect x={320} y={11} width={932} height={298} fill="#c08d55" stroke={LINHA} strokeWidth={2.5} />
    {Array.from({ length: 150 }, (_, k) => <circle key={k} cx={328 + ((k * 97.3) % 914)} cy={18 + ((k * 53.7) % 284)} r={1 + (k % 3) * 0.7} fill={k % 2 ? "#a5733f" : "#d6a56c"} />)}
    {/* recortes velhos, para o quadro parecer usado */}
    <g transform="translate(352 22) rotate(-4)"><rect width={92} height={42} fill="#e7e0cf" stroke={LINHA} strokeWidth={1.2} /><text x={46} y={14} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={700} fontSize={8} fill={LINHA}>DIÁRIO DE ATENAS</text>{[20, 26, 32].map((y) => <line key={y} x1={8} y1={y} x2={84} y2={y} stroke="#8d8674" strokeWidth={2} />)}</g>
    <g transform="translate(528 20) rotate(5)"><rect width={50} height={42} fill="#fde68a" stroke={LINHA} strokeWidth={1.2} /><text x={25} y={18} textAnchor="middle" fontFamily="Georgia, serif" fontStyle="italic" fontSize={11} fill={LINHA}>só sei</text><text x={25} y={31} textAnchor="middle" fontFamily="Georgia, serif" fontStyle="italic" fontSize={11} fill={LINHA}>que…</text></g>
  </g>
));

/** VERDADE em letras recortadas: cada letra se enche conforme as métricas ok (da primeira à última). */
const Verdade: React.FC<{ v: { ok: number; total: number } | null; f: number; brilho: number }> = ({ v, f, brilho }) => {
  const p = v ? (v.ok / v.total) * PALAVRA.length : 0;
  return (
    <g>
      {PALAVRA.split("").map((c, k) => {
        const q = letra(k), cheia = Math.min(1, Math.max(0, p - k)), inteira = cheia >= 1;
        const pulo = brilho > 0 ? -Math.abs(Math.sin(f / 5 + k * 0.7)) * 7 * brilho : 0;
        return (
          <g key={k} transform={`translate(${q.x} ${q.y + pulo}) rotate(${giro(k + 1) * 1.6})`}>
            {inteira ? <circle r={30} fill="#fde047" opacity={0.16 + 0.1 * Math.sin(f / 10 + k) + brilho * 0.25} /> : null}
            <polygon points="-19,-20 17,-22 20,18 -17,21" fill="#000" opacity={0.3} transform="translate(2 3)" />
            <polygon points="-19,-20 17,-22 20,18 -17,21" fill="#4b5563" stroke={LINHA} strokeWidth={1.5} />
            <clipPath id={`soc-l${k}`}><rect x={-24} y={22 - 46 * cheia} width={48} height={46 * cheia} /></clipPath>
            <polygon points="-19,-20 17,-22 20,18 -17,21" fill={OURO} stroke={LINHA} strokeWidth={1.5} clipPath={`url(#soc-l${k})`} />
            <text y={11} textAnchor="middle" fontFamily="Georgia, serif" fontWeight={900} fontSize={31} fill={inteira ? LINHA : cheia > 0 ? "#1f2937" : "#9ca3af"}>{c}</text>
            <Alfinete p={{ x: 0, y: -19 }} cor="#1d4ed8" r={2.8} />
          </g>
        );
      })}
      {v ? (
        <g transform="translate(1010 24) rotate(3)">
          <rect width={206} height={40} fill="#fffdf5" stroke={LINHA} strokeWidth={1.5} />
          <text x={12} y={27} fontFamily={PX} fontSize={14} fill={v.ok === v.total ? SEV.ok : "#be123c"}>{`${v.ok}/${v.total}`}</text>
          <text x={122} y={17} fontFamily={SANS} fontSize={11} fontWeight={600} fill={LINHA}>métricas ok</text>
          <text x={122} y={31} fontFamily={SANS} fontSize={11} fill="#57534e">{v.ok === v.total ? "caso fechado" : `faltam ${v.total - v.ok}`}</text>
        </g>
      ) : null}
    </g>
  );
};

const Ficha: React.FC<{ c: Caso; n: number; carimbo: number }> = React.memo(({ c, n, carimbo }) => {
  const { w, h } = FICHA, linhas = quebra(c.kpi, 27, 2);
  return (
    <g>
      <rect x={-w / 2 + 2} y={-h / 2 + 4} width={w} height={h} fill="#000" opacity={0.3} />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} fill="#fffdf5" stroke={LINHA} strokeWidth={1.3} />
      <rect x={-w / 2} y={-h / 2} width={5} height={h} fill={c.grave ? SEV.bad : SEV.warn} />
      {linhas.map((l, k) => <text key={k} x={-w / 2 + 11} y={-h / 2 + (linhas.length > 1 ? 12 : 16) + k * 10} fontFamily={SANS} fontSize={9} fontWeight={700} fill={LINHA}>{l}</text>)}
      <line x1={-w / 2 + 10} y1={1.5} x2={w / 2 - 8} y2={1.5} stroke="#93c5fd" strokeWidth={0.8} />
      <text x={-w / 2 + 11} y={12} fontFamily={SANS} fontSize={8.5} fontWeight={800} fill={c.grave ? "#b91c1c" : "#b45309"}>{c.valor.length > 27 ? c.valor.slice(0, 26) + "…" : c.valor}</text>
      <text x={-w / 2 + 11} y={21.5} fontFamily={SANS} fontSize={7.5} fill="#57534e">{`meta: ${c.meta.length > 28 ? c.meta.slice(0, 27) + "…" : c.meta}`}</text>
      <text x={w / 2 - 6} y={-h / 2 + 10} textAnchor="end" fontFamily={PX} fontSize={5.5} fill="#a8a29e">{`#${n}`}</text>
      {carimbo >= 0 ? <CarimboSvg texto={DESFECHO[c.desfecho].texto} cor={DESFECHO[c.desfecho].cor} t={carimbo} x={40} y={14} tam={5.4} giro={-8} /> : null}
    </g>
  );
});

type Cara = "calmo" | "suando" | "aliviado";
/** Polaroide do suspeito, com o retrato do guardião. */
const Retrato: React.FC<{ s: Suspeito; f: number; cara: Cara }> = React.memo(({ s, f, cara }) => {
  const v = VISUAL[s.id], id = "soc-r-" + s.id.replace(/\W/g, "");
  const treme = cara === "suando" ? Math.sin(f * 1.7) * 0.9 : 0;
  return (
    <g>
      <rect x={-41} y={-46} width={86} height={98} fill="#000" opacity={0.32} transform="translate(2 4)" />
      <rect x={-43} y={-48} width={86} height={98} fill="#fafaf9" stroke={LINHA} strokeWidth={1.6} />
      <clipPath id={id}><rect x={-37} y={-42} width={74} height={70} /></clipPath>
      <rect x={-37} y={-42} width={74} height={70} fill={cara === "aliviado" ? "#86efac" : cara === "suando" ? "#fca5a5" : "#a5b4cb"} />
      <g clipPath={`url(#${id})`}>
        {Array.from({ length: 6 }, (_, k) => <line key={k} x1={-37} x2={37} y1={-34 + k * 12} y2={-34 + k * 12} stroke="#fff" strokeWidth={1} opacity={0.4} />)}
        <g transform={`translate(${treme} 0)`}>
          {s.id === "cerbero"
            ? <g transform="translate(0 64) scale(0.5)"><Cerbero pose={cara === "suando" ? "susto" : cara === "aliviado" ? "feliz" : "normal"} f={f} tp={cara === "suando" ? f % 18 : 99} placa={{ cor: "#94a3b8", texto: "", esc: 0.0001, bal: 0 }} /></g>
            : v ? <g transform="translate(0 92) scale(0.56)"><Deus f={f} pose={cara === "aliviado" ? "festa" : "parado"} atributo="nenhum" toga={v.toga} cabelo={v.cabelo} barba={v.barba} coroa={v.coroa} cemOlhos={v.cemOlhos} olhos={cara === "suando" ? "susto" : "abertos"} /></g>
            : <text y={10} textAnchor="middle" fontSize={40}>{s.icone}</text>}
        </g>
        {cara === "suando" ? [0, 1, 2].map((k) => { const t = ((f + k * 11) % 33) / 33; return <path key={k} d="M0,-5 q4,6 0,9 q-4,-3 0,-9 Z" fill="#7dd3fc" stroke={LINHA} strokeWidth={0.8} transform={`translate(${[-20, 21, 17][k]} ${-24 + t * 34})`} opacity={1 - t} />; }) : null}
      </g>
      <text y={43} textAnchor="middle" fontFamily={SANS} fontSize={s.nome.length > 11 ? 9.5 : 11.5} fontWeight={700} fill={LINHA}>{s.nome}</text>
    </g>
  );
});

/** Foto pequena do parceiro N2, presa ao lado do suspeito. */
const Parceiro: React.FC<{ nome: string; k: number; f: number }> = ({ nome, k, f }) => (
  <g transform={`rotate(7) scale(${entre(1, 1.12, k)}) translate(${k > 0.5 ? Math.sin(f / 2) * 0.8 : 0} 0)`}>
    <rect x={-22} y={-24} width={44} height={50} fill="#fafaf9" stroke={LINHA} strokeWidth={1.3} />
    <rect x={-18} y={-20} width={36} height={32} fill={k > 0.5 ? "#fecaca" : "#334155"} />
    <path d="M-12,12 Q-12,-1 0,-1 Q12,-1 12,12 Z" fill="#0f172a" /><circle cy={-8} r={7} fill="#0f172a" />
    <text y={-4} textAnchor="middle" fontFamily={PX} fontSize={8} fill="#fde68a">2</text>
    <text y={21} textAnchor="middle" fontFamily={SANS} fontSize={7.5} fontWeight={700} fill={LINHA}>{nome}</text>
  </g>
);

// ---------------------------------------------------------------- a atuação do detetive em cada momento do caso
const fala = (f: number) => 0.25 + 0.75 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1));
const pt = (a: Pt, b: Pt, k: number): Pt => ({ x: entre(a.x, b.x, k), y: entre(a.y, b.y, k) });
const DESCANSO: Pt = { x: 62, y: -92 }, OLHO: Pt = { x: 46, y: -166 }, QUEIXO: Pt = { x: 22, y: -146 }, MESA: Pt = { x: -58, y: -78 };

function atuar(t: number, f: number, c: Caso | null): Atuacao {
  const base: Atuacao = { mao: DESCANSO, maoE: MESA, objeto: "nenhum", testa: 0, boca: 0, olhar: { x: 1, y: -0.2 }, inclina: 0, chapeu: 0 };
  if (!c) {                                             // entre um caso e outro: pensa na verdade que falta
    const gole = Math.sin(Math.PI * fase(t, 90, 170));
    return { ...base, objeto: "caneca", mao: pt({ x: 60, y: -100 }, { x: 34, y: -168 }, suave(gole)), testa: 0.4, olhar: { x: 1, y: -1 }, maoE: MESA };
  }
  if (t < T.lupa0) {                                    // larga a caneca e vai atrás da pista
    const k = suave(fase(t, 8, T.lupa0));
    return { ...base, objeto: t < 18 ? "nenhum" : "lupa", mao: pt(DESCANSO, OLHO, k), testa: 0.5 * k, inclina: k * 4 };
  }
  if (t < T.fio0) return { ...base, objeto: "lupa", mao: { x: OLHO.x + Math.sin(f / 11) * 3, y: OLHO.y + Math.cos(f / 15) * 2 }, testa: 0.7, inclina: 5 + Math.sin(f / 20), olhar: { x: entre(-0.5, 1.3, fase((t - T.lupa0) % 44, 0, 40)), y: 0 } };
  if (t < T.pergunta) {                                 // puxa o fio: solta o braço para o lado do quadro
    const k = freia(fase(t, T.fio0, T.fio0 + 16));
    return { ...base, objeto: "fio", mao: pt(OLHO, { x: 124, y: -176 }, k), testa: -0.6, inclina: 5 + k * 5, olhar: { x: 1.3, y: -0.2 } };
  }
  if (t < T.resposta) {                                 // bate na mesa, aponta e pergunta
    const d = t - T.pergunta;
    if (d < 9) return { ...base, mao: pt({ x: 100, y: -214 }, { x: 70, y: -62 }, fase(d, 3, 7)), testa: -1, boca: 0.9, inclina: 6 + d * 0.5 };
    const k = suave(fase(d, 12, 24)), bate = Math.max(0, Math.sin(f / 6)) * 7, calou = d > 84;
    return { ...base, mao: pt({ x: 70, y: -62 }, { x: 118 + bate, y: -172 - bate * 0.5 }, k), aponta: k > 0.5, testa: -1, boca: calou ? 0 : fala(f), inclina: 10 - k * 2, olhar: { x: 1.3, y: 0 } };
  }
  if (t < T.carimbo - 14) {                             // ouve com a mão na barba, desconfiado
    const k = suave(fase(t, T.resposta, T.resposta + 18));
    return { ...base, mao: pt({ x: 118, y: -172 }, { x: QUEIXO.x, y: QUEIXO.y + Math.sin(f / 9) * 5 }, k), testa: 0.2 + 0.5 * Math.sin(f / 26), inclina: 8 - k * 7, olhar: { x: 1.1, y: 0.1 } };
  }
  if (t < T.recuo) {                                    // levanta o carimbo e bate
    const sobe = suave(fase(t, T.carimbo - 14, T.carimbo)), desce = fase(t, T.carimbo, T.carimbo + 5);
    return { ...base, objeto: "carimbo", mao: pt(pt(QUEIXO, { x: 86, y: -226 }, sobe), { x: 96, y: -74 }, desce), testa: c.desfecho === "resolvido" ? 0.6 : -0.7, inclina: desce * 8, boca: desce > 0 && t < T.carimbo + 14 ? 0.6 : 0 };
  }
  const k = Math.sin(Math.PI * fase(t, T.recuo, T.fim));
  return c.desfecho === "resolvido"                     // respondeu: tira o chapéu. Não respondeu: coça a cabeça
    ? { ...base, mao: pt({ x: 96, y: -74 }, { x: 66, y: -246 }, Math.min(1, k * 1.5)), chapeu: Math.min(1, Math.max(0, k * 1.8 - 0.8)), feliz: true, inclina: k * 4 }
    : { ...base, mao: pt({ x: 96, y: -74 }, { x: 40 + Math.sin(f / 3) * 4, y: -214 }, Math.min(1, k * 1.5)), testa: -0.5, inclina: -3 * k };
}

// ---------------------------------------------------------------- primeiro plano: a mesa
const MesaDetetive: React.FC<{ f: number; luz: number }> = ({ f, luz }) => (
  <g>
    <rect x={-20} y={306} width={300} height={110} fill="#6b3f1d" stroke={LINHA} strokeWidth={4} />
    <rect x={-20} y={300} width={312} height={14} rx={4} fill="#8a5427" stroke={LINHA} strokeWidth={4} />
    {/* pilha de casos e pena */}
    {[0, 1, 2, 3].map((k) => <rect key={k} x={10 + (k % 2) * 4} y={292 - k * 7} width={62} height={8} rx={1} fill={["#fef3c7", "#fffdf5", "#e0f2fe", "#fffdf5"][k]} stroke={LINHA} strokeWidth={2} />)}
    <g transform="translate(238 300)">
      <path d="M0,0 L-6,-34 L-26,-60" fill="none" stroke={LINHA} strokeWidth={7} strokeLinecap="round" /><path d="M0,0 L-6,-34 L-26,-60" fill="none" stroke="#d4a017" strokeWidth={3.5} strokeLinecap="round" />
      <rect x={-14} y={-5} width={28} height={6} rx={2} fill="#d4a017" stroke={LINHA} strokeWidth={2.5} />
      <polygon points="-40,-50 -14,-68 -8,-50 -34,-32" fill="#15803d" stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
      <polygon points="-34,-32 -8,-50 40,0 -84,0" fill="#fde68a" opacity={0.2 * luz + 0.02 * Math.sin(f / 3)} />
    </g>
  </g>
);

const semente = (k: number) => { const s = Math.sin(k * 91.7) * 43758.5; return s - Math.floor(s); };

// ---------------------------------------------------------------- a cena
export const CenaSocrates: React.FC<PropsSocrates> = ({ g, quadro: novo }) => {
  const f = useCurrentFrame();
  const v = verdadeDe(g);
  const paz = v !== null && v.ok === v.total;
  const dorme = g !== null && (g.pausado || !g.ativo);

  // o quadro só troca na virada de um caso: dado novo no meio da conversa não muda o rosto do suspeito
  const volta = Math.floor(f / T.fim), t = f % T.fim;
  const preso = useRef<{ volta: number; quadro: Quadro }>({ volta: -1, quadro: novo });
  if (preso.current.volta !== volta || preso.current.quadro.casos.length === 0) preso.current = { volta, quadro: novo };
  const { casos, suspeitos } = preso.current.quadro;
  const n = casos.length, parado = paz || dorme || n === 0;
  const i = parado ? -1 : (volta % (n + 1)) - 1;        // a cada rodada, uma passada pela palavra VERDADE
  const c = i >= 0 ? casos[i] : null;

  const pf = casos.map((_, k) => posFicha(k, n));
  const alfF = (k: number): Pt => ({ x: pf[k].x + 22, y: pf[k].y - FICHA.h / 2 - 0.5 });
  const iSus = (caso: Caso) => suspeitos.findIndex((s) => s.id === caso.suspeito);
  const pSus = suspeitos.map((_, k) => posSuspeito(k, suspeitos.length));
  const alfS = (k: number): Pt => ({ x: pSus[k].x, y: pSus[k].y + 49 });   // pé da foto: o fio não cruza o rosto
  const pPar = (k: number): Pt => ({ x: pSus[k].x + (k === suspeitos.length - 1 && k > 0 ? -66 : 68), y: pSus[k].y + 20 });

  // câmera: geral, entra na ficha, segue o barbante até o suspeito, aproxima devagar, (vai ao parceiro) e recua
  const s = c ? iSus(c) : -1;
  const foiAoParceiro = !!c && c.desfecho === "parceiro" && !!suspeitos[s]?.parceiro;
  let tomadas: Tomada[];
  if (c) {
    const F = { x: pf[i].x, y: pf[i].y, z: 2.9 }, S = { x: pSus[s].x, y: pSus[s].y + 2 };
    tomadas = [{ t: 0, ...GERAL }, { t: 14, ...GERAL }, { t: T.ficha, ...F }, { t: T.fio0, ...F, z: 3.05 }, { t: T.fio1, ...S, z: 2.6 }, { t: T.carimbo + 8, ...S, z: 2.95 },
      ...(foiAoParceiro ? [{ t: T.parceiro + 16, x: (S.x + pPar(s).x) / 2, y: S.y + 8, z: 2.7 }, { t: T.recuo + 4, x: (S.x + pPar(s).x) / 2, y: S.y + 8, z: 2.7 }] : [{ t: T.recuo - 10, ...S, z: 2.95 }]),
      { t: T.fim - 22, ...GERAL }, { t: T.fim, ...GERAL }];
  } else if (parado) tomadas = [{ t: 0, ...GERAL }];
  else tomadas = [{ t: 0, ...GERAL }, { t: 60, x: 800, y: 66, z: 1.75 }, { t: T.fim - 70, x: 840, y: 66, z: 1.85 }, { t: T.fim - 10, ...GERAL }];
  const cam = camera(t, tomadas);
  const tr1 = c ? tremor(t, T.pergunta + 7, 6) : { x: 0, y: 0 }, tr2 = c ? tremor(t, T.carimbo + 5, 8) : { x: 0, y: 0 };
  const perto = fase(cam.z, 1, 2.4);

  const interroga = c !== null && t >= T.fio1 - 6 && t < T.recuo;
  const alvoTela = c ? naTela(cam, t < T.fio0 ? pf[i] : pSus[s]) : { x: 770, y: 150 };
  const foco = c ? { x: entre(alvoTela.x, 770, 0.3), y: alvoTela.y } : { x: 770, y: 120 };

  // o moscardo: ronda o chapéu; na hora da pergunta, voa para cima do suspeito
  const mosca = (q: number): Pt => {
    const tq = t - (f - q), vai = c ? suave(fase(tq, T.pergunta + 6, T.pergunta + 34)) * (1 - suave(fase(tq, T.carimbo, T.carimbo + 30))) : 0;
    const casa = { x: 150 + Math.sin(q / 13) * 78, y: 62 + Math.sin(q / 7.5) * 20 };
    const cima = { x: alvoTela.x + Math.sin(q / 8) * 118, y: alvoTela.y - 40 + Math.cos(q / 5.5) * 46 };
    return pt(casa, cima, vai);
  };

  // legenda
  let quem = "SÓCRATES", cor = "#be123c", texto = "", tl = t;
  if (dorme) texto = "O detetive está de folga. Use Retomar na aba para reabrir os casos.";
  else if (paz) { cor = "#15803d"; texto = `Todas as ${v!.total} perguntas foram respondidas. A verdade apareceu inteira. Caso encerrado.`; tl = 400; }
  else if (n === 0) texto = "Procurando pistas. Os interrogatórios ainda não chegaram.";
  else if (!c) texto = v ? `${v.ok} de ${v.total} perguntas têm resposta. Faltam ${v.total - v.ok} para a verdade aparecer inteira.` : "Só sei que nada sei. Vamos às perguntas.";
  else if (t < T.pergunta) { quem = `CASO ${i + 1} DE ${n}`; cor = c.grave ? "#b91c1c" : "#b45309"; texto = `${c.kpi}. Hoje: ${c.valor || "sem valor"}. Meta: ${c.meta || "sem meta"}.`; }
  else if (t < T.resposta) { texto = c.pergunta; tl = t - T.pergunta; }
  else if (t < T.parceiro || !foiAoParceiro) { quem = suspeitos[s].nome.toUpperCase(); cor = VISUAL[c.suspeito]?.toga ?? "#475569"; texto = c.resposta; tl = t - T.resposta; }
  else { texto = `${suspeitos[s].nome} não resolveu. Agora quem responde é ${c.parceiro || suspeitos[s].parceiro}.`; tl = t - T.parceiro; }

  const atuacao: Atuacao = dorme
    ? { mao: DESCANSO, maoE: MESA, objeto: "nenhum", testa: 0, boca: 0, olhar: { x: 0, y: 0 }, inclina: -4, chapeu: 0, dorme: true }
    : paz ? { mao: { x: 70 + Math.sin(f / 8) * 8, y: -246 }, maoE: MESA, objeto: "nenhum", testa: 0.5, boca: 0, olhar: { x: 1, y: -0.5 }, inclina: 3, chapeu: 0.8 + 0.2 * Math.sin(f / 8), feliz: true }
    : atuar(t, f, c);

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <g transform={`translate(${tr1.x + tr2.x} ${tr1.y + tr2.y})`}>
        <g transform={enquadra(cam, 0.28)}><Parede f={f} /></g>

        <g transform={enquadra(cam)}>
          <Cortica />
          <Verdade v={v} f={f} brilho={paz ? 1 : c?.desfecho === "resolvido" ? fase(t, T.recuo + 26, T.recuo + 34) * (1 - fase(t, T.fim - 10, T.fim)) : 0} />

          {/* barbantes: suspeito-parceiro e suspeito-ficha; o do caso aberto se estica na hora */}
          {suspeitos.map((q, k) => q.parceiro ? <Barbante key={q.id} a={alfS(k)} b={{ x: pPar(k).x, y: pPar(k).y + 24 }} cor="#991b1b" larg={1.6} op={k === s && foiAoParceiro && t > T.parceiro ? 0.25 : 0.6} f={f} /> : null)}
          {casos.map((q, k) => {
            const j = iSus(q); if (j < 0) return null;
            const aberto = k === i, d = DESFECHO[paz ? "resolvido" : q.desfecho].cor;
            return <Barbante key={q.id} a={alfF(k)} b={alfS(j)} f={f} larg={aberto ? 2.6 : 1.7} op={aberto ? 1 : entre(0.75, 0.28, perto)}
              cor={aberto && t < T.carimbo + 5 ? "#f43f5e" : d} k={aberto ? suave(fase(t, T.fio0, T.fio1)) : 1} />;
          })}
          {/* respondida: o fio verde corre da ficha até a VERDADE */}
          {c?.desfecho === "resolvido" && t > T.recuo ? <Barbante a={alfF(i)} b={{ x: letra(i % 7).x, y: letra(i % 7).y + 20 }} cor="#22c55e" larg={3} k={suave(fase(t, T.recuo, T.recuo + 28))} f={f} /> : null}
          {paz ? suspeitos.map((q, k) => <Barbante key={"p" + q.id} a={alfS(k)} b={{ x: letra(k).x, y: letra(k).y + 20 }} cor={OURO} larg={2.6} f={f} />) : null}

          {casos.map((q, k) => {
            const aberto = k === i;
            const solta = aberto ? Math.sin(Math.PI * fase(t, 10, T.ficha)) : 0;
            return (
              <g key={q.id} transform={`translate(${pf[k].x} ${pf[k].y - solta * 7}) rotate(${giro(k) * (aberto ? 1 - fase(t, 10, T.ficha) * 0.8 : 1)}) scale(${1 + solta * 0.14})`}>
                <Ficha c={paz ? { ...q, desfecho: "resolvido" } : q} n={k + 1} carimbo={aberto ? (t >= T.recuo - 4 ? 99 : -1) : 99} />
              </g>
            );
          })}
          {suspeitos.map((q, k) => {
            const alvo = k === s && c !== null && t >= T.fio1 - 6 && t < T.fim - 24;
            const cara: Cara = paz ? "aliviado" : !alvo ? "calmo" : t < T.carimbo + 5 ? "suando" : c!.desfecho === "resolvido" ? "aliviado" : "suando";
            const pulo = alvo ? Math.sin(Math.PI * fase(t, T.pergunta + 6, T.pergunta + 18)) : 0;
            return (
              <g key={q.id}>
                {q.parceiro ? <g transform={`translate(${pPar(k).x} ${pPar(k).y})`}><Parceiro nome={q.parceiro} f={f} k={k === s && foiAoParceiro ? fase(t, T.parceiro + 12, T.parceiro + 20) : 0} /></g> : null}
                <g transform={`translate(${pSus[k].x} ${pSus[k].y - pulo * 6}) rotate(${giro(k + 2) * (1 + pulo)}) scale(${1 + pulo * 0.07})`}>
                  <Retrato s={q} cara={cara} f={alvo || paz ? f : 20 + k * 7} />
                  {alvo ? <CarimboSvg texto={DESFECHO[c!.desfecho].texto} cor={DESFECHO[c!.desfecho].cor} t={t - T.carimbo} x={0} y={14} tam={8} /> : null}
                </g>
              </g>
            );
          })}
          {s >= 0 && foiAoParceiro && t > T.parceiro ? <Barbante a={alfS(s)} b={{ x: pPar(s).x, y: pPar(s).y + 24 }} cor="#ef4444" larg={3} k={suave(fase(t, T.parceiro, T.parceiro + 16))} f={f} /> : null}
          {casos.map((q, k) => <Alfinete key={q.id} p={alfF(k)} cor={k === i && t < T.recuo ? "#e11d48" : DESFECHO[paz ? "resolvido" : q.desfecho].cor} r={3.4} />)}
          {suspeitos.map((q, k) => <g key={q.id}><Alfinete p={alfS(k)} r={3.6} /><Alfinete p={{ x: pSus[k].x, y: pSus[k].y - 45 }} cor="#facc15" r={3.6} /></g>)}

          {/* a lupa passeia pela ficha e aumenta de verdade o que está embaixo */}
          {c && t >= T.ficha - 6 && t < T.fio0 + 8 ? (() => {
            const ida = fase(t, T.lupa0, T.lupa1), sob = entre(60, 0, estala(fase(t, T.ficha - 6, T.lupa0 + 4))) + suave(fase(t, T.fio0, T.fio0 + 8)) * 70;
            const L = { x: pf[i].x - 60 + (ida < 0.5 ? suave(ida * 2) : suave((ida - 0.5) * 2)) * 74, y: pf[i].y + (ida < 0.5 ? -13 : 12) + sob };
            const r = 19, m = 1.55;
            return (
              <g>
                <clipPath id="soc-lupa"><circle cx={L.x} cy={L.y} r={r} /></clipPath>
                <line x1={L.x + r * 0.75} y1={L.y + r * 0.75} x2={L.x + r * 1.75} y2={L.y + r * 1.75} stroke={LINHA} strokeWidth={7} strokeLinecap="round" />
                <line x1={L.x + r * 0.75} y1={L.y + r * 0.75} x2={L.x + r * 1.75} y2={L.y + r * 1.75} stroke="#92400e" strokeWidth={4.4} strokeLinecap="round" />
                <g clipPath="url(#soc-lupa)">
                  <rect x={L.x - r} y={L.y - r} width={r * 2} height={r * 2} fill="#d6a56c" />
                  <g transform={`translate(${L.x} ${L.y}) scale(${m}) translate(${pf[i].x - L.x} ${pf[i].y - L.y})`}><Ficha c={c} n={i + 1} carimbo={-1} /></g>
                  <circle cx={L.x} cy={L.y} r={r} fill="#bae6fd" opacity={0.12} />
                </g>
                <circle cx={L.x} cy={L.y} r={r} fill="none" stroke={LINHA} strokeWidth={4.6} />
                <circle cx={L.x} cy={L.y} r={r} fill="none" stroke={OURO} strokeWidth={2.6} />
                <path d={`M${L.x - r * 0.7},${L.y - r * 0.35} A${r * 0.8} ${r * 0.8} 0 0 1 ${L.x - r * 0.1},${L.y - r * 0.76}`} stroke="#fff" strokeWidth={2} fill="none" strokeLinecap="round" opacity={0.9} />
              </g>
            );
          })() : null}
        </g>

        <Foco id="soc-foco" p={foco} raio={entre(900, 470, perto)} forca={paz ? 0 : interroga ? 1 : perto * 0.6} />
        {/* a luminária do interrogatório balança em cima do suspeito */}
        {interroga ? (() => {
          const k = freia(fase(t, T.fio1 - 6, T.fio1 + 10)) * (1 - suave(fase(t, T.recuo - 14, T.recuo)));
          return (
            <g transform={`translate(${alvoTela.x} ${-70 + k * 74}) rotate(${Math.sin(t / 13) * 9 * Math.exp(-(t - T.fio1) / 120)} 0 -60)`} opacity={k}>
              <polygon points="-26,14 26,14 190,340 -190,340" fill="#fef3c7" opacity={0.13} />
              <line x1={0} y1={-120} x2={0} y2={-8} stroke={LINHA} strokeWidth={4} />
              <path d="M-32,14 Q-28,-14 0,-14 Q28,-14 32,14 Z" fill="#166534" stroke={LINHA} strokeWidth={3.5} />
              <ellipse cy={15} rx={18} ry={6} fill="#fef9c3" stroke={LINHA} strokeWidth={2} />
            </g>
          );
        })() : null}
        {/* poeira na luz */}
        {Array.from({ length: 14 }, (_, k) => <circle key={k} cx={(semente(k) * 1280 + f * (0.15 + semente(k + 9) * 0.3)) % 1280} cy={40 + semente(k + 30) * 250 + Math.sin(f / 40 + k) * 12} r={1 + semente(k + 50) * 1.3} fill="#fde68a" opacity={0.28} />)}

        {/* primeiro plano: Sócrates e a mesa; chega mais perto quando a câmera fecha */}
        <g transform={`translate(${-perto * 14} ${perto * 14}) scale(${1 + perto * 0.06})`}>
          <g transform="translate(140 392) scale(1.24)"><Detetive f={f} a={atuacao} /></g>
          <MesaDetetive f={f} luz={1} />
        </g>
        {/* o fio na mão dele, esticado até o quadro */}
        {c && t >= T.fio0 + 4 && t < T.pergunta ? <Barbante a={{ x: 284, y: 186 }} b={alvoTela} cor="#f43f5e" larg={3.4} f={f * 3} op={1 - fase(t, T.fio1 - 4, T.pergunta)} /> : null}
        {dorme ? null : <Moscardo f={f} p={mosca(f)} rastro={[2, 4, 6, 8, 10].map((k) => mosca(f - k))} s={1.15} />}
        {c && t >= T.pergunta + 7 && t < T.pergunta + 18 ? Array.from({ length: 7 }, (_, k) => { const a = Math.PI * (1.05 + k * 0.15), d = freia(fase(t, T.pergunta + 7, T.pergunta + 18)); return <line key={k} x1={226 + Math.cos(a) * (20 + d * 24)} y1={300 + Math.sin(a) * (14 + d * 20)} x2={226 + Math.cos(a) * (36 + d * 34)} y2={300 + Math.sin(a) * (26 + d * 30)} stroke="#fff7e0" strokeWidth={4} strokeLinecap="round" opacity={1 - d} />; }) : null}
        {paz ? Array.from({ length: 40 }, (_, k) => <rect key={k} x={semente(k) * 1280} y={((semente(k + 70) * 420 + f * (1.4 + semente(k + 5))) % 420) - 20} width={8} height={5} fill={["#f43f5e", "#facc15", "#22c55e", "#38bdf8"][k % 4]} transform={`rotate(${f * 4 + k * 40} ${semente(k) * 1280 + 4} ${((semente(k + 70) * 420 + f * (1.4 + semente(k + 5))) % 420) - 17})`} />) : null}
        {paz ? <CarimboSvg texto="CASO ENCERRADO" cor="#15803d" t={60} x={790} y={206} tam={30} giro={-6} /> : null}
      </g>

      <Legenda quem={quem} cor={cor} texto={texto} t={tl} />
      {/* placa da porta e as metas dele (uma luz por SLO) */}
      <g transform="translate(14 12)">
        <rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} />
        <text x={12} y={17} fontFamily={PX} fontSize={11} fill={LINHA}>SÓCRATES</text>
        <text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{g?.nota === null || !g ? "detetive de métricas" : `detetive · nota ${Math.round(g.nota!)}%`}</text>
        {(g?.slos ?? []).slice(0, 5).map((q, k) => <circle key={q.id} cx={148 + k * 14} cy={25} r={5} fill={SEV[q.sev]} stroke={LINHA} strokeWidth={2} opacity={q.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />)}
      </g>
    </svg>
  );
};
