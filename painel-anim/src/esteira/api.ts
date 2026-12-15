import { indice } from "./logica";

export function daApi(d: any, agoraSeg: number): {
  etapa: string;
  de: number;
  seg: number;
  chave: string;
  titulo: string;
  modelo: string;
  nota: number | null;
  frase: string;
  feed: string[];
  feitos: number;
  voltas: number;
  motivo: string;
} {
  const FRASES: Record<string, string> = {
    card: "chegou um card novo",
    coder: "está escrevendo o código",
    testes: "está rodando os testes",
    tech_lead: "está com o tech lead",
    pronto: "foi entregue!",
    falhou: "falhou nos testes",
    aprovado: "foi aprovado pelo tech lead",
  };
  const fr = (e: string) => FRASES[e] ?? e;

  if (!d || !d.agora) {
    return {
      etapa: "card",
      de: 0,
      seg: 999,
      chave: "—",
      titulo: "",
      modelo: "",
      nota: null,
      frase: "a esteira está esperando um card",
      feed: [],
      feitos: 0,
      voltas: 0,
      motivo: "",
    };
  }

  const a = d.agora;
  const passos = d.passos ?? [];
  const execucoes = d.execucoes ?? [];
  const metricas = d.metricas ?? { nota: { valor: null } };

  let de: number;
  const passosDoAlvo = passos.filter((p) => p.alvo === a.alvo);
  if (passosDoAlvo.length > 1) {
    const penultimo = passosDoAlvo[passosDoAlvo.length - 2];
    de = indice(penultimo.etapa);
  } else {
    de = a.etapa === "falhou" ? 2 : Math.max(0, indice(a.etapa) - 1);
  }

  const feed = passosDoAlvo.slice(0, -1).slice(-2).map((p) => `${p.alvo} · ${fr(p.etapa)}`).reverse();

  const frase = `${a.alvo} ${fr(a.etapa)}${a.modelo ? ` · ${a.modelo}` : ""}`;
  const nota = metricas.nota.valor ?? null;
  const feitos = execucoes.filter((e) => e.status === "aplicado" || e.status === "aprovado").length;

  // Buscar a execução atual para pegar voltas e motivo
  const execAtual = execucoes.find((e) => e.key === a.alvo);
  const voltas = execAtual?.voltas ?? 0;
  const motivo = execAtual?.motivo ?? "";

  const titulo = a.app ?? "";
  const modelo = a.modelo ?? "";
  const chave = a.alvo;
  const seg = Math.max(0, Math.round(agoraSeg - a.quando));

  return { etapa: a.etapa, de, seg, chave, titulo, modelo, nota, frase, feed, feitos, voltas, motivo };
}

export default daApi;