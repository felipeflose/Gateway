import React, { useRef } from "react";
import { useCurrentFrame } from "remotion";
import { Deus } from "../Deus";
import { LINHA, OURO, SANS } from "../Palco";
import { camera, enquadra, entre, estala, fase, Foco, fonteDe, freia, Legenda, naTela, Selo, suave, tremor, type Pt, type Tomada } from "../cinema";
import { NOMES, SEV, type Guardiao } from "../dados";
import { corDaApp } from "./pecas";
import { Heroi, type Atuacao, type Traje } from "./Heroi";
import { dirige, haQuanto, ROTEIRO_VAZIO, type Desfecho, type Evento, type Roteiro } from "./logs";

// A cena de um guardião encena UM evento do log por vez, com começo, meio e fim: o problema aparece, ele age com a arma
// dele, e o desfecho é o do log (resolvido, sem efeito, passou ao parceiro N2, falhou). Cada ofício só diz o cenário,
// o traje, o que voa da mão e onde fica a ação.

export const T = { chega: 24, close: 70, age: 168, solta: 222, bate: 240, selo: 256, recuo: 392, fim: 432 };

/** O que todo cenário recebe. `ve` problema entrando, `pos` depois do golpe, `sai` recolhendo; tudo 0..1. */
export type Momento = { ve: number; arma: number; b: number; pos: number; sai: number; ok: boolean; mal: number; varre: number };
export type Props = { f: number; t: number; e: Evento | null; g: Guardiao | null; m: Momento; bruto: unknown; apps: string[] };
export type Oficio = {
  placa: string; heroi?: Traje; /** quem está em cena muda com o evento; null = a Frente desenha */ heroiDe?: (e: Evento | null) => Traje | null; mao?: React.FC<{ f: number; e?: Evento | null }>; atras?: React.FC<{ f: number }>;
  /** o que sai da mão e acerta a ação; `volta` = bumerangue */ voa?: React.FC<{ f: number; e?: Evento | null }>; volta?: boolean; feixe?: string;
  Fundo: React.FC<Props>; Mundo: React.FC<Props>; Frente?: React.FC<Props>;
  /** onde a ação acontece, no mundo */ alvo: (p: Props) => Pt; zoom?: number; seloEm?: Pt;
  ocioso: string;
};

export const SELO: Record<Exclude<Desfecho, "ronda" | "obra">, { cor: string; texto: string }> = {
  resolvido: { cor: "#15803d", texto: "RESOLVIDO" }, semefeito: { cor: "#b45309", texto: "SEM EFEITO" },
  parceiro: { cor: "#1d4ed8", texto: "COM O PARCEIRO" }, falhou: { cor: "#b91c1c", texto: "FALHOU" }, tarefa: { cor: "#7c3aed", texto: "EM ANDAMENTO" },
};
/** Selo com a palavra do log quando ela diz mais que o desfecho (diagnosticar não é consertar). */
const PALAVRA: Record<string, string> = { tratado: "DIAGNOSTICADO", enviado_jira: "VIROU CARD", em_esteira: "NA ESTEIRA" };
const GERAL = { x: 770, y: 165, z: 1 };
const pt = (a: Pt, b: Pt, k: number): Pt => ({ x: entre(a.x, b.x, k), y: entre(a.y, b.y, k) });
const semente = (k: number) => { const s = Math.sin(k * 91.7) * 43758.5; return s - Math.floor(s); };
const boca = (f: number) => 0.2 + 0.7 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1));

const CALMA: Pt = { x: 86, y: -150 }, QUADRIL: Pt = { x: -66, y: -90 };
export function atuar(t: number, f: number, e: Evento | null, dorme: boolean): Atuacao {
  const base: Atuacao = { mao: { x: CALMA.x, y: CALMA.y + Math.sin(f / 15) * 4 }, maoE: QUADRIL, testa: 0, boca: 0, inclina: 0, olhar: 1 };
  if (dorme) return { mao: { x: 58, y: -78 }, maoE: QUADRIL, testa: 0, boca: 0, inclina: -5, olhar: 0, dorme: true };
  if (!e) return base;
  if (e.desfecho === "obra") { const k = suave(fase(t, 24, 50)) * (1 - suave(fase(t, T.recuo, T.fim))); return { ...base, mao: pt(CALMA, { x: 116, y: -232 + Math.sin(f / 9) * 14 }, k), boca: t < 110 ? boca(f) : 0, testa: 0.4, feliz: t > 350 }; }
  if (e.desfecho === "ronda") {                          // ronda: protege os olhos com a mão e varre o horizonte
    const k = suave(fase(t, 40, 70)) * (1 - suave(fase(t, 360, 400)));
    return { ...base, maoE: pt(QUADRIL, { x: 26, y: -222 }, k), olhar: Math.sin(t / 26), inclina: k * 4, feliz: t > 372 };
  }
  if (t < T.age) { const s = suave(fase(t, T.chega, T.chega + 20)); return { ...base, testa: s * 0.9, inclina: s * 3 - Math.sin(Math.PI * fase(t, T.chega, T.chega + 18)) * 8, maoE: t > T.close ? pt(QUADRIL, { x: 6, y: -168 }, suave(fase(t, T.close, T.close + 16))) : QUADRIL }; }
  if (t < T.solta) { const k = suave(fase(t, T.age, T.solta - 10)); return { ...base, mao: pt(CALMA, { x: -4, y: -250 }, k), testa: -k, inclina: 2 - k * 11, boca: k * 0.4 }; }
  if (t < T.selo + 10) { const k = freia(fase(t, T.solta, T.solta + 9)); return { ...base, mao: pt({ x: -4, y: -250 }, { x: 148, y: -176 }, k), testa: -1, inclina: entre(-9, 12, k), boca: 0.9 }; }
  const k = suave(fase(t, T.selo + 10, T.selo + 28)) * (1 - suave(fase(t, T.recuo, T.fim)));
  switch (e.desfecho) {
    case "resolvido": return { ...base, mao: pt(CALMA, { x: 74, y: -252 + Math.sin(f / 5) * 8 }, k), maoE: pt(QUADRIL, { x: -80, y: -240 + Math.sin(f / 5 + 1) * 8 }, k), feliz: true, testa: 0.5 };
    case "parceiro": return { ...base, mao: pt(CALMA, { x: 138, y: -186 + Math.sin(f / 6) * 8 }, k), boca: t < T.selo + 90 ? boca(f) : 0, testa: 0.3, inclina: k * 4 };
    case "tarefa": return { ...base, maoE: pt(QUADRIL, { x: 18, y: -170 + Math.sin(f / 9) * 4 }, k), testa: 0.2 };
    default: return { ...base, maoE: pt(QUADRIL, { x: 22 + Math.sin(f / 3) * 4, y: -232 }, k), testa: -0.6, inclina: -3 * k };
  }
}

/** Parceiro N2: entra andando, pega o caso e leva embora. */
const Parceiro: React.FC<{ nome: string; t: number; f: number; alvo: Pt; chao: number }> = ({ nome, t, f, alvo, chao }) => {
  const vem = suave(fase(t, T.bate - 20, T.bate + 40)), vai = suave(fase(t, T.recuo - 30, T.fim - 4)), x = entre(entre(1400, alvo.x + 150, vem), 1420, vai), anda = (vem > 0.02 && vem < 0.98) || vai > 0.02;
  const cor = corDaApp(nome);
  return (
    <g transform={`translate(${x} ${chao}) scale(0.72)`}>
      <Deus f={f} pose={anda ? "andando" : "apontando"} atributo="nenhum" toga={cor} cabelo="#4b3621" coroa="louro" espelhar={vai < 0.02} />
      <g transform="translate(0 -262)"><rect x={-nome.length * 6 - 16} y={-15} width={nome.length * 12 + 32} height={28} rx={8} fill="#fffaf0" stroke={LINHA} strokeWidth={3} /><text y={6} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={18} fill={LINHA}>{nome}</text></g>
    </g>
  );
};

/** Tira nomes do parceiro da frase do log ("Passou o caso para Apolo") ou usa o N2 do cadastro. */
export const parceiroDe = (e: Evento, g: Guardiao | null) => e.acao.match(/acionou (\p{L}+)/u)?.[1] ?? (e.acao.match(/(?:para|por)\s+([A-ZÁÉÍÓÚÂÊÔ][\p{L}]+)/u)?.[1]) ?? g?.n2 ?? "N2";

export const CenaOficio: React.FC<{ o: Oficio; g: Guardiao | null; eventos: Evento[]; bruto: unknown; apps: string[]; nome: string; nomeDe?: (e: Evento) => string; corDe?: (e: Evento) => string; agora?: number }> = ({ o, g, eventos, bruto, apps, nome, nomeDe, corDe, agora }) => {
  const f = useCurrentFrame();
  const dorme = g !== null && (g.pausado || !g.ativo);
  const r = useRef<Roteiro>(ROTEIRO_VAZIO());
  if (!dorme) { r.current = dirige(r.current, eventos, f, T.fim); if (!eventos.length && r.current.vistos === null) r.current = { ...r.current, em: f > 0 ? f : 0 }; }
  const e = dorme ? null : r.current.e, t = e ? Math.max(0, f - r.current.em) : f % T.fim;
  const obra = e?.desfecho === "obra", ronda = !e || e.desfecho === "ronda" || obra, ok = e?.desfecho === "resolvido";
  const sai = suave(fase(t, T.recuo, T.fim - 6)), ve = ronda ? 0 : suave(fase(t, T.chega, T.chega + 40)), pos = ronda ? 0 : freia(fase(t, T.bate, T.bate + 36));
  const m: Momento = { ve, arma: suave(fase(t, T.age, T.solta)), b: ronda ? -1 : t - T.bate, pos, sai, ok, mal: ve * (ok ? 1 - pos : 1) * (1 - sai), varre: ronda && !dorme && !obra ? fase(t, 50, 370) : 0 };
  const p: Props = { f, t, e, g, m, bruto, apps }, heroi = o.heroiDe ? o.heroiDe(e) : o.heroi ?? null;
  const A = o.alvo(p), z = o.zoom ?? 1.55, para = { x: entre(770, A.x, 0.75), y: Math.min(224, Math.max(120, A.y)) };
  const tomadas: Tomada[] = !e || o.zoom === 1 ? [{ t: 0, ...GERAL }]
    : obra ? [{ t: 0, ...GERAL }, { t: 70, x: 742, y: 158, z: 1.03 }, { t: T.recuo, x: 742, y: 158, z: 1.05 }, { t: T.fim - 8, ...GERAL }]
    : ronda ? [{ t: 0, ...GERAL }, { t: 50, ...GERAL }, { t: 90, x: 640, y: 190, z: 1.28 }, { t: 350, x: 920, y: 190, z: 1.28 }, { t: T.fim - 14, ...GERAL }]
    : [{ t: 0, ...GERAL }, { t: T.chega + 8, ...GERAL }, { t: T.close, ...para, z }, { t: T.age, ...para, z: z * 1.06 }, { t: T.solta, x: entre(770, para.x, 0.5), y: 180, z: 1.22 }, { t: T.bate, ...para, z: z * 0.95 }, { t: T.selo + 12, ...para, z: z * 1.08 },
      ...(e.desfecho === "parceiro" ? [{ t: T.selo + 44, x: para.x + 60, y: 200, z: 1.25 }, { t: T.recuo - 6, x: para.x + 60, y: 200, z: 1.3 }] : [{ t: T.recuo - 10, ...para, z: z * 1.14 }]), { t: T.fim - 8, ...GERAL }];
  const cam = camera(t, tomadas), perto = Math.min(1, Math.max(0, (cam.z - 1) / 0.9));
  const tr = ronda ? { x: 0, y: 0 } : tremor(t, T.bate, e!.desfecho === "semefeito" ? 4 : 10, 16);

  // a arma em voo: da mão (tela) até a ação (mundo)
  const alvoTela = (q: number) => naTela(camera(q, tomadas), A), MAO: Pt = { x: 322, y: 186 };
  const voo = (q: number): Pt => { const k = fase(q, T.solta, T.bate), v = o.volta ? suave(fase(q, T.bate, T.bate + 24)) : 0, a = pt(MAO, alvoTela(q), k * (1 - v)); return { x: a.x, y: a.y - Math.sin(Math.PI * (v > 0 ? v : k)) * (v > 0 ? -50 : 70) }; };
  const voando = !ronda && o.voa && (heroi || o.feixe || o.heroiDe) && t >= T.solta && t < (o.volta ? T.bate + 24 : T.bate + 1);

  // legenda: primeiro o que aconteceu (com a hora do log), depois o que ele fez
  const hora = e ? haQuanto(e.quando, agora ?? Date.now() / 1000) : "", quemE = e && nomeDe ? nomeDe(e) : nome, cor = e && corDe ? corDe(e) : g?.cor ?? "#b45309";
  const trocou = e !== null && !ronda && t >= T.selo - 6 && e.acao !== "";
  const texto = dorme ? `${nome} está de folga. Use Retomar na aba para chamar de volta.` : !e ? o.ocioso : trocou ? e.acao : e.fato + (e.vezes > 1 ? ` Aparece ${e.vezes} vezes no log.` : "");
  const quem = dorme || !e ? nome.toUpperCase() : trocou ? quemE.toUpperCase() : `${nomeDe ? quemE.toUpperCase() + " · " : obra ? "OBRA DA ARQUITETURA" : ronda ? "RONDA · " : ""}${obra ? "" : hora}`;
  const at = atuar(t, f, e, dorme), S = e && !ronda ? SELO[e.desfecho as keyof typeof SELO] : null, pS = o.seloEm ?? { x: 0, y: -6 };
  const Mao = o.mao, Atras = o.atras, Voa = o.voa, Frente = o.Frente;
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <g transform={`translate(${tr.x} ${tr.y})`}>
        <clipPath id="ofi-tela"><rect x={-60} y={-60} width={1400} height={388} /></clipPath>
        <g clipPath="url(#ofi-tela)">
        <g transform={enquadra(cam, 0.3)}><o.Fundo {...p} /></g>
        <g transform={enquadra(cam)}>
          <o.Mundo {...p} />
          {e?.desfecho === "parceiro" && t > T.bate - 20 ? <Parceiro nome={parceiroDe(e, g)} t={t} f={f} alvo={{ x: Math.min(A.x, 1010), y: A.y }} chao={302} /> : null}
          {S && t >= T.selo && t < T.fim - 30 ? <g opacity={1 - fase(t, T.recuo, T.fim - 32)}><Selo texto={e!.tipo === "ataque" && e!.desfecho === "parceiro" ? "PRECISA DO N2" : PALAVRA[String(e!.extra.status)] ?? S.texto} cor={S.cor} t={t - T.selo} x={A.x + pS.x} y={A.y + pS.y} tam={11} giro={-7} /></g> : null}
        </g>
        </g>
        {!ronda && t >= T.bate && t < T.bate + 4 ? <rect width={1280} height={400} fill="#fff7d6" opacity={0.42 * (1 - (t - T.bate) / 4)} /> : null}
        <Foco id="ofi-foco" p={e && !ronda ? naTela(cam, A) : { x: 770, y: 170 }} raio={entre(980, 620, perto)} forca={dorme ? 0.95 : perto * 0.6} />
        {/* impacto */}
        {!ronda && t >= T.bate && t < T.bate + 14 ? <g transform={`translate(${alvoTela(t).x} ${alvoTela(t).y})`} opacity={1 - (t - T.bate) / 14}><circle r={14 + (t - T.bate) * 7} fill="none" stroke="#fff" strokeWidth={7 - (t - T.bate) * 0.4} />{Array.from({ length: 11 }, (_, k) => { const a = k * 0.571, d = 24 + freia((t - T.bate) / 14) * 74; return <line key={k} x1={Math.cos(a) * d * 0.6} y1={Math.sin(a) * d * 0.6} x2={Math.cos(a) * d} y2={Math.sin(a) * d} stroke={OURO} strokeWidth={6} strokeLinecap="round" />; })}</g> : null}
        {ok && t > T.bate ? Array.from({ length: 34 }, (_, k) => { const y = ((semente(k + 70) * 420 + (t - T.bate) * (1.8 + semente(k + 5) * 1.6)) % 420) - 20, x = 290 + semente(k) * 980; return <ellipse key={k} cx={x + Math.sin(f / 13 + k) * 10} cy={y} rx={6} ry={3} fill={["#65a30d", "#facc15", "#fde68a", g?.cor ?? "#fb923c"][k % 4]} opacity={(1 - sai) * 0.95} transform={`rotate(${f * 4 + k * 40} ${x} ${y})`} />; }) : null}

        {heroi ? (
          <g>
            <clipPath id="ofi-trib"><rect x={-60} y={-80} width={720} height={407} /></clipPath>
            <g clipPath="url(#ofi-trib)"><g transform={`translate(${-perto * 16} ${perto * 14}) scale(${1 + perto * 0.05})`}>
              <g transform="translate(142 396) scale(1.12)"><Heroi f={f} tr={heroi} a={at} atras={Atras ? <Atras f={f} /> : null} naMao={Mao && !voando && !dorme ? <Mao f={f} e={e} /> : null} /></g>
              {Frente ? <Frente {...p} /> : <g><rect x={-30} y={308} width={310} height={30} fill="#cdb78d" stroke={LINHA} strokeWidth={4} /><rect x={-30} y={299} width={324} height={14} rx={3} fill="#efe4cc" stroke={LINHA} strokeWidth={4} /></g>}
            </g></g>
          </g>
        ) : Frente ? <g transform={`translate(${-perto * 16} ${perto * 14}) scale(${1 + perto * 0.05})`}><Frente {...p} /></g> : null}
        {voando && Voa ? <g>{o.feixe ? <g><line x1={MAO.x} y1={MAO.y} x2={voo(t).x} y2={voo(t).y} stroke={o.feixe} strokeWidth={16} opacity={0.35} strokeLinecap="round" /><line x1={MAO.x} y1={MAO.y} x2={voo(t).x} y2={voo(t).y} stroke="#fff" strokeWidth={5} strokeLinecap="round" /></g> : [8, 6, 4, 2].map((d) => { const q = voo(Math.max(T.solta, t - d)); return <g key={d} transform={`translate(${q.x} ${q.y})`} opacity={0.4 - d * 0.04}><Voa f={f - d} e={e} /></g>; })}<g transform={`translate(${voo(t).x} ${voo(t).y})`}><Voa f={f} e={e} /></g></g> : null}
        {dorme ? [0, 1, 2].map((k) => { const q = (f + k * 30) % 90; return <text key={k} x={200 + q * 0.4} y={130 - q * 0.6} fontFamily={SANS} fontWeight={900} fontSize={18 + k * 4} fill="#e2e8f0" opacity={Math.sin((q / 90) * Math.PI)}>Z</text>; }) : null}
      </g>

      <Legenda quem={quem} cor={cor} texto={texto} t={trocou ? t - T.selo + 6 : t} />
      <g transform="translate(14 12)">
        <rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} />
        <text x={12} y={17} {...fonteDe(nome.toUpperCase(), 11)} fill={LINHA}>{nome.toUpperCase()}</text>
        <text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{g && g.nota !== null ? `${o.placa} · nota ${Math.round(g.nota)}%` : o.placa}</text>
        {(g?.slos ?? []).slice(0, 6).map((q, k, a) => <circle key={q.id} cx={203 - (a.length - 1 - k) * 10} cy={12} r={4} fill={SEV[q.sev]} stroke={LINHA} strokeWidth={2} opacity={q.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />)}
      </g>
      {r.current.novo && e && estala(fase(t, 0, 10)) > 0 ? <g transform="translate(236 17)"><rect width={130} height={26} rx={6} fill="#dc2626" stroke={LINHA} strokeWidth={3} /><circle cx={15} cy={13} r={5} fill="#fff" opacity={0.5 + 0.5 * Math.sin(f / 6)} /><text x={72} y={18} textAnchor="middle" fontFamily={SANS} fontWeight={900} fontSize={12} fill="#fff">ACABOU DE CAIR</text></g> : null}
    </svg>
  );
};
