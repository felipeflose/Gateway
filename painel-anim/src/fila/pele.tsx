import React from "react";

// "Pele" dos personagens: o mesmo desenho dos bonequinhos (e do Cérbero) passa por um filtro SVG do estilo
// escolhido no painel, para eles mudarem junto com o fundo (pedido do Felipe, 10/12/2026).
// Use: <g filter={pele(estilo)}>…</g>, com <PeleDefs /> uma vez dentro do <svg>.

const ids: Record<string, string> = {
  "recorte-papel": "pele-recorte", massinha: "pele-massinha", blocos: "pele-blocos", "anime-90": "pele-anime",
  "cartaz-antigo": "pele-cartaz", maquete: "pele-maquete", "animacao-3d": "pele-3d",
};
export const pele = (estilo: string) => (ids[estilo] ? `url(#${ids[estilo]})` : undefined);
/** dentro da janela tem texto (código, prancheta): só as peles que não entortam nem pixelam letra */
export const peleJanela = (estilo: string) => (["recorte-papel", "anime-90", "animacao-3d", "maquete"].includes(estilo) ? pele(estilo) : undefined);

// sombra projetada, comum a vários estilos (entra no <feMerge> por baixo do personagem)
const Sombra: React.FC<{ dx: number; dy: number; blur: number; cor: string; op: number; nome?: string }> = ({ dx, dy, blur, cor, op, nome = "sombra" }) => (
  <>
    <feOffset in="SourceAlpha" dx={dx} dy={dy} result="so" />
    <feGaussianBlur in="so" stdDeviation={blur} result="sb" />
    <feFlood floodColor={cor} floodOpacity={op} />
    <feComposite in2="sb" operator="in" result={nome} />
  </>
);
const R = { x: "-25%", y: "-20%", width: "150%", height: "145%" };   // margem para contorno e sombra

export const PeleDefs: React.FC = () => (
  <defs>
    {/* recorte de papel: borda branca de tesoura, sombra de papel colado por cima */}
    <filter id="pele-recorte" {...R}>
      <feMorphology in="SourceAlpha" operator="dilate" radius={3.5} result="d" />
      <feFlood floodColor="#fffaf0" />
      <feComposite in2="d" operator="in" result="borda" />
      <feOffset in="d" dx={2} dy={5} result="so" /><feGaussianBlur in="so" stdDeviation={3} result="sb" />
      <feFlood floodColor="#1b2833" floodOpacity={0.35} /><feComposite in2="sb" operator="in" result="sombra" />
      <feMerge><feMergeNode in="sombra" /><feMergeNode in="borda" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>

    {/* massinha: contorno mole (deslocado), cantos arredondados e brilho de argila */}
    <filter id="pele-massinha" {...R}>
      <feTurbulence type="fractalNoise" baseFrequency={0.035} numOctaves={2} seed={4} result="t" />
      <feDisplacementMap in="SourceGraphic" in2="t" scale={7} xChannelSelector="R" yChannelSelector="G" result="w" />
      <feGaussianBlur in="w" stdDeviation={0.8} result="wb" />
      <feGaussianBlur in="wb" stdDeviation={4} result="a" />
      <feSpecularLighting in="a" surfaceScale={5} specularConstant={0.75} specularExponent={16} lightingColor="#ffffff" result="sp">
        <feDistantLight azimuth={225} elevation={48} />
      </feSpecularLighting>
      <feComposite in="sp" in2="wb" operator="in" result="spc" />
      <feComposite in="wb" in2="spc" operator="arithmetic" k2={1} k3={0.5} result="clay" />
      <Sombra dx={3} dy={7} blur={4} cor="#3b2412" op={0.35} />
      <feMerge><feMergeNode in="sombra" /><feMergeNode in="clay" /></feMerge>
    </filter>

    {/* blocos: pixelado em blocos de 6 px, contorno preto grosso */}
    <filter id="pele-blocos" {...R}>
      <feFlood x={2} y={2} width={2} height={2} floodColor="#000" />
      <feComposite width={6} height={6} />
      <feTile result="grade" />
      <feComposite in="SourceGraphic" in2="grade" operator="in" />
      <feMorphology operator="dilate" radius={3} result="px" />
      <feMorphology in="px" operator="dilate" radius={2.5} result="d" />
      <feFlood floodColor="#111" /><feComposite in2="d" operator="in" result="borda" />
      <feMerge><feMergeNode in="borda" /><feMergeNode in="px" /></feMerge>
    </filter>

    {/* anime 90: cor chapada (poucos tons), traço escuro grosso e luz de recorte no alto */}
    <filter id="pele-anime" {...R}>
      <feColorMatrix in="SourceGraphic" type="saturate" values="1.35" result="sat" />
      <feComponentTransfer in="sat" result="cel">
        <feFuncR type="discrete" tableValues="0.05 0.3 0.55 0.8 1" />
        <feFuncG type="discrete" tableValues="0.05 0.3 0.55 0.8 1" />
        <feFuncB type="discrete" tableValues="0.1 0.35 0.6 0.85 1" />
      </feComponentTransfer>
      <feMorphology in="SourceAlpha" operator="dilate" radius={2.6} result="d" />
      <feFlood floodColor="#0b0d24" /><feComposite in2="d" operator="in" result="traco" />
      <feOffset in="SourceAlpha" dx={3} dy={3} result="desl" />
      <feComposite in="SourceAlpha" in2="desl" operator="out" result="aro" />
      <feFlood floodColor="#ffffff" floodOpacity={0.75} /><feComposite in2="aro" operator="in" result="luz" />
      <feMerge><feMergeNode in="traco" /><feMergeNode in="cel" /><feMergeNode in="luz" /></feMerge>
    </filter>

    {/* cartaz antigo: sépia, poucos tons de tinta, borda gasta e grão de papel */}
    <filter id="pele-cartaz" {...R}>
      <feColorMatrix in="SourceGraphic" type="matrix"
        values="0.39 0.77 0.19 0 0  0.35 0.69 0.17 0 0  0.27 0.53 0.13 0 0  0 0 0 1 0" result="sep" />
      <feComponentTransfer in="sep" result="tinta">
        <feFuncR type="discrete" tableValues="0.22 0.55 0.82 0.96" />
        <feFuncG type="discrete" tableValues="0.14 0.42 0.7 0.9" />
        <feFuncB type="discrete" tableValues="0.08 0.28 0.5 0.75" />
      </feComponentTransfer>
      <feTurbulence type="fractalNoise" baseFrequency={0.9} numOctaves={2} seed={3} result="g" />
      <feDisplacementMap in="tinta" in2="g" scale={3} xChannelSelector="R" yChannelSelector="G" result="gasto" />
      <feColorMatrix in="g" type="matrix" values="0 0 0 0 0.25  0 0 0 0 0.16  0 0 0 0 0.06  0 0 0 0.9 -0.35" result="grao" />
      <feComposite in="grao" in2="gasto" operator="in" result="graoNo" />
      <Sombra dx={2} dy={4} blur={1.5} cor="#3a2410" op={0.3} />
      <feMerge><feMergeNode in="sombra" /><feMergeNode in="gasto" /><feMergeNode in="graoNo" /></feMerge>
    </filter>

    {/* maquete: feltro (borda felpuda, textura de fibra) e sombra macia de objeto de verdade */}
    <filter id="pele-maquete" {...R}>
      <feTurbulence type="fractalNoise" baseFrequency={0.75} numOctaves={2} seed={8} result="t" />
      <feDisplacementMap in="SourceGraphic" in2="t" scale={4} xChannelSelector="R" yChannelSelector="G" result="felpa" />
      <feColorMatrix in="felpa" type="saturate" values="0.8" result="fosco" />
      <feColorMatrix in="t" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.35 -0.18" result="fibra" />
      <feComposite in="fibra" in2="fosco" operator="in" result="fibraNo" />
      <Sombra dx={5} dy={8} blur={6} cor="#000" op={0.3} />
      <feMerge><feMergeNode in="sombra" /><feMergeNode in="fosco" /><feMergeNode in="fibraNo" /></feMerge>
    </filter>

    {/* animação 3D: volume (luz difusa na forma), brilho especular e sombra de contato */}
    <filter id="pele-3d" {...R}>
      <feGaussianBlur in="SourceAlpha" stdDeviation={6} result="b" />
      <feDiffuseLighting in="b" surfaceScale={7} diffuseConstant={1.2} lightingColor="#ffffff" result="dl">
        <feDistantLight azimuth={235} elevation={52} />
      </feDiffuseLighting>
      <feComposite in="SourceGraphic" in2="dl" operator="arithmetic" k1={1.08} result="sombreado" />
      <feSpecularLighting in="b" surfaceScale={7} specularConstant={0.85} specularExponent={24} lightingColor="#ffffff" result="sp">
        <feDistantLight azimuth={235} elevation={52} />
      </feSpecularLighting>
      <feComposite in="sp" in2="SourceAlpha" operator="in" result="spc" />
      <feComposite in="sombreado" in2="spc" operator="arithmetic" k2={1} k3={0.6} result="lit" />
      <feComposite in="lit" in2="SourceAlpha" operator="in" result="corpo" />
      <Sombra dx={0} dy={6} blur={5} cor="#3b2a5a" op={0.3} />
      <feMerge><feMergeNode in="sombra" /><feMergeNode in="corpo" /></feMerge>
    </filter>
  </defs>
);
