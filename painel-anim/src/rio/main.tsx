import React from "react";
import { createRoot } from "react-dom/client";
import { Player } from "@remotion/player";
import { H, Rio, W, type Dados } from "./Rio";

const FPS = 30;

export const mount = (el: HTMLElement, d: Dados) => {
  const raiz = createRoot(el);
  raiz.render(
    <Player component={Rio} inputProps={{ d }} durationInFrames={FPS * 3600} fps={FPS} compositionWidth={W} compositionHeight={H}
      style={{ width: "100%" }} autoPlay acknowledgeRemotionLicense />,
  );
  // saiu da aba do Jano: desmonta, para não animar escondido
  const vigia = setInterval(() => { if (!el.isConnected) { clearInterval(vigia); raiz.unmount(); } }, 2000);
};
