import React from "react";
import { useCurrentFrame } from "remotion";
import { Cerbero } from "../cerbero";
import { Deus, type Atributo } from "./Deus";
import { Ceu, Chao, Fala, LINHA, Numero, Nuvens, OURO, PISO, PX, Placa, SANS, useDesde } from "./Palco";
import { VISUAL, SEV } from "./CenaGuardiao";
import { humorDaNota, type Guardiao, type Olimpo, type Semideus } from "./dados";

const corNota = (n: number | null) => (n === null ? "#94a3b8" : n >= 80 ? SEV.ok : n >= 55 ? SEV.warn : SEV.bad);
const Vazio: React.FC<{ texto: string }> = ({ texto }) => (
  <svg viewBox="0 0 1280 400" width="100%" height="100%"><Ceu humor="noite" /><Chao />
    <text x={640} y={200} textAnchor="middle" fontFamily={SANS} fontSize={22} fill="#e2e8f0">{texto}</text></svg>
);

// ---------------------------------------------------------------- Olimpo (Olimpo, Ao Vivo, Visão geral)
// Zeus no trono de nuvens vê os 13 guardiões; o raio liga Zeus ao último que agiu (feed autônomo).
export type PropsOlimpo = { o: Olimpo | null };

export const CenaOlimpo: React.FC<PropsOlimpo> = ({ o }) => {
  const f = useCurrentFrame();
  const d = useDesde(o?.frase ?? "");
  if (o === null) return <Vazio texto="Zeus está chegando ao Olimpo…" />;
  const ultimo = o.ultimo;
  const n = Math.max(1, o.guardioes.length);
  const pos = (k: number) => ({ x: 520 + (k % 7) * 108, y: k < 7 ? 150 : 270 });
  const alvo = o.guardioes.findIndex((g) => g.id === ultimo);
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor={humorDaNota(o.nota)} />
      <Nuvens n={5} />
      <Chao cor="#f4f7ff" />
      {/* trono de nuvens */}
      {[-60, 0, 60].map((x) => <ellipse key={x} cx={250 + x} cy={PISO - 6} rx={70} ry={26} fill="#fff" stroke="#cbd5e1" strokeWidth={2} />)}
      {alvo >= 0 && d < 40 ? (() => { const p = pos(alvo); return (
        <polyline points={`320,${PISO - 200} ${(320 + p.x) / 2},${p.y - 40} ${(320 + p.x) / 2 + 20},${p.y - 10} ${p.x},${p.y}`} fill="none" stroke={OURO} strokeWidth={6} strokeLinejoin="round" opacity={1 - d / 40} />); })() : null}
      {o.guardioes.slice(0, 14).map((g, k) => {
        const p = pos(k), c = corNota(g.nota), pulso = g.id === ultimo ? 1 + 0.1 * Math.sin(f / 4) : 1;
        return (
          <g key={g.id} transform={`translate(${p.x} ${p.y + Math.sin(f / 25 + k) * 4}) scale(${pulso})`}>
            <ellipse cx={0} cy={36} rx={44} ry={12} fill="#fff" opacity={0.9} />
            <circle r={34} fill="#fffaf0" stroke={c} strokeWidth={6} />
            <circle r={34} fill="none" stroke={LINHA} strokeWidth={2} />
            <text y={11} textAnchor="middle" fontSize={30}>{g.icone}</text>
            {g.pausado ? <text x={22} y={-20} fontFamily={PX} fontSize={11} fill={LINHA}>Z</text> : null}
            {g.delegacoes > 0 ? <circle cx={-24} cy={-24} r={9} fill={SEV.bad} stroke={LINHA} strokeWidth={2} /> : null}
            <text y={62} textAnchor="middle" fontFamily={SANS} fontSize={12} fill={LINHA}>{g.nome}</text>
          </g>
        );
      })}
      <g transform={`translate(250 ${PISO - 24})`}>
        <Deus f={f} pose={alvo >= 0 && d < 40 ? "apontando" : "segurando"} atributo="raio" toga="#fffaf0" cabelo="#d9d9d9" barba coroa="louro" />
      </g>
      <Placa nome="Zeus no Olimpo" papel={`vê os ${n} guardiões do Panteão`} cor={OURO} />
      <Numero x={1110} y={64} valor={o.nota === null ? "—" : `${Math.round(o.nota)}%`} rotulo="nota geral das metas" />
      <Fala texto={o.frase} x={470} y={20} largura={560} />
    </svg>
  );
};

// ---------------------------------------------------------------- Panteão: os 13 lado a lado
export type PropsPanteao = { guardioes: Guardiao[] };

export const CenaPanteao: React.FC<PropsPanteao> = ({ guardioes }) => {
  const f = useCurrentFrame();
  if (guardioes.length === 0) return <Vazio texto="O Panteão está se reunindo…" />;
  const passo = Math.min(96, 1180 / guardioes.length);
  const destaque = Math.floor(f / 120) % guardioes.length;
  const g = guardioes[destaque];
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor="noite" />
      <Chao />
      {guardioes.map((x, k) => {
        const cx = 70 + k * passo, v = VISUAL[x.id], aceso = k === destaque;
        return (
          <g key={x.id}>
            {aceso ? <polygon points={`${cx - 20},0 ${cx + 20},0 ${cx + 50},${PISO} ${cx - 50},${PISO}`} fill="#fff3c4" opacity={0.18} /> : null}
            <g transform={`translate(${cx} ${PISO}) scale(0.46)`}>
              {x.id === "cerbero"
                ? <g transform="scale(0.8)"><Cerbero pose={x.pausado ? "dormindo" : "normal"} f={f + k * 13} tp={99} placa={{ cor: corNota(x.nota), texto: "", esc: 0.0001, bal: 0 }} /></g>
                : v ? <Deus f={f + k * 13} pose={x.pausado ? "sentado" : aceso ? "festa" : v.pose ?? "segurando"} atributo={v.atributo as Atributo} toga={v.toga} cabelo={v.cabelo} barba={v.barba}
                    coroa={v.coroa} cemOlhos={v.cemOlhos} olhos={x.pausado ? "fechados" : "abertos"} /> : null}
            </g>
            <rect x={cx - 34} y={PISO + 12} width={68} height={8} rx={4} fill="#1e293b" />
            <rect x={cx - 34} y={PISO + 12} width={68 * Math.max(0, Math.min(1, (x.nota ?? 0) / 100))} height={8} rx={4} fill={corNota(x.nota)} />
            <text x={cx} y={PISO + 38} textAnchor="middle" fontFamily={SANS} fontSize={12} fontWeight={aceso ? 700 : 400} fill={aceso ? "#7c2d12" : LINHA}>{x.nome}</text>
          </g>
        );
      })}
      <Placa nome="Panteão" papel={`${guardioes.length} guardiões, cada um com seu parceiro N2`} cor="#a855f7" />
      <Fala texto={`${g.icone} ${g.nome} — ${g.epiteto}. Nota ${g.nota === null ? "—" : Math.round(g.nota) + "%"}${g.n2 ? `; parceiro N2: ${g.n2}` : ""}.`} x={470} y={20} largura={560} />
    </svg>
  );
};

// ---------------------------------------------------------------- Semideuses: um por app
export type PropsSemideuses = { lista: Semideus[] };
const ATRIB: Record<string, Atributo> = { falador: "lira", investigador: "escudo", "obsidian-graph": "compasso", pilulas: "caduceu", gateway: "bussola" };

export const CenaSemideuses: React.FC<PropsSemideuses> = ({ lista }) => {
  const f = useCurrentFrame();
  if (lista.length === 0) return <Vazio texto="Os semideuses estão a caminho…" />;
  const passo = Math.min(190, 1120 / lista.length);
  const ruins = lista.filter((s) => s.status !== "ok");
  const frase = ruins.length === 0
    ? `Os ${lista.length} semideuses estão de pé: todas as apps sem erro ativo.`
    : ruins.map((s) => `${s.nome} (${s.app}): ${s.erros} erro(s) ativo(s)`).join(" · ");
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor={ruins.some((s) => s.status === "critico") ? "tempestade" : ruins.length ? "tarde" : "dia"} />
      <Nuvens n={4} />
      <Chao />
      {lista.map((s, k) => {
        const cx = 140 + k * passo, cor = s.status === "ok" ? SEV.ok : s.status === "critico" ? SEV.bad : SEV.warn;
        return (
          <g key={s.app}>
            <g transform={`translate(${cx} ${PISO}) scale(0.78)`}>
              <Deus f={f + k * 17} pose={s.status === "ok" ? "segurando" : "parado"} atributo={ATRIB[s.app] ?? "nenhum"} toga={s.cor}
                cabelo="#3a2a20" coroa={s.status === "ok" ? "louro" : "nenhuma"} olhos={s.status === "critico" ? "susto" : "abertos"} />
            </g>
            <circle cx={cx + 40} cy={PISO - 200} r={10} fill={cor} stroke={LINHA} strokeWidth={2.5} opacity={s.status === "ok" ? 1 : 0.55 + 0.45 * Math.sin(f / 5)} />
            {s.status === "critico" && f % 90 < 8 ? <polygon points={`${cx + 8},${PISO - 300} ${cx + 30},${PISO - 300} ${cx + 18},${PISO - 250} ${cx + 40},${PISO - 250} ${cx},${PISO - 190} ${cx + 10},${PISO - 236} ${cx - 8},${PISO - 236}`} fill="#fde047" stroke={LINHA} strokeWidth={2} /> : null}
            <text x={cx} y={PISO + 22} textAnchor="middle" fontFamily={SANS} fontSize={13} fill={LINHA}>{`${s.icone} ${s.nome} · ${s.app}`}</text>
          </g>
        );
      })}
      <Placa nome="Semideuses" papel="um herói por app, filho dos deuses" cor="#ec4899" />
      <Fala texto={frase.length > 150 ? frase.slice(0, 148) + "…" : frase} x={470} y={20} largura={560} />
    </svg>
  );
};
