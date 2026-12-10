import type { EstiloDef, EstiloId } from "../types";
import { quadroNegro } from "./quadroNegro";
import { wireframe } from "./wireframe";
import { ps2 } from "./ps2";
import { pixelArt } from "./pixelArt";
import { quadrinhos } from "./quadrinhos";
import { blocos } from "./blocos";
import { massinha } from "./massinha";
import { recortePapel } from "./recortePapel";
import { anime90 } from "./anime90";
import { animacao3d } from "./animacao3d";
import { cartazAntigo } from "./cartazAntigo";
import { maquete } from "./maquete";

// Para adicionar um estilo: crie styles/<nome>.tsx exportando um EstiloDef
// e registre aqui. Veja references/novo-estilo.md da skill.
export const ESTILOS = {
  "quadro-negro": quadroNegro,
  wireframe,
  ps2,
  "pixel-art": pixelArt,
  quadrinhos,
  blocos,
  massinha,
  "recorte-papel": recortePapel,
  "anime-90": anime90,
  "animacao-3d": animacao3d,
  "cartaz-antigo": cartazAntigo,
  maquete,
} satisfies Record<EstiloId, EstiloDef>;
