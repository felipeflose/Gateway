import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { FPS, H, W } from "./Palco";
import { cenaDaAba, guardiaoDe, olimpoDe, pilaresDe, redeDe, rotasDaCena, semideusesDe, ARENA, ARQUITETURA, INTERROGATORIOS, PANTEAO } from "./dados";
import { CenaGuardiao } from "./CenaGuardiao";
import { CenaOlimpo, CenaPanteao, CenaSemideuses } from "./CenasGerais";
import { CenaRede } from "./rede";
import { CenaSocrates } from "./socrates/CenaSocrates";
import { quadroDe } from "./socrates/dados";
import { CenaPrometeu } from "./prometeu/CenaPrometeu";
import { arenaDe } from "./prometeu/dados";

// Palco mitológico no topo de cada aba do painel, no formato da Fila de IA (Remotion Player).
// Montado uma vez fora do #view (o render das abas não encosta nele) e segue a aba pelo location.hash.
// Dados: o api() do painel guarda toda resposta de GET em window._gw[rota]; o palco lê desse cache e só pede sozinho
// o que faltar (no máximo a cada 2 min por rota, um pedido por vez). /v1/admin/panteao e /arquitetura são pesados.
// Fila de IA e Esteira já têm animação própria: lá o palco some.

type Api = (path: string) => Promise<unknown>;
type Dados = Record<string, unknown>;
type PropsRaiz = { aba: string; dados: Dados; carregando: boolean };

const abaDoHash = () => (location.hash || "#overview").slice(1).split("?")[0];
const CACHE_MS = 120000;
const cacheGw = () => ((window as unknown as { _gw?: Record<string, { t: number; d: unknown }> })._gw) || {};

/** A composição: escolhe a cena da aba e monta as props a partir dos dados das rotas dela. */
export const Raiz: React.FC<PropsRaiz> = ({ aba, dados, carregando }) => {
  const cena = cenaDaAba(aba);
  const pan = dados[PANTEAO] ?? null, arq = dados[ARQUITETURA] ?? null;
  const props = useMemo(() => {
    if (cena === null) return null;
    if (cena.tipo === "rede") return arq === null ? null : redeDe(arq);
    if (pan === null) return null;
    if (cena.tipo === "guardiao") return guardiaoDe(pan, cena.id);
    if (cena.tipo === "olimpo") return olimpoDe(pan);
    if (cena.tipo === "panteao") return olimpoDe(pan).guardioes;
    return semideusesDe(pan);
  }, [cena, pan, arq]);
  const pilares = useMemo(() => (arq === null ? [] : pilaresDe(arq)), [arq]);
  const casos = dados[INTERROGATORIOS] ?? null;
  const quadro = useMemo(() => quadroDe(casos), [casos]);
  const lutas = dados[ARENA] ?? null;
  const arena = useMemo(() => arenaDe(lutas), [lutas]);
  if (cena === null) return null;
  if (cena.tipo === "guardiao" && cena.id === "prometeu") return <CenaPrometeu g={(props as ReturnType<typeof guardiaoDe>) ?? null} arena={arena} />;
  if (cena.tipo === "guardiao" && cena.id === "socrates") return <CenaSocrates g={(props as ReturnType<typeof guardiaoDe>) ?? null} quadro={quadro} />;
  if (cena.tipo === "rede") { const r = props as ReturnType<typeof redeDe> | null; return <CenaRede rede={r?.rede ?? null} score={r?.score ?? null} />; }
  if (cena.tipo === "olimpo") return <CenaOlimpo o={pan === null ? null : (props as ReturnType<typeof olimpoDe>)} />;
  if (cena.tipo === "panteao") return <CenaPanteao guardioes={(props as ReturnType<typeof olimpoDe>["guardioes"]) ?? []} />;
  if (cena.tipo === "semideuses") return <CenaSemideuses lista={(props as ReturnType<typeof semideusesDe>) ?? []} />;
  return <CenaGuardiao g={(props as ReturnType<typeof guardiaoDe>) ?? null} carregando={carregando} pilares={pilares} />;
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
    const ultimo: Record<string, number> = {};
    const largada = Date.now() - CACHE_MS + 15000;
    const tick = () => {
      const cache = cacheGw();
      const novos: Dados = {};
      for (const [rota, c] of Object.entries(cache)) if (c && c.t !== visto[rota] && (rota === PANTEAO || rota === ARQUITETURA || rota === INTERROGATORIOS || rota === ARENA)) { visto[rota] = c.t; novos[rota] = c.d; }
      if (Object.keys(novos).length) { setDados((d) => ({ ...d, ...novos })); setCarregando(false); }
      if (document.hidden) return;
      for (const rota of rotasDaCena(cenaDaAba(abaDoHash()))) {
        const c = cache[rota];
        const velho = !c || Date.now() - c.t > CACHE_MS;
        if (velho && !pedindo[rota] && Date.now() - (ultimo[rota] ?? largada) > CACHE_MS) {
          pedindo[rota] = true; ultimo[rota] = Date.now();
          api(rota).catch(() => null).finally(() => { pedindo[rota] = false; if (vivo) setCarregando(false); });
        }
      }
    };
    tick();
    const id = window.setInterval(tick, 2000);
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
