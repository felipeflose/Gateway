import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { FPS, H, W } from "./Palco";
import { cenaDaAba, ehLog, guardiaoDe, guardiaoDoLog, logDe, olimpoDe, pilaresDe, redeDe, rotasDaCena, semideusesDe, rodandoDe, APPS, ARENA, ARQUITETURA, CURA, HERCULES, INTERROGATORIOS, IRIS, NOMES, PANTEAO, SDLC, SEMIDEUSES, TALOS, TARTARO, TARTARO_ERROS } from "./dados";
import { CenaOficio } from "./oficios/CenaOficio";
import { GERAIS, nomeDoEvento, OFICIOS } from "./oficios/gerais";
import { eventosDaEsteira, eventosDasApps, eventosDaObra, eventosDoAgente, eventosDoFeed, eventosDosSemideuses, intercala, type Evento } from "./oficios/logs";
import { CenaRede } from "./rede";
import { CenaSocrates } from "./socrates/CenaSocrates";
import { quadroDe } from "./socrates/dados";
import { PalcoPrometeu } from "./prometeu/Arsenal";
import { arenaDe, arsenalDe } from "./prometeu/dados";
import { CenaTartaro } from "./tartaro/CenaTartaro";
import { abismoDe } from "./tartaro/dados";
import { CenaCura } from "./cura/CenaCura";
import { consultaDe } from "./cura/dados";
import { CenaHercules } from "./hercules/CenaHercules";
import { lutaDe } from "./hercules/dados";
import { CenaIris } from "./iris/CenaIris";
import { cenaIrisDe } from "./iris/dados";
import { CenaTalos } from "./talos/CenaTalos";
import { cenaTalosDe } from "./talos/dados";
import { CenaEsteira } from "./esteira/CenaEsteira";
import { cenaEsteiraDe } from "./esteira/dados";

// Palco mitológico no topo de cada aba do painel, no formato da Fila de IA (Remotion Player).
// Montado uma vez fora do #view (o render das abas não encosta nele) e segue a aba pelo location.hash.
// Dados: o api() do painel guarda toda resposta de GET em window._gw[rota]; o palco lê desse cache e só pede sozinho
// o que faltar (no máximo a cada 2 min por rota, um pedido por vez). /v1/admin/panteao e /arquitetura são pesados.
// A Fila de IA já tem animação própria: lá o palco some.

type Api = (path: string) => Promise<unknown>;
type Dados = Record<string, unknown>;
type PropsRaiz = { aba: string; dados: Dados; carregando: boolean };

const abaDoHash = () => (location.hash || "#overview").slice(1).split("?")[0];
const CACHE_MS = 120000;
const LOG_MS = 4000, APPS_MS = 2000;                // log rápido: relê a cada 4 s (ou 10x o tempo que a rota levou)
const cacheGw = () => ((window as unknown as { _gw?: Record<string, { t: number; d: unknown }> })._gw) || {};

/** A composição: escolhe a cena da aba e monta as props a partir dos dados das rotas dela. */
export const Raiz: React.FC<PropsRaiz> = ({ aba, dados }) => {
  const cena = cenaDaAba(aba), id = cena?.tipo === "guardiao" ? cena.id : "";
  const pan = dados[PANTEAO] ?? null, arq = dados[ARQUITETURA] ?? null, semi = dados[SEMIDEUSES] ?? null, log = id ? dados[logDe(id)] ?? null : null;
  const g = useMemo(() => (id ? guardiaoDoLog(log, id) ?? (pan === null ? null : guardiaoDe(pan, id)) : null), [id, log, pan]);
  const lista = useMemo(() => semideusesDe(semi ?? pan), [semi, pan]);
  const apps = useMemo(() => lista.map((s) => s.app).filter((a) => a !== "esteira-demo"), [lista]);
  const ol = useMemo(() => olimpoDe(pan), [pan]);
  const pilares = useMemo(() => pilaresDe(arq), [arq]);
  const sdlc = dados[SDLC] ?? null, rede = useMemo(() => redeDe(arq).rede, [arq]);
  const daObra = useMemo(() => eventosDaObra(rede?.nos ?? [], rede?.ligacoes ?? []), [rede]);
  // só muda de objeto quando alguma app muda de estado: senão a cena recomeçaria a cada leitura
  const vivas = JSON.stringify(rodandoDe(dados[APPS] ?? null)), rodando = useMemo(() => JSON.parse(vivas) as Record<string, boolean | null>, [vivas]);
  const eventos = useMemo(() => (cena === null || cena.tipo === "rede" || cena.tipo === "tartaro" ? [] : cena.tipo === "guardiao" ? intercala(id === "atlas" ? eventosDaEsteira(sdlc) : id === "arquimedes" ? daObra : [], id === "argos" ? [...eventosDasApps(rodando), ...eventosDoAgente(id, log, pan)] : eventosDoAgente(id, log, pan)) : cena.tipo === "semideuses" ? eventosDosSemideuses(semi ?? pan) : eventosDoFeed(pan)), [cena, id, log, pan, semi, sdlc, daObra, rodando]);
  const casos = dados[INTERROGATORIOS] ?? null, quadro = useMemo(() => quadroDe(casos), [casos]);
  const lutas = dados[ARENA] ?? null, arena = useMemo(() => arenaDe(lutas), [lutas]), armas = useMemo(() => arsenalDe(lutas, log), [lutas, log]);
  const resumo = dados[TARTARO] ?? null, erros = dados[TARTARO_ERROS] ?? null, abismo = useMemo(() => abismoDe(resumo, erros, Date.now() / 1000), [resumo, erros]);
  const estadoCura = dados[CURA] ?? null, consulta = useMemo(() => consultaDe(estadoCura, Date.now() / 1000), [estadoCura]);
  const estadoHer = dados[HERCULES] ?? null, luta = useMemo(() => lutaDe(estadoHer, Date.now() / 1000), [estadoHer]);
  const estadoIris = dados[IRIS] ?? null, irisDados = useMemo(() => cenaIrisDe(estadoIris, Date.now() / 1000), [estadoIris]);
  const estadoTalos = dados[TALOS] ?? null, talos = useMemo(() => cenaTalosDe(estadoTalos), [estadoTalos]);
  const esteira = useMemo(() => cenaEsteiraDe(sdlc, Date.now() / 1000), [sdlc]);
  if (cena === null) return null;
  if (cena.tipo === "esteira") return sdlc === null ? null : <CenaEsteira key="esteira" d={esteira} />;
  if (cena.tipo === "talos") return estadoTalos === null ? null : <CenaTalos key="talos" t={talos} />;
  if (cena.tipo === "iris") return estadoIris === null ? null : <CenaIris key="iris" i={irisDados} />;
  if (cena.tipo === "hercules") return estadoHer === null ? null : <CenaHercules key="hercules" l={luta} />;
  if (cena.tipo === "cura") return estadoCura === null ? null : <CenaCura key="cura" c={consulta} />;
  if (cena.tipo === "tartaro") return resumo === null && erros === null ? null : <CenaTartaro key="tartaro" ab={abismo} armas={armas} />;
  if (cena.tipo === "rede") { const r = arq === null ? null : redeDe(arq); return <CenaRede rede={r?.rede ?? null} score={r?.score ?? null} />; }
  if (id === "prometeu") return <PalcoPrometeu g={g} arena={arena} armas={armas} eventos={eventos} />;
  if (id === "socrates") return <CenaSocrates g={g} quadro={quadro} />;
  // key: cada cena tem o seu roteiro; trocar de aba começa do zero
  if (cena.tipo === "guardiao") return <CenaOficio key={id} o={OFICIOS[id]} g={g} eventos={eventos} apps={apps} nome={g?.nome ?? NOMES[id]} bruto={id === "arquimedes" ? { pilares, nos: rede?.nos, ligacoes: rede?.ligacoes } : id === "atlas" ? { sdlc } : id === "argos" ? { ...(log as object | null), rodando } : log} />;
  if (cena.tipo === "semideuses") return <CenaOficio key="semideuses" o={GERAIS.semideuses} g={null} eventos={eventos} apps={apps} nome="Semideuses" bruto={{ lista }} nomeDe={(e) => (e.app ? `${lista.find((s) => s.app === e.app)?.nome ?? "Herói"}, de ${e.app}` : "Os heróis")} corDe={(e) => lista.find((s) => s.app === e.app)?.cor ?? "#b45309"} />;
  const gs = ol.guardioes, corDe = (e: Evento) => gs.find((x) => x.id === e.agente)?.cor ?? "#b45309";
  return <CenaOficio key={cena.tipo} o={GERAIS[cena.tipo]} g={null} eventos={eventos} apps={apps} nome={cena.tipo === "olimpo" ? "Zeus no Olimpo" : "Panteão"} bruto={ol} nomeDe={nomeDoEvento(gs)} corDe={corDe} />;
};

const Widget: React.FC<{ api: Api; caixa: HTMLElement }> = ({ api, caixa }) => {
  const [aba, setAba] = useState(abaDoHash);
  const [dados, setDados] = useState<Dados>({});
  const [carregando, setCarregando] = useState(true);
  const player = useRef<PlayerRef>(null);
  const naTela = useRef(true);
  const temCena = cenaDaAba(aba) !== null;

  // segue a aba (o go() do painel muda o hash)
  useEffect(() => {
    const f = () => setAba(abaDoHash());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);

  // some nas abas que já têm animação própria
  useEffect(() => { caixa.style.display = temCena ? "" : "none"; }, [caixa, temCena]);

  // dados: lê o cache do painel a cada 2 s; pede sozinho só a rota que ninguém pediu há 2 min (espera 15 s na largada)
  useEffect(() => {
    let vivo = true;
    const visto: Record<string, number> = {}, pedindo: Record<string, boolean> = {};
    const ultimo: Record<string, number> = {}, demora: Record<string, number> = {};
    const largada = Date.now() - CACHE_MS + 15000;
    const tick = () => {
      const cache = cacheGw();
      const novos: Dados = {};
      for (const [rota, c] of Object.entries(cache)) if (c && c.t !== visto[rota] && (rota === PANTEAO || rota === ARQUITETURA || rota === INTERROGATORIOS || rota === ARENA || rota === TARTARO_ERROS || rota === CURA || rota === HERCULES || rota === APPS || ehLog(rota))) { visto[rota] = c.t; novos[rota] = c.d; }
      if (Object.keys(novos).length) { setDados((d) => ({ ...d, ...novos })); setCarregando(false); }
      if (document.hidden) return;
      for (const rota of rotasDaCena(cenaDaAba(abaDoHash()))) {
        const c = cache[rota], espera = ehLog(rota) || rota === APPS ? Math.min(CACHE_MS, Math.max(rota === APPS ? APPS_MS : LOG_MS, 10 * (demora[rota] ?? 0))) : CACHE_MS;
        const velho = !c || Date.now() - c.t > espera;
        if (velho && !pedindo[rota] && Date.now() - (ultimo[rota] ?? (ehLog(rota) || rota === APPS || rota === TARTARO_ERROS ? 0 : largada)) > espera) {
          const ini = Date.now();
          pedindo[rota] = true; ultimo[rota] = ini;
          api(rota).catch(() => null).finally(() => { pedindo[rota] = false; demora[rota] = Date.now() - ini; if (vivo) setCarregando(false); });
        }
      }
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => { vivo = false; window.clearInterval(id); };
  }, [api]);

  // economia igual à da Fila: só roda visível e na tela; "reduzir movimento" fica parado
  useEffect(() => {
    const reduzir = typeof matchMedia === "function" ? matchMedia("(prefers-reduced-motion: reduce)") : null;
    const ajustar = () => {
      const p = player.current;
      if (!p) return;
      if (reduzir?.matches) { if (p.isPlaying()) p.pause(); return; }
      const rodar = !document.hidden && naTela.current && cenaDaAba(abaDoHash()) !== null;
      if (rodar && !p.isPlaying()) p.play(); else if (!rodar && p.isPlaying()) p.pause();
    };
    const io = typeof IntersectionObserver === "undefined" ? null
      : new IntersectionObserver(([e]) => { naTela.current = e.isIntersecting; ajustar(); });
    io?.observe(caixa);
    document.addEventListener("visibilitychange", ajustar);
    window.addEventListener("hashchange", ajustar);
    const id = window.setInterval(ajustar, 1000);
    return () => { io?.disconnect(); document.removeEventListener("visibilitychange", ajustar); window.removeEventListener("hashchange", ajustar); window.clearInterval(id); };
  }, [caixa]);

  return (
    <div role="img" aria-label="Animação do guardião desta aba" style={{ width: "100%", aspectRatio: `${W} / ${H}`, borderRadius: 14, overflow: "hidden", border: "1px solid var(--line, #e4e7ec)" }}>
      <Player
        ref={player}
        component={Raiz}
        inputProps={{ aba, dados, carregando }}
        durationInFrames={FPS * 60 * 60 * 6}
        fps={FPS}
        compositionWidth={W}
        compositionHeight={H}
        style={{ width: "100%", height: "100%" }}
        autoPlay
        loop
        // sem som: senão o Player espera o AudioContext, que só libera depois de um clique, e a cena fica parada
        initiallyMuted
        numberOfSharedAudioTags={0}
        controls={false}
        clickToPlay={false}
        doubleClickToFullscreen={false}
        spaceKeyToPlayOrPause={false}
      />
    </div>
  );
};

export const mount = (el: HTMLElement, opts: { api: Api }) => {
  const root = createRoot(el);
  root.render(<Widget api={opts.api} caixa={el} />);
  return () => root.unmount();
};
