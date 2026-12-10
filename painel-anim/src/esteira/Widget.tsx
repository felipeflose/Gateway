import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { useCurrentFrame } from "remotion";
import { ESTILOS } from "../FilaAoVivo";
import { CenaEsteira } from "./CenaEsteira";
import { daApi } from "./api";

const Animada: React.FC<any> = (p) => {
  const f = useCurrentFrame();
  const t = Math.max(0, Math.round(((Date.now() - p.t0) / 1000) * 30));
  return <CenaEsteira {...p.d} estilo={p.estilo} f={f} t={t} />;
};

const Widget: React.FC<{ api: (p: string) => Promise<any>; estiloInicial: string }> = ({ api, estiloInicial }) => {
  const [d, setD] = useState(() => daApi(null, Date.now() / 1000));
  const [estilo, setEstilo] = useState(estiloInicial);
  const [t0, setT0] = useState(Date.now() - 999000);

  const chave = useRef("");
  const player = useRef<PlayerRef>(null);
  const caixa = useRef<HTMLDivElement>(null);
  const naTela = useRef(true);

  useEffect(() => {
    const buscar = async () => {
      if (document.hidden || !location.hash.startsWith("#esteira")) return;
      try {
        const r = daApi(await api("/v1/admin/sdlc"), Date.now() / 1000);
        const k = r.chave + r.etapa;
        if (k !== chave.current) {
          chave.current = k;
          setT0(Date.now() - r.seg * 1000);
        }
        setD(r);
      } catch {
        // fica o último
      }
    };

    buscar();
    const id = setInterval(buscar, 3000);
    return () => clearInterval(id);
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

  return (
    <div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", margin: "0 0 8px" }}>
        <span style={{ fontSize: 12, color: "var(--muted)" }}>Estilo da animação</span>
        <select
          value={estilo}
          onChange={(e) => {
            setEstilo(e.target.value);
            try {
              localStorage.setItem("gw_esteira_estilo", e.target.value);
            } catch {}
          }}
          style={{ font: "inherit", padding: "4px 8px", borderRadius: 8 }}
        >
          {Object.entries(ESTILOS).map(([id, e]: any) => (
            <option key={id} value={id}>
              {e.nome}
            </option>
          ))}
        </select>
      </div>
      <div ref={caixa} style={{ borderRadius: 14, overflow: "hidden", border: "1px solid var(--line)", aspectRatio: "1280 / 620" }}>
        <Player
          ref={player}
          component={Animada}
          inputProps={{ d, estilo, t0 }}
          durationInFrames={30 * 60 * 60 * 6}
          fps={30}
          compositionWidth={1280}
          compositionHeight={620}
          style={{ width: "100%", height: "100%" }}
          autoPlay
          loop
          controls={false}
          clickToPlay={false}
          doubleClickToFullscreen={false}
          spaceKeyToPlayOrPause={false}
        />
      </div>
    </div>
  );
};

export function mount(el: HTMLElement, opts: { api: (path: string) => Promise<any> }): () => void {
  let estilo = "recorte-papel";
  try {
    estilo = localStorage.getItem("gw_esteira_estilo") || estilo;
  } catch {}

  const root = createRoot(el);
  root.render(<Widget api={opts.api} estiloInicial={estilo} />);
  return () => root.unmount();
};
