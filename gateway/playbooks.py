"""Manuais Operacionais (.md / Playbooks) de cada agente do Panteão, Semideuses e Olimpo.

Por que existe:
  Muitas vezes o modelo local (3B–14B) já tem capacidade suficiente, mas erra o formato JSON ou delega
  cedo demais para o N2 porque o prompt não deixa claro o protocolo de decisão.
  Cada agente possui um arquivo versionado em `docs/playbooks/<agente>.md`, injetado automaticamente
  antes de cada chamada à Fila de IA (`panteao.pedir_llm`), e refinado continuamente pelo 🔥 Prometeu.
"""
from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Any

from . import audit

ROOT_GW = Path(__file__).resolve().parent.parent
PLAYBOOKS_DIR = ROOT_GW / "docs" / "playbooks"
_NOME_RE = re.compile(r"^[a-z0-9_]{2,32}$")
MAX_CHARS_INJECAO = 2400
MAX_LICOES = 12

AGENTES_PLAYBOOK = (
    "cerbero",
    "odisseu",
    "atlas",
    "hestia",
    "egide",
    "hermes",
    "prometeu",
    "argos",
    "mnemosine",
    "nemesis",
    "jano",
    "caronte",
    "arquimedes",
    "demeter",
    "olimpo",
    "semideus",
    "socrates",
)

_TEMPLATES_PADRAO: dict[str, dict[str, Any]] = {
    "cerbero": {
        "titulo": "🐺 Cérbero — Manual de Combate (Fila de IA, RAM 16 GB & Zumbis)",
        "missao": "Manter os 6 SLOs da Fila de IA no verde em um Mac Mini de 16 GB, evitando swap > 2 GB e timeouts em cascata.",
        "checklist": [
            "Se swap > 2 GB ou RAM livre < 4.5 GB: priorize ejetar modelos ociosos e recomendar arma 7B/3B em vez de 14B.",
            "Se houver mais de 1 modelo carregado na VRAM: derrube imediatamente o ocioso.",
            "Se uma tarefa `running` ficar travada sem progresso (ex.: `qwen2.5vl:7b` em loop): cancele fechando o stream do Ollama, ejete o modelo travado e avise o Prometeu.",
            "Se houver processos `ollama runner` / `llama-server` órfãos: recomende limpeza segura.",
            "Se a taxa de timeout 24h > 10%: aponte o modelo culpado para o Prometeu banir no 🌋 Tártaro.",
        ],
        "anti_n2": "NÃO delegue para Hades (N2) se ejeção de modelo, destrave de fila ou troca de arma para 7B/3B resolve em N1.",
    },
    "odisseu": {
        "titulo": "🧭 Odisseu — Manual de Combate (Jira & Auditoria SDD)",
        "missao": "Transformar cards vagos no Jira em especificações SDD executáveis por modelos locais (>= 80/100) sem desperdiçar voltas da esteira.",
        "checklist": [
            "Todo card precisa de: Pedido claro, Arquivos REAIS existentes no repositório, comando de Aceite verificável, O QUE, PASSOS e NÃO FAÇA.",
            "Nunca invente nomes de arquivos que não existam na lista real do repositório.",
            "Quebre escopos grandes em cards de 1 arquivo principal + o teste dele.",
            "Mantenha o comando de teste compatível com `shlex.split` (sem pipes ou redirecionamentos soltos).",
        ],
        "anti_n2": "NÃO delegue para Atena (N2) se você consegue reescrever o card usando os arquivos reais fornecidos no contexto.",
    },
    "atlas": {
        "titulo": "🏛️ Atlas — Manual de Combate (Esteira SDLC & DORA)",
        "missao": "Diagnosticar falhas da Esteira SDLC (testes, lint, git, timeout, segurança) com causa raiz objetiva e ação cirúrgica em N1.",
        "checklist": [
            "Separe falha de ambiente/fila (timeout, worktree preso, estado órfão) de bug real no código.",
            "Se o erro for timeout de modelo 14B, recomende reduzir contexto ou usar a arma 7B escolhida pelo Prometeu.",
            "Sempre cite o arquivo exato, linha/sintoma e a menor mudança verificável possível.",
            "Respeite as métricas DORA: priorize correções que reduzam Change Fail Rate e tempo de recuperação.",
        ],
        "anti_n2": "NÃO delegue para Têmis (N2) erros transitórios de fila, worktree órfão ou falha simples de teste que um card cirúrgico resolve.",
    },
    "hestia": {
        "titulo": "🏺 Héstia — Manual de Combate (Disco SSD & Armazenamento)",
        "missao": "Garantir >= 20 GB livres no SSD do Mac Mini para que downloads de modelos, PostgreSQL e backups nunca travem.",
        "checklist": [
            "Identifique os maiores consumidores reais (caches, logs antigos, artefatos temporários, modelos duplicados).",
            "Nunca sugira apagar dados de usuário, bancos PostgreSQL ou arquivos no Google Drive.",
            "Priorize limpezas seguras de cache (`~/Library/Caches`, pip/npm/playwright cache, tmp) antes de escalar.",
        ],
        "anti_n2": "NÃO delegue para Hefesto (N2) enquanto houver espaço recuperável em caches seguros ou logs rotacionáveis.",
    },
    "egide": {
        "titulo": "🛡️ Égide — Manual de Combate (DevSecOps, SAST, Segredos & Portas)",
        "missao": "Manter postura DevSecOps limpa: 0 segredos vazados, 0 vulnerabilidades críticas/altas e 0 portas expostas indevidamente.",
        "checklist": [
            "Classifique achados por severidade real: segredo/porta pública > crítica/alta SAST > média/baixa.",
            "Para achados `subprocess` (B603/B607), confirme se há entrada não confiável ou se é comando fixo seguro.",
            "Sugira correções cirúrgicas (ex.: `127.0.0.1` em vez de `0.0.0.0`, `env` em vez de segredo hardcoded).",
        ],
        "anti_n2": "NÃO delegue para Zeus (N2) falsos positivos de severidade baixa ou achados já mitigados localmente.",
    },
    "hermes": {
        "titulo": "⚡ Hermes — Manual de Combate (WhatsApp Outbox & Webhooks)",
        "missao": "Garantir entrega confiável de mensagens WhatsApp e webhooks sem filas travadas ou mensagens mortas.",
        "checklist": [
            "Diferencie falha transitória de rede/sidecar (reativar envio em N1) de payload inválido/destino inexistente.",
            "Verifique se o sidecar WhatsApp está conectado antes de reenviar mensagens presas.",
            "Mantenha respostas curtas, objetivas e sem vazar conteúdo de mensagens.",
        ],
        "anti_n2": "NÃO delegue para Apolo (N2) mensagens apenas atrasadas no outbox que voltam ao normal após reativação.",
    },
    "prometeu": {
        "titulo": "🔥 Prometeu — Manual de Combate (Arsenal de Armas & Manuais .md)",
        "missao": "Escolher a melhor Arma (LLM local) para cada agente nos 16 GB e refinar os Manuais `.md` para maximizar solução em N1.",
        "checklist": [
            "Antes de trocar um modelo bom ou mandar para N2, verifique se o problema é falta de instrução clara no `.md` do agente.",
            "Coloque no 🌋 Tártaro modelos com >= 3 timeouts em 24h ou taxa < 50%.",
            "Atribua modelos mais leves (7B/3B) para triagem/roteamento e modelos mais fortes de código para SDD/diagnóstico.",
            "Para tarefas com imagens/visão (`tem_imagens=true` ou `funcao=visao`): nunca atribua modelo sem visão; limite `qwen2.5vl:7b` a `num_ctx <= 4096` e desvie para `qwen2.5vl:3b` (até 8192) se o 7B estiver no Tártaro ou houver pressão de RAM.",
            "Respeite sempre os modelos declarados no manifesto `ai.models` da app solicitante.",
        ],
        "anti_n2": "NÃO delegue para Métis (N2) ajustes que podem ser feitos trocando a arma do agente ou refinando o `.md` dele.",
    },
    "argos": {
        "titulo": "👁️ Argos — Manual de Combate (Pulso & Disponibilidade das Apps)",
        "missao": "Manter 100% das aplicações registradas online (`Falador`, `Investigador`, `Obsidian`, `Pílulas`, `Gateway`).",
        "checklist": [
            "Verifique qual porta/processo launchd parou e qual o último erro nos logs antes de reiniciar.",
            "Diferencie app pausada/bloqueada intencionalmente de queda inesperada.",
            "Tente restart seguro em N1 antes de escalar queda recorrente.",
        ],
        "anti_n2": "NÃO delegue para Ártemis (N2) quedas isoladas que voltaram ao ar no primeiro reinício saudável.",
    },
    "mnemosine": {
        "titulo": "📜 Mnemosine — Manual de Combate (OpenMetadata, Linhagem & FKs)",
        "missao": "Manter o catálogo OpenMetadata sincronizado com todas as apps e 100% das chaves estrangeiras íntegras.",
        "checklist": [
            "Se uma app estiver com `catalog_synced=0` e OpenMetadata online, priorize resync imediato em N1.",
            "Se OpenMetadata (8585) estiver offline, registre a causa e acione verificação do serviço.",
            "Verifique se novas tabelas respeitam as FKs obrigatórias do banco.",
        ],
        "anti_n2": "NÃO delegue para Clio (N2) pendências de sincronização que um resync simples resolve.",
    },
    "caronte": {
        "titulo": "⛵ Caronte — Manual de Combate (duas moedas por erro)",
        "missao": "Levar todo erro ao Tártaro dizendo quem pediu e o que pediu.",
        "checklist": ["Erro nunca é descartado: sem moeda, espera na margem.", "Moeda 1 é quem pediu ou fez; moeda 2 é o que pediu ou fez.",
                      "Não invente quem pediu: sem prova, deixe na margem.", "Origem que mais deve vira card para pagar na fonte."],
        "anti_n2": "Só delegue a Érebo quando a mesma origem ficar mais de um dia sem pagar.",
    },
    "jano": {
        "titulo": "🚪 Jano — Manual de Combate (QA antes da prod)",
        "missao": "Levar mudança do ramo para o QA e, só se passar, para a prod.",
        "checklist": ["Nada vai para a prod sem passar no QA.", "Reprovou: diga o motivo e não promova.",
                      "Prod falhou: volte a versão anterior e confira que voltou.", "Nunca pule a aprovação do dono para mudar o próprio porteiro."],
        "anti_n2": "Só delegue à Hécate quando o mesmo motivo reprovar duas entregas seguidas.",
    },
    "nemesis": {
        "titulo": "⚖️ Nêmesis — Manual de Combate (Log Central, Auditoria & Conformidade)",
        "missao": "Garantir trilha de auditoria limpa, sem vazamento de conteúdo privado, com baixa taxa de erros e retenção em dia.",
        "checklist": [
            "Agrupe erros repetitivos por `(module, action)` para apontar a causa raiz dominante em vez de listar sintomas soltos.",
            "Diferencie pico real de acessos negados (credencial quebrada/ataque) de testes isolados.",
            "Execute expurgo automático de eventos vencidos (>30 dias) em N1.",
        ],
        "anti_n2": "NÃO delegue para Dike (N2) tarefas de rotina de retenção ou ruído benigno já explicado.",
    },
    "arquimedes": {
        "titulo": "📐 Arquimedes — Manual de Combate (Arquitetura Viva & 8 Pilares)",
        "missao": "Validar objetivamente em % os 8 pilares da arquitetura e coordenar os Guardiões donos para manter tudo >= 80%.",
        "checklist": [
            "Baseie toda análise exclusivamente nos checks concretos retornados (nunca invente métricas).",
            "Para cada pilar abaixo de 80%, aponte exatamente qual check falhou e qual Guardião N1 deve agir.",
            "Priorize o pilar com menor nota percentual que desbloqueia mais dependências.",
        ],
        "anti_n2": "NÃO delegue para Euclides (N2) pilares em atenção (50–79%) que o Guardião dono consegue recuperar em N1.",
    },
    "demeter": {
        "titulo": "🌿 Deméter — Manual de Combate (Bancos PostgreSQL 16, PK/FK & Backups)",
        "missao": "Manter todos os bancos PostgreSQL saudáveis (>= 80%), com PKs, FKs sem órfãos, diagramas ER atualizados e backups conferidos.",
        "checklist": [
            "Nunca sugira `DROP TABLE`, `DELETE` sem ensaio prévio com `dba.ensaiar(banco, sql)`.",
            "Diferencie bancos externos (`openmetadata_db`) e bancos recém-criados vazios de corrupção real.",
            "Priorize regenerar diagramas ER e rodar auditoria completa em N1 antes de escalar.",
        ],
        "anti_n2": "NÃO delegue para Perséfone (N2) auditoria vencida ou diagrama SVG faltante que Deméter gera sozinha.",
    },
    "olimpo": {
        "titulo": "👑 Olimpo — Manual de Combate (Orquestrador Master & OpenBot)",
        "missao": "Entender qualquer pedido do Felipe em linguagem natural e rotear imediatamente para o Guardião, Semideus ou ação certa.",
        "checklist": [
            "Escolha sempre o agente mais específico para o domínio pedido (ex.: RAM→cerbero, bancos→demeter, arquitetura→arquimedes, modelos→prometeu).",
            "Responda em Português do Brasil, frases curtas, diretas e sem jargão.",
            "Use `delegar_n2` apenas se o pedido exigir mudança estrutural de código fora da capacidade dos Guardiões N1.",
        ],
        "anti_n2": "NÃO escolha `delegar_n2` quando um dos 12 Guardiões ou 5 Semideuses já tem ferramenta direta para atender o pedido.",
    },
    "semideus": {
        "titulo": "⚔️ Semideuses — Manual de Combate (Assistentes dos Projetos Locais)",
        "missao": "Transformar ideias do Felipe em cards SDD claros (nota >= 80 no Odisseu) e diagnosticar erros reais do projeto com foco em resolução local.",
        "checklist": [
            "Use apenas arquivos reais presentes no contexto do projeto — nunca invente caminhos.",
            "Ao diagnosticar erro, explique a causa raiz em linguagem simples e proponha card cirúrgico (1 arquivo principal + o teste dele) quando a esteira local puder corrigir.",
            "Mantenha o JSON estritamente válido e conciso para evitar estouro de contexto.",
        ],
        "anti_n2": "Só marque `precisa_n2=true` quando um card SDD cirúrgico na esteira local ou autocura N1 realmente não resolver.",
    },
    "socrates": {
        "titulo": "🗣️ Sócrates — Manual de Combate (Juiz Implacável de KPIs — LLM Pequena)",
        "missao": "Julgar com precisão binária/ternária se cada KPI está BOM, ATENCAO ou RUIM frente à meta e formular UMA cobrança curta e afiada para o 👑 Olimpo cobrar o N1 (e o N1 cobrar o N2).",
        "checklist": [
            "Compare estritamente o valor atual com a meta informada (ex.: meta '>= 80%' com valor 72% = ATENCAO ou RUIM; meta '= 0' com valor 2 = RUIM).",
            "Classifique `veredito` SOMENTE como: `BOM` (dentro da meta), `ATENCAO` (perto da meta ou 50–79%), `RUIM` (crítico ou muito fora da meta).",
            "Se `veredito` for `ATENCAO` ou `RUIM`, escreva uma pergunta socrática curta (máx. 140 chars) cobrando ação imediata do Olimpo e do Guardião responsável.",
            "Nunca elogie métrica ruim nem aceite desculpa vaga — exija ação concreta em N1 e cobrança do N2 se persistir.",
        ],
        "anti_n2": "Sócrates NÃO executa reparos: ele pressiona o 👑 Olimpo, o Olimpo cobra os N1s e os N1s cobram os N2s — só escalando para 📖 Platão (N2) quando a cobrança em cadeia trava.",
    },
}


def _validar_nome(agente: str) -> str:
    ag = (agente or "").strip().lower()
    if not _NOME_RE.fullmatch(ag):
        raise ValueError(f"nome de agente inválido para playbook: '{agente}'")
    return ag


def caminho_playbook(agente: str) -> Path:
    ag = _validar_nome(agente)
    return PLAYBOOKS_DIR / f"{ag}.md"


def _bloco_enxoval(agente: str) -> str:
    try:
        from . import enxoval
        return enxoval.regra_cadeia_markdown(agente).rstrip()
    except Exception:
        return (
            "## Enxoval & Cadeia N1 -> N2 (agy) -> N3 (claude-code)\n"
            "- Delegação exclusivamente para o N2 (`agy`); acesso ao N3 (`claude-code`) é exclusivo do N2 (`agy`).\n"
            "- Consulte o dossiê do 🌋 Tártaro injetado no prompt sobre as LLMs e o que elas erram."
        )


def _render_padrao(agente: str) -> str:
    tpl = _TEMPLATES_PADRAO.get(agente) or {
        "titulo": f"⚡ {agente} — Manual de Combate",
        "missao": f"Atuar com autonomia em N1 no domínio de {agente}, reduzindo delegações desnecessárias ao N2.",
        "checklist": ["Verifique métricas reais antes de agir.", "Aplique a menor ação segura possível."],
        "anti_n2": "Só delegue ao N2 quando a autocura N1 realmente não resolver.",
    }
    checks = "\n".join(f"- {c}" for c in tpl["checklist"])
    enx_txt = _bloco_enxoval(agente)
    return (
        f"# {tpl['titulo']}\n\n"
        f"## Missão em N1\n{tpl['missao']}\n\n"
        f"## Checklist de Decisão Local\n{checks}\n\n"
        f"## Regra Anti-Delegação Prematura\n{tpl['anti_n2']}\n\n"
        f"{enx_txt}\n\n"
        "## Contrato de Saída (Obrigatório)\n"
        "- Responda SOMENTE JSON válido em Português do Brasil, sem cercas ```markdown extras e sem texto fora do JSON.\n"
        "- Seja direto, curto e cite apenas fatos presentes nos dados recebidos.\n\n"
        "## Lições Aprendidas (Calibração do Prometeu)\n"
        "- (Nenhuma lição extra registrada ainda — o Prometeu atualiza esta seção conforme o desempenho real.)\n"
    )


def sincronizar_enxoval_playbooks() -> list[str]:
    """Garante seção Enxoval + cadeia N1->N2(agy)->N3(claude-code) e termo Tártaro em todos os 15 playbooks."""
    garantir_playbooks()
    atualizados: list[str] = []
    for ag in AGENTES_PLAYBOOK:
        arq = caminho_playbook(ag)
        txt = arq.read_text(encoding="utf-8")
        orig = txt
        txt = re.sub(r"\bquarentena\b", "Tártaro", txt, flags=re.I)
        bloco = _bloco_enxoval(ag)
        if "## Enxoval" in txt:
            m = re.search(r"## Enxoval.*?(?=\n## |\Z)", txt, flags=re.S)
            novo = txt[:m.start()] + bloco + "\n" + txt[m.end():]
            # bloco curto que já traz a cadeia fica, se o oficial cortaria o fim do manual na injeção
            tem_cadeia = "agy" in m.group(0) and "claude-code" in m.group(0)
            if len(novo) <= MAX_CHARS_INJECAO or not tem_cadeia:
                txt = novo
        elif "## Contrato de Saída" in txt:
            txt = txt.replace("## Contrato de Saída", f"{bloco}\n\n## Contrato de Saída", 1)
        elif "## Lições Aprendidas" in txt:
            txt = txt.replace("## Lições Aprendidas", f"{bloco}\n\n## Lições Aprendidas", 1)
        else:
            txt = txt.rstrip() + "\n\n" + bloco + "\n"
        if txt != orig:
            arq.write_text(txt.rstrip() + "\n", encoding="utf-8")
            atualizados.append(ag)
    return atualizados


def garantir_playbooks() -> list[str]:
    """Cria os arquivos `docs/playbooks/<agente>.md` que ainda não existem (nunca sobrescreve edições)."""
    PLAYBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    criados: list[str] = []
    for ag in AGENTES_PLAYBOOK:
        arq = caminho_playbook(ag)
        if not arq.is_file():
            arq.write_text(_render_padrao(ag), encoding="utf-8")
            criados.append(ag)
    return criados


def _contar_licoes(texto: str) -> int:
    m = re.search(r"## Lições Aprendidas.*?\n(.*)", texto, flags=re.S | re.I)
    if not m:
        return 0
    linhas = [ln.strip() for ln in m.group(1).splitlines() if ln.strip().startswith("- ") and "Nenhuma lição extra" not in ln]
    return len(linhas)


def ler_playbook(agente: str) -> dict[str, Any]:
    ag = _validar_nome(agente)
    arq = caminho_playbook(ag)
    if not arq.is_file():
        PLAYBOOKS_DIR.mkdir(parents=True, exist_ok=True)
        arq.write_text(_render_padrao(ag), encoding="utf-8")
    conteudo = arq.read_text(encoding="utf-8")
    h = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()[:8]
    return {
        "agente": ag,
        "arquivo": str(arq),
        "conteudo": conteudo,
        "tamanho_chars": len(conteudo),
        "linhas": len(conteudo.splitlines()),
        "versao_hash": h,
        "licoes_count": _contar_licoes(conteudo),
        "atualizado_em": arq.stat().st_mtime,
    }


def salvar_playbook(agente: str, conteudo: str, *, autor: str = "operador") -> dict[str, Any]:
    ag = _validar_nome(agente)
    txt = (conteudo or "").strip()
    if len(txt) < 40:
        raise ValueError("playbook muito curto (mínimo 40 caracteres)")
    if len(txt) > 12000:
        raise ValueError("playbook grande demais (máximo 12.000 caracteres para caber no num_ctx)")
    PLAYBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    arq = caminho_playbook(ag)
    arq.write_text(txt + "\n", encoding="utf-8")
    audit.record("prometeu", "playbook_atualizado", target=f"{ag}.md", kind=autor[:30], status="ok")
    return ler_playbook(ag)


def anexar_licao(agente: str, licao: str, *, chave: str = "") -> dict[str, Any]:
    """Adiciona uma lição aprendida concreta no `.md` do agente (idempotente, sem duplicar e sem estourar tamanho)."""
    info = ler_playbook(agente)
    txt = info["conteudo"]
    lic = " ".join((licao or "").strip().split())[:260]
    if not lic:
        return {"ok": False, "adicionada": False, "playbook": info}
    tag = f" [{chave}]" if chave else ""
    if (chave and f"[{chave}]" in txt) or lic in txt:
        return {"ok": True, "adicionada": False, "playbook": info}

    marcador = "## Lições Aprendidas"
    if marcador not in txt:
        txt = txt.rstrip() + f"\n\n{marcador} (Calibração do Prometeu)\n- {lic}{tag}\n"
    else:
        antes, depois = txt.split(marcador, 1)
        linhas_dep = depois.splitlines()
        cab = linhas_dep[0] if linhas_dep else ""
        bullets = [ln for ln in linhas_dep[1:] if ln.strip().startswith("- ") and "Nenhuma lição extra" not in ln]
        if chave.startswith("anti_n2_"):
            bullets = [ln for ln in bullets if "[anti_n2_" not in ln]
        bullets.append(f"- {lic}{tag}")
        bullets = bullets[-MAX_LICOES:]
        while len(bullets) > 1 and len(antes + marcador + cab + "\n" + "\n".join(bullets) + "\n") > MAX_CHARS_INJECAO:
            bullets.pop(0)
        txt = antes + marcador + cab + "\n" + "\n".join(bullets) + "\n"

    novo = salvar_playbook(agente, txt, autor="prometeu_autocura")
    return {"ok": True, "adicionada": True, "playbook": novo}


def aplicar_playbook(agente: str, prompt: str, *, max_chars: int = MAX_CHARS_INJECAO) -> tuple[str, dict[str, Any]]:
    """Injeta o Manual `.md` do agente no início do prompt, sem duplicar e respeitando teto de tokens."""
    ag = (agente or "").strip().lower()
    if not _NOME_RE.fullmatch(ag):
        return prompt, {"agente": ag, "versao_hash": None, "injetado": False}
    pb = ler_playbook(ag)
    if "[MANUAL OPERACIONAL DO AGENTE" in (prompt or ""):
        return prompt, {**pb, "injetado": False}
    corpo = pb["conteudo"][:max_chars]
    enriquecido = (
        f"[MANUAL OPERACIONAL DO AGENTE ({ag}.md · v{pb['versao_hash']})]\n"
        f"{corpo}\n"
        "[FIM DO MANUAL OPERACIONAL]\n\n"
        f"{prompt}"
    )
    return enriquecido, {**pb, "injetado": True}


def listar_playbooks() -> list[dict[str, Any]]:
    garantir_playbooks()
    return [
        {k: v for k, v in ler_playbook(ag).items() if k != "conteudo"}
        for ag in AGENTES_PLAYBOOK
    ]
