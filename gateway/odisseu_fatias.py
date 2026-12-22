"""Porta única dos cards (Felipe, 22/12/2026): o agente faz o pedido e o Odisseu cria todos os cards necessários.

- Porta: card incompleto ou acima do teto nasce sem label de execução. Ele é o pedido, já guardado no Jira.
- Fatias: o Odisseu reescreve o pedido como 1ª fatia e cria um card por fatia restante, uma depois da outra.
- Volta: card que a esteira reprovou retorna ao Odisseu com o motivo da falha.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from sdlc import sdlc_teto, sdlc_trecho

from . import db, sdlc

log = logging.getLogger("gateway.odisseu")

MAX_FATIAS = 5                 # contando a primeira, que fica no card original
LINHAS_GRANDE = 300            # acima disso a esteira não mostra o arquivo ao coder (sdlc_laco._prompt_coder)
LABEL_FATIA = "fatia"          # card nascido de um fatiamento: não é fatiado de novo
LABEL_FATIADO = "fatiado"      # card original: as fatias já foram criadas
_DEPENDE_RE = re.compile(r"Depende de:\s*([A-Z]+-\d+)")


def labels_na_porta(app: str, titulo: str, descricao: str, labels: list[str]) -> list[str]:
    """Tira a label de execução do card que ainda não está pronto: quem a devolve é o Odisseu."""
    from . import odisseu
    if not sdlc.tem_label_execucao(labels):
        return labels
    try:
        aud = odisseu.auditar_card({"key": "NOVO", "fields": {
            "summary": titulo, "labels": sorted({*labels, app}), "description": descricao}})
    except Exception as e:  # noqa: BLE001  (a entrada da esteira ainda confere o card)
        log.warning("porta do Odisseu não conseguiu auditar '%s': %s", titulo[:80], e)
        return labels
    if aud["pronto"]:
        return labels
    return [lb for lb in labels if not sdlc.tem_label_execucao([lb])]


def pode_fatiar(labels: list[str]) -> bool:
    return not {LABEL_FATIA, LABEL_FATIADO} & {str(lb).lower() for lb in labels or []}


def _principais(descricao: str) -> list[str]:
    return [a for a in sdlc.dividir_arquivos(sdlc._campo(descricao, "Arquivos")) if not sdlc_teto.eh_teste(a)]


def _sem_passos(descricao: str) -> str:
    """Tira a seção PASSOS: o modelo copiava cada passo como se fosse um card (KAN-3072)."""
    return re.sub(r"^[ \t]*PASSOS:.*?(?=^[ \t]*(?:NÃO FAÇA|O QUE|ASSINATURA|EXEMPLOS|CASOS-LIMITE|Aceite|Arquivos)\b|\Z)",
                  "", descricao or "", flags=re.S | re.M)


def prompt_plano(titulo: str, descricao: str, arquivos: str, falha: str = "") -> str:
    """Uma pergunta só: quantas entregas testáveis há no pedido. Reescrever o card é outra chamada."""
    return (
        "Você decide se um pedido de software cabe em 1 card ou precisa de mais. O normal é 1.\n"
        "Cada card é uma ENTREGA: algo que alguém usa sozinho, mesmo que os outros cards nunca sejam feitos.\n\n"
        "SÓ separe quando o pedido junta coisas que alguém usaria em separado (regras diferentes para casos "
        "diferentes, ou telas/comandos diferentes).\n"
        "NÃO separe etapas da mesma coisa: validar a entrada, tratar erro, chamar uma ferramenta, salvar o resultado, "
        "registrar log, mapear, definir, escrever teste, documentar. Também não separe a mesma operação repetida em "
        "tabelas ou itens diferentes: é um laço só.\n"
        "Máximo de 5, em ordem: a entrega de que as outras precisam vem primeiro.\n"
        "Lógica nova vai em arquivo novo e pequeno, não em arquivo grande que já existe.\n\n"
        "EXEMPLO A: 'Importar CSV de clientes: ler o arquivo, validar o CPF, gravar no banco, avisar se falhar, com testes'\n"
        "-> 1 entrega (importar clientes). Ler, validar, gravar e avisar são etapas dela.\n"
        "EXEMPLO B: 'Cobrança: fatura no prazo manda lembrete; vencida cobra multa; vencida há 90 dias vai para o jurídico'\n"
        "-> 3 entregas (lembrete, multa, envio ao jurídico). São regras diferentes, e cada uma serve sozinha.\n\n"
        'Responda SOMENTE JSON: {"entregas": [{"titulo": "até 10 palavras", "pedido": "o que entra, o que sai e a regra", '
        '"arquivo": "caminho/do/arquivo.py"}]}\n\n'
        f"PEDIDO: {titulo}\n{_sem_passos(descricao)[:3500]}\n\n"
        + (f"A TENTATIVA ANTERIOR FALHOU com o pedido inteiro num card só: {falha}\n"
           "Confira de novo: se o pedido trata casos diferentes com regras diferentes, faça uma entrega por regra, "
           "cada uma num arquivo novo só dela. Se é uma regra só, continua 1.\n\n" if falha else "")
        + f"ARQUIVOS DO PROJETO:\n{arquivos[:1500]}\n"
    )


def ler_plano(dados) -> list[dict]:
    """Entregas do plano, limpas. Resposta fora do formato vira lista vazia: o card segue sem fatiar."""
    entregas, vistos = [], set()
    for f in (dados.get("entregas") if isinstance(dados, dict) else None) or []:
        if not isinstance(f, dict):
            continue
        titulo, pedido = str(f.get("titulo") or "").strip(), str(f.get("pedido") or "").strip()
        arquivo = str(f.get("arquivo") or "").replace("(novo)", "").strip(" `")
        if sdlc_teto.eh_teste(arquivo):
            continue          # teste vai junto da entrega que ele prova
        if titulo and pedido and titulo not in [x["titulo"] for x in entregas]:
            if arquivo and arquivo in vistos:
                return []     # duas entregas no mesmo arquivo são etapas da mesma coisa: fica um card só
            vistos.add(arquivo)
            entregas.append({"titulo": titulo[:200], "pedido": pedido[:1500], "arquivo": arquivo})
    return entregas


def escopo(entrega: dict, descricao: str) -> str:
    """Descrição que o Odisseu reescreve quando o card original vira só a 1ª entrega."""
    return (f"ESTE CARD ENTREGA SÓ ISTO: {entrega['titulo']}. {entrega['pedido']}\n"
            f"Arquivo principal sugerido: {entrega['arquivo'] or '(escolha)'}\n"
            "O resto do pedido já está em outros cards: não descreva aqui.\n\n"
            f"CONTEXTO (pedido original):\n{descricao}")


def _grande(pasta: Path, arquivo: str) -> str:
    """Texto do arquivo, se ele existe e é grande demais para a esteira mostrar ao coder."""
    alvo = pasta / arquivo
    if not alvo.is_file():
        return ""
    txt = alvo.read_text(encoding="utf-8", errors="ignore")
    return txt if txt.count("\n") > LINHAS_GRANDE else ""


def falta_trecho(pasta: Path, arquivos: list[str], descricao: str) -> str:
    """Card que muda arquivo grande precisa trazer o trecho atual exato: o coder não vê o arquivo."""
    antigos = re.findall(r"<<<<[^\n]*\n(.*?)\n\s*====", descricao or "", flags=re.S)
    for a in arquivos:
        txt = "" if sdlc_teto.eh_teste(a) else _grande(pasta, a)
        if txt and not any(sdlc_trecho.achar(txt, t) for t in antigos):
            return (f"`{a}` tem mais de {LINHAS_GRANDE} linhas e o card não traz o trecho atual exato "
                    "(<<<< trecho atual ==== trecho novo >>>>): ponha a lógica num arquivo novo e pequeno ou copie o trecho")
    return ""


def trechos(pasta: Path, arquivos: list[str], texto: str, linhas: int = 12, maximo: int = 3) -> str:
    """Pedaços reais dos arquivos grandes do card, perto do que o pedido cita, para o Odisseu copiar exato."""
    palavras = {w.lower() for w in re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{4,}", texto)}
    saida = []
    for a in arquivos:
        ls = [] if sdlc_teto.eh_teste(a) else _grande(pasta, a).splitlines()
        notas = [(sum(w in " ".join(ls[i:i + linhas]).lower() for w in palavras), i) for i in range(0, len(ls), linhas)]
        for nota, i in sorted(notas, key=lambda n: (-n[0], n[1]))[:maximo]:
            if nota:
                saida.append(f"--- {a}, linhas {i + 1}-{i + linhas} ---\n" + "\n".join(x[:160] for x in ls[i:i + linhas]))
    return "\n".join(saida)[:3000]


def restantes(desc_original: str, desc_nova: str, do_modelo: list[dict]) -> list[dict]:
    """Fatias que faltam: as do plano mais os arquivos do pedido que ele esqueceu."""
    fatias = list(do_modelo)
    cobertos = {*_principais(desc_nova), *(f["arquivo"] for f in fatias)}
    for a in _principais(desc_original):
        if a not in cobertos:
            fatias.append({"titulo": f"Parte que mexe em {a}", "arquivo": a,
                           "pedido": f"Fazer só a parte do pedido original que mexe em `{a}`."})
    return fatias


def criar(jira, *, key: str, app: str, epico: str, titulo: str, desc_original: str, fatias: list[dict]) -> list[str]:
    """Cria um card por fatia, cada um esperando o anterior. O que não virou card fica escrito no card original."""
    criados: list[str] = []
    sobra = fatias[MAX_FATIAS - 1:]
    anterior = key
    for i, f in enumerate(fatias[:MAX_FATIAS - 1]):
        desc = (f"Pedido: {f['pedido']}\n"
                + (f"Arquivo sugerido: {f['arquivo']}\n" if f["arquivo"] else "")
                + f"Depende de: {anterior}\nFatia de: {key} — {titulo}\n\n"
                f"CONTEXTO (pedido original inteiro; faça só esta fatia):\n{desc_original[:1500]}")
        try:
            anterior = jira.criar(epico, f"[{app}] {f['titulo']}", desc, [app, "sdlc", LABEL_FATIA])
        except Exception as e:  # noqa: BLE001
            log.warning("Odisseu não criou a fatia %s de %s: %s", i + 2, key, e)
            sobra = fatias[i:]
            break
        criados.append(anterior)
    texto = f"🧭 [Odisseu] Pedido fatiado. Este card é a 1ª fatia; as outras: {', '.join(criados) or 'nenhuma criada'}."
    if sobra:
        texto += "\n⚠️ Ficou sem card (criar à mão):\n" + "\n".join(f"- {f['titulo']}: {f['pedido']}" for f in sobra)
    jira.comentar(key, texto)
    return criados


def espera_outra(issue: dict, abertos: set[str]) -> bool:
    """Fatia só anda depois que a anterior fecha."""
    fields = issue.get("fields") or {}
    if LABEL_FATIA not in (fields.get("labels") or []):
        return False
    m = _DEPENDE_RE.search(sdlc.adf_to_text(fields.get("description")) or "")
    return bool(m and m.group(1) in abertos)


def falhas_da_esteira() -> dict[str, dict]:
    """Última execução reprovada de cada card (falha de infraestrutura não conta: ela tenta sozinha)."""
    return {e["key"]: e for e in db.kv_get("sdlc_execucoes") or [] if str(e.get("status") or "").startswith("falhou")}


def motivo_da_falha(ex: dict) -> str:
    motivo = " ".join(str(ex.get("motivo") or "sem motivo gravado").split())[-500:]
    dica = ""
    if "diff vazio" in motivo:
        dica = " O Aceite já passava sem mudança: use um teste que falhe antes e passe depois."
    elif "trecho não encontrado" in motivo or "arquivo grande" in motivo:
        dica = " O arquivo é grande e o coder não o vê: ponha a lógica num arquivo novo e pequeno."
    elif "skipped" in motivo or "no tests ran" in motivo:
        dica = " Nenhum teste rodou: aponte um teste que existe ou liste o arquivo de teste novo em `Arquivos:`."
    return f"a esteira tentou e reprovou: {motivo}.{dica}"
