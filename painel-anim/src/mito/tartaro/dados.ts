// Tártaro do Gateway -> quem está no abismo. Funções puras (testes/tartaro.test.tsx).
// Cada tipo de erro é um morador, e a pena dele É o erro. Gravidade escolhe o andar e o porte; volume escolhe o bando.
// Ele fica à solta enquanto o erro acontece (últimas 24 h), acorrentado quando o erro se cala e vira pedra depois.
import { NOMES } from "../dados";
import { arr, fala, num, obj, str, type Evento } from "../oficios/logs";

export type Estado = "solto" | "preso" | "pedra";
type Ficha = { nome: string; erro: string; pena: string; grave: 1 | 2 | 3 };
/** Os 15 tipos de gateway/tartaro.py (CATEGORIAS_ERRO). `grave`: 3 crítica, 2 alta, 1 média ou baixa. */
export const MORADORES: Record<string, Ficha> = {
  ssd_disco: { nome: "Cronos", erro: "SSD cheio", pena: "O titã Cronos engole os discos, e o modelo novo não cabe mais.", grave: 3 },
  ram_oom: { nome: "Tifão", erro: "falta de RAM", pena: "Tifão, o maior dos monstros, se levanta quando falta memória RAM.", grave: 3 },
  timeout: { nome: "Sísifo", erro: "tempo esgotado", pena: "Sísifo quase chega ao topo. O tempo acaba e a pedra rola de volta.", grave: 2 },
  loop_repeticao: { nome: "Íxion", erro: "IA em loop", pena: "Íxion gira para sempre na roda de fogo, como a IA que repete a mesma palavra.", grave: 2 },
  download_modelo: { nome: "Tântalo", erro: "download falhou", pena: "Tântalo estica a mão, e o modelo foge antes de chegar.", grave: 2 },
  modelo_incompativel_400: { nome: "Pirítoo", erro: "modelo errado", pena: "Pirítoo pediu a quem não podia atender e ficou preso na cadeira.", grave: 2 },
  auth_permissao: { nome: "Campe", erro: "acesso negado", pena: "Campe, a carcereira do Tártaro, não abre o portão sem a chave certa.", grave: 2 },
  escalonamento_bloqueado: { nome: "Alóadas", erro: "pulou a hierarquia", pena: "Os gigantes Alóadas empilham montanhas para subir aonde não podem.", grave: 2 },
  contexto_estouro: { nome: "Danaides", erro: "texto grande demais", pena: "As Danaides despejam água num jarro que já transbordou.", grave: 1 },
  json_invalido: { nome: "Quimera", erro: "resposta malformada", pena: "A Quimera é leão, cabra e serpente: a resposta veio no formato errado.", grave: 1 },
  git_worktree: { nome: "Hidra", erro: "conflito no git", pena: "Corta uma cabeça da Hidra e nascem duas, como os ramos do git em conflito.", grave: 1 },
  codigo_teste: { nome: "Fúrias", erro: "teste reprovado", pena: "As Fúrias perseguem quem errou. O erro é comum, mas elas vêm em bando.", grave: 1 },
  rede_http: { nome: "Ocno", erro: "queda de rede", pena: "Ocno trança a corda, o burro come a outra ponta e a ligação nunca chega ao fim.", grave: 1 },
  gateway_reinicio: { nome: "Tício", erro: "tarefa interrompida", pena: "O fígado de Tício renasce e é bicado de novo, como a tarefa que recomeça.", grave: 1 },
  desconhecido: { nome: "Nix", erro: "erro sem nome", pena: "Nix, a noite, esconde o erro que ninguém reconheceu.", grave: 1 },
};
const SEM_FICHA: Ficha = { ...MORADORES.desconhecido };

export type Cela = Ficha & { tipo: string; vezes: number; em24h: number; /** 1 poucos, 4 praga */ bando: 1 | 2 | 3 | 4; estado: Estado; /** há quantas horas foi o último; null = antes dos erros lidos */ horas: number | null; praga: boolean; ev: Evento };
export type Banido = { modelo: string; motivo: string; quando: number };
export type Abismo = { celas: Cela[]; banidos: Banido[]; vezes: number; abertos: number; eventos: Evento[] };

export const bandoDe = (vezes: number): Cela["bando"] => (vezes >= 150 ? 4 : vezes >= 50 ? 3 : vezes >= 10 ? 2 : 1);
export const milhar = (n: number) => n.toLocaleString("pt-BR");
export const quemErrou = (id: string) => { if (!id) return "Sem dono"; const s = NOMES[id] ?? id.replace(/^agente_/, "").replace(/_/g, " "); return s.charAt(0).toUpperCase() + s.slice(1); };

/** O erro bruto em português curto. Só troca jargão por palavra comum; não acrescenta nada. */
export function contaErro(bruto: string, n = 150): string {
  const s = bruto.split(" | causa=")[0].replace(/[=_]{4,}/g, " ")
    .replace(/modelo '([^']+)' não instalado e o download falhou: volume externo \([^)]*\) com ([\d.]+) GB livres \(precisa ([\d.]+) GB\)/, "o modelo $1 não coube no disco: há $2 GB livres e precisa de $3 GB")
    .replace(/Ollama 500 \[([^\]]+)\]: timed out waiting for llama-server to start\s*-?/, "o $1 não ligou a tempo")
    .replace(/HTTP Error 50(\d): .*/, "erro 50$1, o servidor não respondeu")
    .replace(/^erro: Command .*?(KAN-\d+)[\s\S]*returned non-zero.*/, "o commit do card $1 falhou")
    .replace(/ERRORS\s+ERROR collecting (\S+)[\s\S]*/, "o teste $1 nem abriu")
    .replace(/Server disconnected without sending a response/, "o servidor caiu sem responder").replace(/peer closed connection without sending complete message body.*/, "a conexão caiu no meio da resposta")
    .replace(/context canceled/, "o download foi cancelado").replace(/Connection reset by peer/, "a conexão foi cortada")
    .replace(/(error: )?(Your local changes to the following files|The following untracked working tree files) would be overwritten by merge:/, "havia arquivo não salvo no caminho:");
  return fala(s, n) || "O erro veio sem mensagem.";
}

const DIA = 86400;
/** `resumo` = /v1/tartaro, `lista` = /v1/tartaro/erros. `agora` em segundos. */
export function abismoDe(resumo: unknown, lista: unknown, agora: number): Abismo {
  const r = obj(resumo), erros = new Map<string, Record<string, unknown>>();
  for (const e of [...arr(obj(lista).erros), ...arr(r.recentes)]) { const id = str(e.erro_id), v = erros.get(id); if (id && (!v || (num(e.atualizado_em) ?? 0) >= (num(v.atualizado_em) ?? 0))) erros.set(id, e); }
  const porTipo = new Map<string, Record<string, unknown>[]>();
  for (const e of erros.values()) { const c = str(e.categoria_erro) || "desconhecido"; porTipo.set(c, [...(porTipo.get(c) ?? []), e]); }
  const totais = new Map(arr(r.por_categoria).map((c) => [str(c.categoria_erro) || "desconhecido", num(c.ocorr) ?? 0]));
  const celas = [...new Set([...totais.keys(), ...porTipo.keys()])].map((tipo): Cela => {
    const l = (porTipo.get(tipo) ?? []).sort((a, b) => (num(b.atualizado_em) ?? 0) - (num(a.atualizado_em) ?? 0)), vivos = l.filter((e) => str(e.status) !== "resolvido"), u = vivos[0] ?? l[0];
    const quando = num(u?.atualizado_em) ?? 0, idade = agora - quando, vezes = totais.get(tipo) ?? l.reduce((s, e) => s + (num(e.ocorrencias) ?? 1), 0), ficha = MORADORES[tipo] ?? SEM_FICHA;
    const estado: Estado = !vivos.length || idade > 7 * DIA ? "pedra" : idade <= DIA ? "solto" : "preso", em24h = vivos.filter((e) => agora - (num(e.atualizado_em) ?? 0) <= DIA).length, bando = bandoDe(vezes);
    const modelo = str(u?.modelo), fato = u ? `${quemErrou(str(u.agente))}${modelo && !str(u.erro_bruto).includes(modelo) ? `, com o ${modelo}` : ""}: ${contaErro(str(u.erro_bruto) || str(u.motivo))}` : `${ficha.erro.charAt(0).toUpperCase() + ficha.erro.slice(1)}: nenhum caso entre os erros mais novos.`;
    const ev: Evento = { id: `${tipo}@${str(u?.erro_id)}@${Math.round(quando)}`, agente: str(u?.agente), tipo, alvo: modelo, app: str(u?.app), quando, vezes, desfecho: estado === "solto" ? "tarefa" : "ronda", fato, acao: ficha.pena, grave: ficha.grave === 3, extra: {} };
    return { ...ficha, tipo, vezes, em24h, bando, estado, horas: u ? idade / 3600 : null, praga: estado === "solto" && ficha.grave < 3 && tipo !== "codigo_teste" && (em24h >= 20 || bando === 4), ev };
  }).filter((c) => c.vezes > 0).sort((a, b) => b.grave - a.grave || b.vezes - a.vezes);
  const banidos = arr(r.modelos_tartaro).map((m) => ({ modelo: str(m.model), motivo: fala(m.motivo, 120), quando: num(m.banido_em) ?? 0 })).filter((m) => m.modelo).slice(0, 6);
  const vezes = num(r.total_ocorrencias) ?? celas.reduce((s, c) => s + c.vezes, 0), abertos = num(r.erros_abertos) ?? 0;
  // visita: primeiro o abismo inteiro; depois os que estão à solta, com um quieto ou uma jaula no meio de cada dois
  const recente = (a: Cela, b: Cela) => b.ev.quando - a.ev.quando, soltos = celas.filter((c) => c.estado === "solto").sort(recente).map((c) => c.ev), quietos = celas.filter((c) => c.estado !== "solto").sort(recente).map((c) => c.ev);
  const extra = (tipo: string, alvo: string, fato: string, acao: string, quando = 0): Evento => ({ id: `${tipo}:${alvo}`, agente: "", tipo, alvo, app: "", quando, vezes: 1, desfecho: "ronda", fato, acao, grave: false, extra: {} });
  const meio = [...quietos, ...banidos.map((b) => extra("banido", b.modelo, `O modelo ${b.modelo} foi banido para o Tártaro.`, `Motivo: ${b.motivo}`, b.quando))], eventos: Evento[] = [];
  const geral = extra("geral", "", `O Tártaro guarda os erros do sistema. ${celas.length === 1 ? "É 1 tipo" : `São ${celas.length} tipos`} e ${milhar(vezes)} ${vezes === 1 ? "ocorrência" : "ocorrências"}.`, soltos.length ? `${soltos.length === 1 ? "1 morador está" : `${soltos.length} moradores estão`} à solta: o erro aconteceu nas últimas 24 horas.` : "Ninguém está à solta: nenhum erro nas últimas 24 horas.");
  for (let k = 0; k < Math.max(soltos.length, meio.length); k++) { if (k % 5 === 0 && celas.length) eventos.push(geral); if (soltos.length) eventos.push(soltos[k % soltos.length]); if (meio.length) eventos.push(meio[k % meio.length]); }
  return { celas, banidos, vezes, abertos, eventos };
}

/** "sem casos novos há 3 dias" */
export function calado(c: Cela): string {
  if (c.horas === null) return "Virou pedra: não aparece entre os erros mais novos.";
  const d = Math.floor(c.horas / 24), q = d >= 2 ? `${d} dias` : d === 1 ? "1 dia" : `${Math.max(1, Math.round(c.horas))} h`;
  return c.estado === "pedra" ? `Virou pedra: sem caso novo há ${q}.` : `Briareu o segura com cem braços: sem caso novo há ${q}.`;
}

export type Lugar = { x: number; y: number; w: number; c: Cela };
/** Dois andares: os graves no fundo do abismo, os comuns em cima. */
export function planta(celas: Cela[]): { lugares: Lugar[]; larg: number } {
  const w = (c: Cela) => (c.grave === 3 ? 470 : 330), total = celas.reduce((s, c) => s + w(c), 0), baixo: Cela[] = [], cima: Cela[] = [];
  let soma = 0;
  for (const c of celas) if (soma < total / 2 || c.grave === 3) { baixo.push(c); soma += w(c); } else cima.push(c);
  const larg = Math.max(1100, soma, total - soma), poe = (l: Cela[], y: number): Lugar[] => { const t = l.reduce((s, c) => s + w(c), 0); let x = (larg - t) / 2; return l.map((c) => { const q = { x: x + w(c) / 2, y, w: w(c), c }; x += w(c); return q; }); };
  return { lugares: [...poe(cima, 300), ...poe(baixo, 690)], larg };
}
