import React from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { CABEM, DURA, H, LIMBOS, Rio, W, type Dados, type Evento, type Nascido, type Viagem } from "./Rio";

const FPS = 30;
type Mar = { viagem?: Viagem; antes: Evento[]; cais: number };

// o barco só sai de Ítaca: quem está no cais embarca; o que o log trouxer no meio da viagem espera a volta
const Tela: React.FC<{ d: Dados; buscar?: () => Promise<Evento[]>; ver?: () => Promise<Dados["ambientes"]> }> = ({ d, buscar, ver }) => {
  const [ambientes, setAmbientes] = React.useState(d.ambientes);
  const player = React.useRef<PlayerRef>(null);
  const [mar, setMar] = React.useState<Mar>({ antes: [], cais: 0 });
  const [nascidos, setNascidos] = React.useState<Nascido[]>([]);
  React.useEffect(() => {
    if (!buscar) return;
    let primeira = true, cais: Evento[] = [], atual: Viagem | undefined, antes: Evento[] = [];
    const vistos = new Set<string>();
    const zarpar = () => {
      const agora = player.current?.getCurrentFrame() ?? 0;
      if ((!atual || agora >= atual.ini + DURA) && cais.length) {
        antes = [...antes, ...(atual?.passageiros ?? [])].slice(-60);
        atual = { ini: agora, passageiros: cais.slice(0, CABEM) };
        cais = cais.slice(CABEM);
      }
      setMar({ viagem: atual, antes, cais: cais.length });
    };
    const ler = async () => {
      ver?.().then(setAmbientes).catch(() => {});
      try {
        let novos = (await buscar()).filter((e) => !vistos.has(e.id));
        novos.forEach((e) => vistos.add(e.id));
        if (primeira) novos = novos.slice(-CABEM);
        primeira = false;
        // quem nasce ou sai da rota (Elísios, Cila, Hades) vai na hora: não embarca nem espera o barco
        const agora = player.current?.getCurrentFrame() ?? 0;
        const fora = (e: Evento) => !e.de || e.para in LIMBOS;
        const berco = novos.filter(fora).map((e) => ({ id: e.id, chegou: agora, de: e.de, para: e.para }));
        if (berco.length) setNascidos((n) => [...n, ...berco].slice(-60));
        cais = [...cais, ...novos.filter((e) => !fora(e))];
        zarpar();
      } catch { /* sem resposta: tenta na próxima */ }
    };
    ler();
    const relogio = setInterval(zarpar, 1000), leitura = setInterval(ler, 10000);
    return () => { clearInterval(relogio); clearInterval(leitura); };
  }, []);
  return <Player ref={player} component={Rio} inputProps={{ d: { ...d, ambientes }, ...mar, nascidos }} durationInFrames={FPS * 3600 * 12} fps={FPS}
    compositionWidth={W} compositionHeight={H} style={{ width: "100%" }} autoPlay acknowledgeRemotionLicense />;
};

export const mount = (el: HTMLElement, d: Dados, buscar?: () => Promise<Evento[]>, ver?: () => Promise<Dados["ambientes"]>) => {
  const raiz = createRoot(el);
  raiz.render(<Tela d={d} buscar={buscar} ver={ver} />);
  // saiu da aba do Jano: desmonta, para não animar escondido
  const vigia = setInterval(() => { if (!el.isConnected) { clearInterval(vigia); raiz.unmount(); } }, 2000);
};
