import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { useCurrentFrame } from "remotion";
import { DashboardReal } from "./DashboardReal";

const Animada: React.FC<any> = (p) => {
  const f = useCurrentFrame();
  const t = Math.max(0, Math.round(((Date.now() - p.t0) / 1000) * 30));
  return <DashboardReal {...p.raw} f={f} t={t} />;
};

const LoadingScreen: React.FC = () => (
  <div style={{ 
    display: "flex", 
    flexDirection: "column", 
    alignItems: "center", 
    justifyContent: "center", 
    height: "100%", 
    width: "100%",
    background: "#0d1117",
    color: "#8b949e",
    fontFamily: "'JetBrains Mono', monospace",
    gap: 16
  }}>
    <div style={{ fontSize: 18 }}>Carregando dados da esteira...</div>
    <div style={{ 
      width: 60, height: 60, border: "3 solid #30363d", borderTopColor: "#10b981", 
      borderRadius: "50%", animation: "spin 1s linear infinite" 
    }} />
    <style jsx>{`
      @keyframes spin { to { transform: rotate(360deg); } }
    `}</style>
  </div>
);

const Widget: React.FC<{ api: (p: string) => Promise<any> }> = ({ api }) => {
  const [raw, setRaw] = useState<any>(null);
  const [t0, setT0] = useState(Date.now() - 999000);

  const chave = useRef("");
  const player = useRef<any>(null);
  const caixa = useRef<HTMLDivElement>(null);
  const naTela = useRef(true);

  useEffect(() => {
    let mounted = true;
    
    const buscar = async () => {
      if (document.hidden || !location.hash.startsWith("#esteira")) return;
      try {
        const r = await api("/v1/admin/sdlc");
        const k = r.agora?.alvo + r.agora?.etapa;
        if (k !== chave.current) {
          chave.current = k;
          setT0(Date.now() - (r.agora?.seg ?? 0) * 1000);
        }
        if (mounted) setRaw(r);
      } catch (e) {
        console.error("Erro ao buscar dados da esteira:", e);
      }
    };

    buscar();
    const id = setInterval(buscar, 2000);
    return () => { mounted = false; clearInterval(id); };
  }, [api]);

  useEffect(() => {
    const ajustar = () => {
      const p = player.current;
      if (!p) return;
      const rodar = !document.hidden && naTela.current && location.hash.startsWith("#esteira");
      if (rodar && !p.isPlaying()) p.play();
      else if (!rodar && p.isPlaying()) p.pause();
    };

    const observer = new IntersectionObserver(([e]) => {
      naTela.current = e.isIntersecting;
      ajustar();
    });

    if (caixa.current) {
      observer.observe(caixa.current);
    }

    document.addEventListener("visibilitychange", ajustar);
    window.addEventListener("hashchange", ajustar);
    const id = setInterval(ajustar, 1000);

    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", ajustar);
      window.removeEventListener("hashchange", ajustar);
      clearInterval(id);
    };
  }, []);

  const playerRef = useRef<any>(null);
  const caixaRef = useRef<HTMLDivElement>(null);
  const naTelaRef = useRef(true);

  // Sync refs
  useEffect(() => { player.current = playerRef.current; }, [playerRef.current]);
  useEffect(() => { caixa.current = caixaRef.current; }, [caixaRef.current]);
  useEffect(() => { naTela.current = naTelaRef.current; }, [naTelaRef.current]);

  return (
    <div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", margin: "0 0 8px" }}>
        <span style={{ fontSize: 12, color: "var(--muted)" }}>Dashboard Real — Esteira SDLC</span>
        <span style={{ fontSize: 11, color: "#10b981", fontFamily: "monospace" }}>LIVE</span>
      </div>
      <div ref={caixaRef} style={{ borderRadius: 8, overflow: "hidden", border: "1px solid #30363d", aspectRatio: "1400 / 1400", background: "#0d1117" }}>
        {raw ? (
          <Player
            key={raw?.agora?.alvo + raw?.agora?.etapa}
            ref={playerRef}
            component={Animada}
            inputProps={{ raw, t0 }}
            durationInFrames={30 * 60 * 60 * 6}
            fps={30}
            compositionWidth={1400}
            compositionHeight={1400}
            style={{ width: "100%", height: "100%" }}
            autoPlay
            loop
            controls={false}
            clickToPlay={false}
            doubleClickToFullscreen={false}
            spaceKeyToPlayOrPause={false}
          />
        ) : (
          <LoadingScreen />
        )}
      </div>
    </div>
  );
};

export function mount(el: HTMLElement, opts: { api: (path: string) => Promise<any> }): () => void {
  const root = createRoot(el);
  root.render(<Widget api={opts.api} />);
  return () => root.unmount();
}