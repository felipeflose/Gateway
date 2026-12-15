import React from "react";
import { useCurrentFrame } from "remotion";
import { Cerbero, type PoseCerbero } from "../cerbero";
import { Deus, type Atributo, type Coroa, type Pose } from "./Deus";
import { Ceu, Chao, Fala, Numero, Nuvens, PISO, PX, Placa, SANS, useAndar, useDesde, LINHA } from "./Palco";
import { humorDaNota, meta, type Guardiao } from "./dados";
import { ROTAS, SEV, oficina, paradaAtual, type Pilar } from "./oficinas";

export { SEV };

// O palco de um guardião do Panteão: ele anda pela rota de trabalho da oficina dele (oficinas.tsx) e cada meta real
// vira objeto da cena. Céu pela nota das metas, uma gema por SLO, parceiro N2 com delegação aberta, pausado dorme.

export type PropsGuardiao = { g: Guardiao | null; carregando: boolean; pilares?: Pilar[] };

export type Visual = { atributo: Atributo; toga: string; cabelo?: string; barba?: boolean; coroa?: Coroa; cemOlhos?: boolean; pose?: Pose };

export const VISUAL: Record<string, Visual> = {
  odisseu: { atributo: "bussola", toga: "#38bdf8", barba: true, cabelo: "#5a3210" },
  atlas: { atributo: "globo", toga: "#34d399", barba: true, pose: "erguendo" },
  hestia: { atributo: "nenhum", toga: "#f59e0b", cabelo: "#7c2d12", coroa: "louro" },
  egide: { atributo: "escudo", toga: "#a855f7", cabelo: "#1d1d2b", coroa: "raios" },
  hermes: { atributo: "caduceu", toga: "#06b6d4", cabelo: "#3a2a20" },
  prometeu: { atributo: "tocha", toga: "#ef4444", barba: true, cabelo: "#5a3210" },
  argos: { atributo: "nenhum", toga: "#10b981", cabelo: "#1d1d2b", cemOlhos: true, pose: "apontando" },
  mnemosine: { atributo: "pergaminho", toga: "#8b5cf6", cabelo: "#2a1646", coroa: "estrelas" },
  nemesis: { atributo: "balanca", toga: "#ec4899", cabelo: "#1d1d2b", coroa: "louro" },
  arquimedes: { atributo: "compasso", toga: "#0ea5e9", barba: true, cabelo: "#cbd5e1", pose: "apontando" },
  demeter: { atributo: "trigo", toga: "#16a34a", cabelo: "#a16207", coroa: "louro" },
  socrates: { atributo: "lanterna", toga: "#f43f5e", barba: true, cabelo: "#cbd5e1" },
};

/** Placa do Cérbero pela fila real (como na Fila de IA): vazia LIVRE, até 6 SIGA, até 15 AGUARDE, mais que isso PARE. */
function placaCerbero(g: Guardiao, dormindo: boolean): { texto: string; cor: string; pose: PoseCerbero } {
  if (dormindo) return { texto: "LIVRE", cor: "#4f8fc0", pose: "dormindo" };
  const fila = meta(g, "fila_profundidade");
  if (fila === null) return { texto: "AGUARDE", cor: "#e0a020", pose: "normal" };
  if (fila === 0) return { texto: "LIVRE", cor: "#4f8fc0", pose: "feliz" };
  if (fila <= 6) return { texto: "SIGA", cor: "#2f9e5a", pose: "oculos" };
  if (fila <= 15) return { texto: "AGUARDE", cor: "#e0a020", pose: "normal" };
  return { texto: "PARE", cor: "#c0392b", pose: "susto" };
}

export const CenaGuardiao: React.FC<PropsGuardiao> = ({ g, carregando, pilares = [] }) => {
  const f = useCurrentFrame();
  const rota = (g && ROTAS[g.id]) || [{ x: 400, pose: "segurando" as Pose, q: 100 }];
  const dormindo = g === null || g.pausado || !g.ativo;
  const i = dormindo ? 0 : paradaAtual(rota, f);
  const anda = useAndar(rota[i].x, 3.2);
  const tp = useDesde(g ? placaCerbero(g, dormindo).texto : "");
  if (g === null) {
    return (
      <svg viewBox="0 0 1280 400" width="100%" height="100%">
        <Ceu humor="noite" /><Chao />
        <text x={640} y={200} textAnchor="middle" fontFamily={SANS} fontSize={22} fill="#e2e8f0">{carregando ? "O guardião está chegando…" : "Sem notícia do Panteão agora."}</text>
      </svg>
    );
  }
  const v = VISUAL[g.id];
  const chegou = !anda.andando;
  const pose: Pose = dormindo ? "sentado" : anda.andando ? (g.id === "atlas" ? "erguendo" : "andando") : rota[i].pose;
  const inclina = g.nota === null ? 0 : Math.max(-1, Math.min(1, (g.nota - 50) / 50));
  const voo = g.id === "hermes" && !dormindo ? -40 - Math.abs(Math.sin(f / 10)) * 30 : 0;   // Hermes voa com as sandálias aladas
  const xG = g.id === "cerbero" ? 440 : anda.x;
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <Ceu humor={humorDaNota(g.nota)} />
      <Nuvens cor={humorDaNota(g.nota) === "tempestade" ? "#8a90a8" : "#fff"} n={3} />
      <Chao />
      {oficina(g.id, f, g, i, chegou, pilares)}
      {g.id === "cerbero"
        ? (() => { const p = placaCerbero(g, dormindo); return (
            <g transform={`translate(${xG} ${PISO})`}><Cerbero pose={p.pose} f={f} tp={tp} placa={{ cor: p.cor, texto: p.texto, esc: 1, bal: Math.sin(f / 20) * 4 }} /></g>); })()
        : v ? (
          <g transform={`translate(${xG} ${PISO + voo})`}>
            {voo ? <ellipse cx={0} cy={-voo} rx={50} ry={8} fill="#000" opacity={0.12} /> : null}
            <Deus f={f} pose={pose} atributo={v.atributo} toga={v.toga} cabelo={v.cabelo} barba={v.barba} coroa={v.coroa}
              cemOlhos={v.cemOlhos} inclina={inclina} chama={0.5 + ((g.nota ?? 50) / 100)} olhos={dormindo ? "fechados" : "abertos"}
              espelhar={anda.esquerda && anda.andando} />
          </g>
        ) : null}
      {dormindo ? [0, 1, 2].map((k) => { const z = (f + k * 30) % 90; return <text key={k} x={xG + 30 + z * 0.4} y={PISO - 220 - z * 0.6} fontFamily={PX} fontSize={14 + k * 3} fill="#e2e8f0" opacity={Math.sin((z / 90) * Math.PI)}>Z</text>; }) : null}
      {/* uma gema por meta (SLO), no canto do chão: verde ok, amarelo atenção, vermelho fora */}
      {g.slos.map((s, k) => (
        <g key={k} transform={`translate(${36 + k * 26} ${PISO + 26})`}>
          <polygon points="0,-9 8,0 0,9 -8,0" fill={SEV[s.sev]} stroke={LINHA} strokeWidth={2} opacity={s.sev === "bad" ? 0.6 + 0.4 * Math.sin(f / 5) : 1} />
        </g>
      ))}
      <Placa nome={g.nome} papel={g.epiteto.length > 44 ? g.epiteto.slice(0, 43) + "…" : g.epiteto} cor={g.cor} />
      <Numero x={1110} y={64} valor={g.nota === null ? "—" : `${Math.round(g.nota)}%`} rotulo="nota das metas" />
      {g.delegacoes > 0 ? (
        <g transform="translate(1100 104)">
          <rect x={-10} y={0} width={160} height={30} rx={15} fill="#fffaf0" stroke={LINHA} strokeWidth={2.5} />
          <text x={70} y={20} textAnchor="middle" fontFamily={SANS} fontSize={13} fill={LINHA}>{`N2 ${g.n2} · ${g.delegacoes}`}</text>
        </g>
      ) : null}
      <Fala texto={g.frase} x={500} y={20} largura={540} />
    </svg>
  );
};
