// Os modelos são as armas (Felipe, 30/12/2026): o Prometeu as testa, os deuses e agentes as empunham.
import React from "react";
import { random } from "remotion";

const L = { stroke: "#1b1408", strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;
export const matiz = (m: string) => Math.floor(random(m.split(":")[0]) * 360);

// a forma sai do nome da arma no arsenal ("Espada de Aço Celeste", "Arco de Ítaca"…)
const FORMAS: [RegExp, string][] = [
  [/^(adaga|estilete|punhal|agulha)/i, "adaga"], [/^(arco|flecha|funda|dardo)/i, "arco"], [/^(lança|arpão)/i, "lanca"],
  [/^(tridente|alabarda)/i, "tridente"], [/^(clava|maça|picareta|martelo|catapulta)/i, "martelo"], [/^(égide|escudo)/i, "escudo"],
  [/^(cajado|oráculo|lanterna|bússola|trombeta)/i, "cajado"], [/^(raio|faísca|centelha|fagulha|micro)/i, "raio"],
];
export const formaDe = (nome: string) => FORMAS.find(([r]) => r.test(nome))?.[1] || "espada";

/** A arma deitada, apontando para a direita, com o punho na origem. */
export const Arma: React.FC<{ nome: string; modelo: string; cinza?: boolean }> = ({ nome, modelo, cinza }) => {
  const cor = cinza ? "#9fb4c7" : `hsl(${matiz(modelo)},68%,52%)`, metal = cinza ? "#c3ced9" : "#e9eef5", bronze = cinza ? "#a9b7c6" : "#d6a43f";
  const cabo = (de: number, ate: number) => <path d={`M${de},0 H${ate}`} {...L} stroke="#7a4f2b" strokeWidth={10} />;
  const f = formaDe(nome);
  return (
    <g opacity={cinza ? 0.65 : 1}>
      {f === "espada" && <>{cabo(-28, 4)}<path d="M8,-11 L96,-7 L118,0 L96,7 L8,11 Z" fill={metal} {...L} /><path d="M14,0 H92" stroke={cor} strokeWidth={5} /><path d="M2,-24 h11 v48 h-11 Z" fill={bronze} {...L} /><circle cx={-32} r={8} fill={cor} {...L} /></>}
      {f === "adaga" && <>{cabo(-22, 2)}<path d="M8,-9 Q50,-14 72,0 Q50,10 8,9 Z" fill={metal} {...L} /><path d="M12,0 H50" stroke={cor} strokeWidth={4} /><path d="M3,-17 h8 v34 h-8 Z" fill={bronze} {...L} /><circle cx={-25} r={7} fill={cor} {...L} /></>}
      {f === "arco" && <><path d="M10,-58 Q66,0 10,58" fill="none" stroke="#1b1408" strokeWidth={14} strokeLinecap="round" /><path d="M10,-58 Q66,0 10,58" fill="none" stroke={bronze} strokeWidth={9} strokeLinecap="round" /><path d="M10,-58 L-6,0 L10,58" fill="none" stroke={metal} strokeWidth={2} />{cabo(-6, 82)}<path d="M82,-10 L106,0 L82,10 Z" fill={cor} {...L} /></>}
      {(f === "lanca" || f === "tridente") && <>{cabo(-60, 82)}{f === "lanca" ? <path d="M80,-13 L122,0 L80,13 Z" fill={metal} {...L} /> : <path d="M78,-26 H118 M78,0 H126 M78,26 H118 M78,-26 V26" fill="none" {...L} stroke={metal} strokeWidth={8} />}<path d="M64,-9 h12 v18 h-12 Z" fill={cor} {...L} /></>}
      {f === "martelo" && <>{cabo(-30, 68)}<path d="M60,-30 L104,-34 L108,34 L60,30 Z" fill={bronze} {...L} /><path d="M70,-22 V22 M94,-24 V24" stroke={cor} strokeWidth={6} /></>}
      {f === "escudo" && <><circle cx={44} r={44} fill={bronze} {...L} /><circle cx={44} r={31} fill={cor} {...L} strokeWidth={2} /><circle cx={44} r={11} fill={metal} {...L} /></>}
      {f === "cajado" && <>{cabo(-50, 80)}<circle cx={96} r={21} fill={cor} {...L} /><circle cx={96} r={9} fill="#fff6c8" /></>}
      {f === "raio" && <path d="M-30,-6 L28,-26 L20,-6 L70,-20 L56,0 L112,-4 L34,24 L44,6 L-4,20 L8,2 Z" fill="#ffd94d" {...L} />}
    </g>
  );
};

/** Quem empunha: o retrato do deus ou agente sobre a túnica, com a arma na mão. */
export const Portador: React.FC<{ rosto: string; id: string; lanca?: number; children?: React.ReactNode }> = ({ rosto, id, lanca = 0, children }) => (
  <g>
    <path d="M-16,30 L-20,64 M12,30 L18,64" {...L} stroke="#a9744f" strokeWidth={11} />
    <path d="M-26,-30 L22,-30 L34,36 L-36,36 Z" fill="#efe4c4" {...L} />
    <path d="M-26,-30 L30,36" stroke="#9c2f27" strokeWidth={11} />
    <clipPath id={id}><circle cx={-2} cy={-58} r={31} /></clipPath>
    <image href={rosto} x={-33} y={-89} width={62} height={62} preserveAspectRatio="xMidYMid slice" clipPath={`url(#${id})`} />
    <circle cx={-2} cy={-58} r={31} fill="none" stroke="#e8b84b" strokeWidth={4} />
    <g transform={`translate(${30 + lanca},-4)`}>{children}</g>
    <circle cx={30 + lanca} cy={-4} r={9} fill="#d9a577" {...L} />
  </g>
);
