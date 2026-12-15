import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { FPS, H, W } from "./Palco";
import { cenaDaAba, guardiaoDe, olimpoDe, semideusesDe } from "./dados";
import { CenaGuardiao } from "./CenaGuardiao";
import { CenaOlimpo, CenaPanteao, CenaSemideuses } from "./CenasGerais";

// Palco mitológico no topo de cada aba do painel, no formato da Fila de IA (Remotion Player).
// Montado uma vez fora do #view (o render das abas não encosta nele) e segue a aba pelo location.hash.
// Dados: a última resposta do /v1/admin/panteao que o painel já pediu (window._panteao); pede sozinho no máximo a cada 2 min.
// Fila de IA e Esteira já têm animação própria: lá o palco some.

type Api = (path: string) => Promise<unknown>;
type PropsRaiz = { aba: string; pan: unknown; carregando: boolean };

const abaDoHash = () => (location.hash || "#overview").slice(1).split("?")[0];
const CACHE_MS = 120000;

/** A composição: escolhe a cena da aba e monta as props a partir do panteão. */
export const Raiz: React.FC<PropsRaiz> = ({ aba, pan, carregando }) => {
  const cena = cenaDaAba(aba);
  const props = useMemo(() => {
    if (cena === null || pan === null) return null;
    if (cena.tipo === "guardiao") return guardiaoDe(pan, cena.id);
    if (cena.tipo === "olimpo") return olimpoDe(pan);
    if (cena.tipo === "panteao") return olimpoDe(pan).guardioes;
    return semideusesDe(pan);
  }, [cena, pan]);
  if (cena === null) return null;
  if (cena.tipo === "olimpo") return <CenaOlimpo o={pan === null ? null : (props as ReturnType<typeof olimpoDe>)} />;
  if (cena.tipo === "panteao") return <CenaPanteao guardioes={(props as ReturnType<typeof olimpoDe>["guardioes"]) ?? []} />;
  if (cena.tipo === "semideuses") return <CenaSemideuses lista={(props as ReturnType<typeof semideusesDe>) ?? []} />;
  return <CenaGuardiao g={(props as ReturnType<typeof guardiaoDe>) ?? null} carregando={carregando} />;
};

const Widget: React.FC<{ api: Api; caixa: HTMLElement }> = ({ api, caixa }) => {
  const [aba, setAba] = useState(abaDoHash);
  const [pan, setPan] = useState<unknown>(null);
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

  // dados do panteão: o /v1/admin/panteao é pesado (5 a 60 s). As abas dos guardiões já o pedem; o api() do painel guarda
  // a resposta em window._panteao e o palco só lê esse cache. Pede sozinho só se ninguém pediu há 2 min, um pedido por vez.
  useEffect(() => {
    let vivo = true;
    // espera 15 s pelo cache antes do primeiro pedido próprio (nas abas dos guardiões o painel já pede)
    let visto = 0, pedindo = false, ultimoPedido = Date.now() - CACHE_MS + 15000;
    const tick = () => {
      const c = (window as unknown as { _panteao?: { t: number; d: unknown } })._panteao;
      if (c && c.t !== visto) { visto = c.t; setPan(c.d); setCarregando(false); }
      const velho = !c || Date.now() - c.t > CACHE_MS;
      if (velho && !pedindo && !document.hidden && cenaDaAba(abaDoHash()) !== null && Date.now() - ultimoPedido > CACHE_MS) {
        pedindo = true; ultimoPedido = Date.now();
        api("/v1/admin/panteao").catch(() => null).finally(() => { pedindo = false; if (vivo) setCarregando(false); });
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
        inputProps={{ aba, pan, carregando }}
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
