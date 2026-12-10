import type React from "react";

export type TipoCena = "titulo" | "fluxo" | "numero" | "lista" | "encerramento" | "cinetica" | "grafico" | "comparacao";

export type LadoComparacao = { rotulo: string; valor: string };

export type Cena = {
  id: string;
  tipo: TipoCena;
  /** segundos; usado quando nao ha voiceover/{id}.mp3 */
  duracao?: number;
  titulo?: string;
  subtitulo?: string;
  /** fluxo: 2 a 5 etapas */
  nos?: string[];
  /** lista: 2 a 5 itens */
  itens?: string[];
  /** numero */
  valor?: string;
  rotulo?: string;
  /** encerramento */
  frase?: string;
  assinatura?: string;
  /** grafico: 2 a 6 barras */
  dados?: { rotulo: string; valor: number }[];
  /** grafico: texto antes/depois do valor (ex.: "R$ " / "%") */
  prefixo?: string;
  unidade?: string;
  /** comparacao (antes/depois) */
  antes?: LadoComparacao;
  depois?: LadoComparacao;
};

export type EstiloId =
  | "quadro-negro" | "wireframe" | "ps2" | "pixel-art" | "quadrinhos"
  | "blocos" | "massinha" | "recorte-papel" | "anime-90" | "animacao-3d" | "cartaz-antigo" | "maquete";

export type Storyboard = {
  modo: "unico" | "comparativo";
  formato: "9:16" | "16:9" | "1:1";
  estilos: EstiloId[];
  /** efeitos sonoros (padrao: true) */
  som?: boolean;
  /** barra de progresso segmentada no topo, modo unico (padrao: true) */
  progresso?: boolean;
  /** modo comparativo */
  comparativo?: {
    titulo?: string;
    cena?: string; // id da cena exibida em cada estilo (padrao: primeira cena de fluxo)
    segundosPorEstilo?: number;
    chamadaFinal?: string;
  };
  cenas: Cena[];
};

export type Legenda = { text: string; startMs: number; endMs: number };

export type CenaResolvida = Cena & {
  frames: number;
  temAudio: boolean;
  legendas: Legenda[];
};

/** trecho de narracao do modo comparativo (um por estilo + final) */
export type Segmento = { id: string; frames: number; temAudio: boolean; legendas: Legenda[] };

export type SceneProps = {
  cena: Cena;
  /** frame local da cena */
  frame: number;
  /** duracao da cena em frames */
  dur: number;
  W: number;
  H: number;
  /** ha legenda nesta cena? sem legenda o conteudo pode descer mais */
  legenda?: boolean;
};

export type Sfx = "whoosh" | "pop" | "tick" | "blip" | "coin" | "chalk" | "impact" | "shimmer";

/** tokens visuais usados pelas cenas compartilhadas (cinetica, grafico, comparacao) e pela barra de progresso */
export type Tema = {
  font: string;
  peso?: number;
  upper?: boolean;
  /** fator de tamanho da fonte (fontes largas usam < 1) */
  escala?: number;
  espaco?: number;
  /** texto direto sobre o fundo */
  texto: string;
  acento: string;
  painelBg: string;
  painelTexto: string;
  borda?: string;
  raio?: number;
  sombra?: string;
  textShadow?: string;
  /** quantiza a animacao (pixel art = 3 -> ~10 fps, entradas em degrau) */
  passo?: number;
};

export type EstiloDef = {
  id: EstiloId;
  nome: string;
  Scene: React.FC<SceneProps>;
  /** variante da marca conforme o fundo (só vale se MARCA estiver configurada) */
  logo: "dark" | "light";
  tema: Tema;
  /** entrada dos itens de fluxo/lista: base + i * max(min, dur * fator / n) */
  ritmo: { base: number; fator: number; min: number };
  /** som de abertura de cena e de entrada de item */
  som: { cena: Sfx; item: Sfx };
  /** numero com contagem animada (estilos em que o valor nao e "desenhado") */
  contador?: boolean;
  legenda: {
    font: string;
    color: string;
    accent: string;
    bg: string;
    border?: string;
    radius?: number;
    upper?: boolean;
    size?: number;
  };
};
