import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, OURO, SANS } from "../Palco";
import type { Guardiao } from "../dados";
import { camera, enquadra, entre, fase, Foco, freia, Legenda, naTela, suave, type Pt, type Tomada } from "../cinema";
import { haQuanto, type Evento } from "../oficios/logs";
import { CenaPrometeu, T } from "./CenaPrometeu";
import { corDe, Fogo, NaMao, Prometeu } from "./Lutadores";
import { fichaDe, type Arena, type ArmaDoArsenal } from "./dados";

// O arsenal: cada arma na parede é uma LLM de verdade. Prometeu passa com o fogo e inspeciona algumas por visita, até
// ver todas; no fim, mexe na arma da última ação do log. Depois abre a arena para duas provas, e volta.

const ABRE = 84, VEZ = 84, POR_VISITA = 6, ACAO = 170;
export const ARS = ABRE + VEZ * POR_VISITA + ACAO, LUTAS = 2 * T.fim;
/** Quadro do Player em que a arena está no quadro `q` dela. */
export const realDaArena = (q: number) => Math.floor(q / LUTAS) * (ARS + LUTAS) + ARS + (q % LUTAS);
const GERAL = { x: 770, y: 165, z: 1 };
const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

const Arsenal: React.FC<{ f: number; visita: number; armas: ArmaDoArsenal[]; eventos: Evento[]; g: Guardiao | null; agora: number }> = ({ f, visita, armas: todas, eventos, g, agora }) => {
  // três prateleiras que se apertam para caber o arsenal inteiro
  const armas = todas, n = armas.length, COLS = Math.max(12, Math.ceil(n / 3)), DX = 912 / COLS, e = Math.min(1, DX / 76);
  const posA = (k: number): Pt => ({ x: 346 + DX * ((k % COLS) + 0.5), y: 76 + Math.floor(k / COLS) * 90 });
  const paradas = Array.from({ length: Math.min(n, POR_VISITA) }, (_, k) => (visita * POR_VISITA + k) % n);
  const acoes = eventos.filter((e) => e.desfecho !== "ronda" && e.desfecho !== "tarefa"), ev = acoes.length ? acoes[visita % acoes.length] : null, iEv = ev ? armas.findIndex((a) => a.modelo === ev.alvo) : -1;
  const ini = ABRE + paradas.length * VEZ, v = f < ABRE || f >= ini ? -1 : Math.floor((f - ABRE) / VEZ), tv = v >= 0 ? (f - ABRE) % VEZ : 0, noFim = f >= ini && ev !== null, tf = f - ini;
  const alvo = v >= 0 ? paradas[v] : noFim ? iEv : -1, A = alvo >= 0 ? posA(alvo) : { x: 800, y: 170 };
  const perto = (p: Pt, z: number) => ({ x: entre(770, p.x, 0.62), y: Math.max(128, Math.min(206, p.y + 6)), z });
  const tomadas: Tomada[] = [{ t: 0, ...GERAL }, { t: ABRE - 20, ...GERAL }, ...paradas.flatMap((q, k) => [{ t: ABRE + k * VEZ + 16, ...perto(posA(q), 1.5) }, { t: ABRE + (k + 1) * VEZ - 4, ...perto(posA(q), 1.56) }]), ...(noFim || ev ? [{ t: ini + 22, ...(iEv >= 0 ? perto(posA(iEv), 1.4) : GERAL) }, { t: ini + ACAO - 34, ...(iEv >= 0 ? perto(posA(iEv), 1.46) : GERAL) }] : []), { t: ARS - 6, ...GERAL }];
  const cam = camera(f, tomadas), zoom = Math.min(1, Math.max(0, (cam.z - 1) / 0.6)), chega = v >= 0 ? suave(fase(tv, 4, 22)) : noFim ? suave(fase(tf, 4, 26)) : 0, aponta = v >= 0 ? chega * (1 - suave(fase(tv, VEZ - 10, VEZ))) : chega * (1 - suave(fase(tf, ACAO - 30, ACAO)));
  const a = v >= 0 ? armas[paradas[v]] : null, trocou = noFim && tf > 74 && ev!.acao !== "";
  const texto = a ? fichaDe(a) : noFim ? (trocou ? ev!.acao : ev!.fato) : `O arsenal tem ${todas.length} armas. Cada arma é um modelo de IA local.`;
  const quem = a ? a.modelo : noFim ? (trocou ? "PROMETEU AGIU" : `LOG · ${haQuanto(ev!.quando, agora)}`) : "PROMETEU";
  const tl = a ? tv : noFim ? (trocou ? tf - 74 : tf) : f;
  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%">
      <defs><linearGradient id="ars-p" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2a1210" /><stop offset="1" stopColor="#5b2a1c" /></linearGradient><clipPath id="ars-tela"><rect x={-60} y={-60} width={1400} height={388} /></clipPath></defs>
      <g clipPath="url(#ars-tela)"><g transform={enquadra(cam)}>
        <rect x={-300} y={-200} width={1900} height={700} fill="url(#ars-p)" />
        {Array.from({ length: 48 }, (_, k) => <rect key={k} x={-60 + (k % 12) * 124 + (Math.floor(k / 12) % 2) * 60} y={-30 + Math.floor(k / 12) * 88} width={114} height={78} rx={4} fill="#fff" opacity={k % 3 ? 0.03 : 0.06} />)}
        {[326, 1262].map((x, k) => <g key={x} transform={`translate(${x} 120)`}><path d="M-9,46 L-5,0 H5 L9,46 Z" fill="#7a4a20" stroke={LINHA} strokeWidth={3} /><circle cy={-16} r={74 + Math.sin(f / 6 + k) * 5} fill="#fb923c" opacity={0.14} /><Fogo f={f} s={0.8} semente={k} /></g>)}
        {[0, 1, 2].map((r) => n > r * COLS ? <g key={r}><rect x={344} y={104 + r * 90} width={918} height={9} rx={3} fill="#8a5a2b" stroke={LINHA} strokeWidth={2.6} /></g> : null)}
        {armas.map((w, k) => {
          const p = posA(k), eu = k === alvo, s = eu ? 1 + chega * 0.3 * aponta : 1, batida = eu && noFim && tf > 66 && tf < 76;
          return (
            <g key={w.modelo} transform={`translate(${p.x} ${p.y})`}>
              {eu ? <circle cy={-10} r={46} fill="#fde047" opacity={0.34 * aponta} /> : null}
              <g transform={`translate(0 ${18 - (eu ? aponta * 8 : 0)}) rotate(${eu ? Math.sin(f / 7) * 9 * aponta : 0}) scale(${(w.arma === "lanca" ? 0.46 : w.arma === "cajado" || w.arma === "machado" || w.arma === "martelo" ? 0.58 : w.arma === "adaga" ? 0.82 : 0.66) * s})`}><NaMao a={w.arma} f={f + k * 9} puxa={0} /></g>
              {batida ? Array.from({ length: 8 }, (_, j) => <line key={j} x1={Math.cos(j * 0.785) * 20} y1={-10 + Math.sin(j * 0.785) * 20} x2={Math.cos(j * 0.785) * (24 + (tf - 66) * 4)} y2={-10 + Math.sin(j * 0.785) * (24 + (tf - 66) * 4)} stroke="#fde047" strokeWidth={4} strokeLinecap="round" />) : null}
              <g transform={`translate(0 41) scale(${e})`}><rect x={-37} y={-8} width={74} height={21} rx={3} fill="#fffaf0" stroke={eu ? OURO : LINHA} strokeWidth={eu ? 3 : 1.8} /><rect x={-37} y={-8} width={4} height={21} fill={corDe(w.modelo)} /><text x={2} y={0.5} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={Math.min(9.5, 64 / (Math.min(19, w.modelo.length) * 0.56))} fill={LINHA}>{curto(w.modelo, 19)}</text><text x={2} y={9.6} textAnchor="middle" fontFamily={SANS} fontWeight={800} fontSize={8} fill={w.nota === null ? "#57534e" : w.nota >= 75 ? "#15803d" : w.nota >= 50 ? "#b45309" : "#b91c1c"}>{w.nota === null ? "sem prova" : `${Math.round(w.nota)}%`}</text></g>
              {w.instalado ? <g transform="translate(29 -42)"><Fogo f={f} s={0.24} semente={k} /></g> : null}
            </g>
          );
        })}
      </g></g>
      <Foco id="ars-foco" p={alvo >= 0 ? naTela(cam, A) : { x: 770, y: 170 }} raio={entre(1000, 560, zoom)} forca={zoom * 0.6} />
      <clipPath id="ars-trib"><rect x={-60} y={-80} width={720} height={407} /></clipPath>
      <g clipPath="url(#ars-trib)"><g transform={`translate(${144 - zoom * 14} ${398 + zoom * 10}) scale(1.14)`}>
        <Prometeu f={f} a={{ mao: { x: entre(90, 142, aponta), y: entre(-150, alvo >= 0 ? Math.max(-240, Math.min(-150, -232 + A.y * 0.42)) : -180, aponta) + Math.sin(f / 12) * 4 }, maoE: { x: -66, y: -92 }, testa: aponta * 0.6, boca: tl < 60 ? 0.2 + 0.6 * Math.abs(Math.sin(f / 2.3) * Math.sin(f / 5.1)) : 0, inclina: aponta * 5, olhar: 1, chama: 1, feliz: (a?.nota ?? 0) >= 75 && tv > 40 }} />
      </g><rect x={-30} y={299} width={300} height={40} rx={3} fill="#a16f45" stroke={LINHA} strokeWidth={4} /></g>
      <Legenda quem={quem} cor={a ? corDe(a.modelo) : g?.cor ?? "#dc2626"} texto={texto} t={tl} />
      <g transform="translate(14 12)"><rect width={212} height={36} rx={6} fill="#d4a017" stroke={LINHA} strokeWidth={3} /><text x={12} y={17} fontFamily='"Press Start 2P", ui-monospace, monospace' fontSize={11} fill={LINHA}>PROMETEU</text><text x={12} y={30} fontFamily={SANS} fontSize={11} fontWeight={600} fill="#3b2412">{`arsenal: ${todas.length} LLMs${g && g.nota !== null ? ` · nota ${Math.round(g.nota)}%` : ""}`}</text></g>
      {f > ARS - 12 ? <rect width={1280} height={400} fill="#06030c" opacity={freia(fase(f, ARS - 12, ARS))} /> : null}
    </svg>
  );
};

/** Reveza arsenal e arena. Com luta ao vivo, de folga ou sem arsenal, fica só a arena. */
export const PalcoPrometeu: React.FC<{ g: Guardiao | null; arena: Arena; armas: ArmaDoArsenal[]; eventos: Evento[] }> = ({ g, arena, armas, eventos }) => {
  const f = useCurrentFrame();
  if (arena.aoVivo || armas.length === 0 || (g !== null && (g.pausado || !g.ativo))) return <CenaPrometeu g={g} arena={arena} />;
  const bloco = Math.floor(f / (ARS + LUTAS)), q = f % (ARS + LUTAS);
  return q < ARS ? <Arsenal f={q} visita={bloco} armas={armas} eventos={eventos} g={g} agora={Date.now() / 1000} /> : <CenaPrometeu g={g} arena={arena} quadro={bloco * LUTAS + q - ARS} />;
};
