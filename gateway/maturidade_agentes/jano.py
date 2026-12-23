"""Nível do 🚪 Jano: 9 dimensões medidas do histórico, do git e dos arquivos, mais a padrão (10×10)."""
from __future__ import annotations

from typing import Any

from .. import jano, jano_guardiao
from .base import AgenteColetor, comum_agente, fechar_resultado_agente
from .infra import _n2_label
from .nucleo import _add_padrao_agente, _dim

DIMS_JANO = _dim([
    ("JA01", "🚪", "Porteiro ligado e agendado"), ("JA02", "🧪", "QA configurado e isolado"),
    ("JA03", "📥", "Fila de entregas"), ("JA04", "📦", "Entregas nas últimas 24 h"),
    ("JA05", "🗓️", "Entregas nos últimos 7 dias"), ("JA06", "↩️", "Reprovação e volta"),
    ("JA07", "🧰", "Regras no código"), ("JA08", "✅", "Testes do porteiro"),
    ("JA09", "📜", "Lei dos ambientes e documentação"), ("JA10", "📊", "Governança Jano"),
])


def _texto(*partes) -> str:
    arq = jano.PROD.joinpath(*partes)
    return arq.read_text(encoding="utf-8", errors="ignore") if arq.is_file() else ""


def _verificacoes() -> dict[str, list[tuple[str, bool]]]:
    s = jano_guardiao.coletar_saude()
    hist = jano_guardiao.historico()
    env_qa = _texto("..", "Gateway-qa", ".env") or ((jano.QA / ".env").read_text() if (jano.QA / ".env").is_file() else "")
    porta, lei, hercules = _texto("gateway", "jano.py"), _texto("docs", "LEI_AMBIENTES.md"), _texto("gateway", "hercules.py")
    promover = _texto("gateway", "promover.py")
    existe = lambda *p: jano.PROD.joinpath(*p).is_file()  # noqa: E731

    def taxa(lista, status):
        return sum(h.get("status") == status for h in lista) / len(lista) if lista else 0.0

    def janela(n, lista):
        return [("houve entrega", n > 0), ("2 ou mais", n >= 2), ("5 ou mais", n >= 5),
                ("metade promovida", taxa(lista, "promovido") >= .5), ("80% promovidas", taxa(lista, "promovido") >= .8),
                ("todas promovidas", bool(lista) and taxa(lista, "promovido") == 1),
                ("nenhuma desfeita", taxa(lista, "revertido") == 0), ("nenhuma derrubou a prod", taxa(lista, "prod_caida") == 0),
                ("nenhum conflito", taxa(lista, "conflito") == 0), ("qa nunca sujo", taxa(lista, "qa_sujo") == 0)]

    import time
    dia = [h for h in hist if h.get("quando", 0) >= time.time() - 86400]
    semana = [h for h in hist if h.get("quando", 0) >= time.time() - 7 * 86400]
    return {
        "JA01": [("chave ligada", s["ligado"]), ("plist no repositório", existe("launchd", "com.flose.gateway-jano.plist")),
                 ("roda a cada 2 min", "<integer>120</integer>" in _texto("launchd", "com.flose.gateway-jano.plist")),
                 ("log próprio", "jano.log" in _texto("launchd", "com.flose.gateway-jano.plist")),
                 ("um por vez (trava)", "LOCK_EX" in porta), ("histórico gravado", bool(hist)),
                 ("fila em disco", "def pedir" in porta), ("comando entregar", '"entregar"' in porta),
                 ("comando pedir", '"pedir"' in porta), ("só age ligado", "if ativo():" in porta)],
        "JA02": [(".env do QA existe", s["qa_existe"]), ("marcado como qa", "GATEWAY_AMBIENTE=qa" in env_qa),
                 ("banco próprio", "gateway_qa_db" in env_qa), ("porta própria", "GATEWAY_PORT=3060" in env_qa),
                 ("WhatsApp morto", "127.0.0.1:9" in env_qa), ("sem token do Jira", "JIRA_TOKEN" not in env_qa),
                 ("sem chave NVIDIA", "NVIDIA_API_KEY" not in env_qa), ("ambiente limpo ao subir", "_env_limpo" in porta),
                 ("recusa .env que não é QA", "não é de QA" in porta), ("commit do QA legível", bool(s["qa_commit"]))],
        "JA03": [("fila vazia", s["fila"] == 0), ("até 2 na fila", s["fila"] <= 2), ("até 5 na fila", s["fila"] <= 5),
                 ("até 10 na fila", s["fila"] <= 10), ("nada há mais de 15 min", s["fila_mais_antiga_s"] < 900),
                 ("nada há mais de 1 h", s["fila_mais_antiga_s"] < 3600),
                 ("nada há mais de 3 h", s["fila_mais_antiga_s"] < 10800),
                 ("nada há mais de 6 h", s["fila_mais_antiga_s"] < 21600), ("ramo não repete", "if not arq.exists()" in porta),
                 ("card avisado", "_avisar_card" in porta)],
        "JA04": janela(len(dia), dia),
        "JA05": janela(len(semana), semana),
        "JA06": [("zero reprovadas 7d", s["reprovadas_7d"] == 0), ("até 3 reprovadas", s["reprovadas_7d"] <= 3),
                 ("zero desfeitas 7d", s["revertidas_7d"] == 0), ("até 1 desfeita", s["revertidas_7d"] <= 1),
                 ("zero prod caída", s["prod_caida_7d"] == 0), ("desfaz sem commit por cima", "reset" in porta),
                 ("reverte com commit por cima", "def _desfazer" in porta), ("conflito é abortado", "--abort" in porta),
                 ("reprovado não vai de carona", "def _zerar_qa" in porta),
                 ("motivo gravado", all("motivo" in h for h in hist[-10:]) and bool(hist))],
        "JA07": [("regra sem IA", bool(promover) and "ai_queue" not in promover and "ai_queue" not in porta),
                 ("QA antes da prod", "sobe_qa" in promover), ("volta se a prod falhar", "revertido" in promover),
                 ("diz quando a prod caiu", "prod_caida" in promover), ("protege o próprio código", "PROPRIOS" in porta),
                 ("rotas do QA conferidas", "ROTAS_QA" in porta), ("teste instável roda duas vezes", "_novas_falhas" in porta),
                 ("main que andou é retestada", "não avançou" in porta), ("merge só para a frente", "--ff-only" in porta),
                 ("Hércules entrega por ele", "jano.entregar" in hercules)],
        "JA08": [(n, existe("tests", n)) for n in (
                    "test_jano_entregar.py", "test_jano_juntar.py", "test_promover.py", "test_ambiente.py",
                    "test_ambiente_startup.py", "test_reiniciar_sem_espera_eterna.py", "test_reiniciar_rota_ja_fora.py",
                    "test_lei.py", "test_lei_na_fila.py", "test_jano_guardiao.py")],
        "JA09": [("lei escrita", bool(lei)), ("cita o Jano", "Jano" in lei), ("caminho ramo→qa→main", "qa → main" in lei),
                 ("no CLAUDE.md", "LEI_AMBIENTES" in _texto("CLAUDE.md")), ("no AGENTS.md", "LEI_AMBIENTES" in _texto("AGENTS.md")),
                 ("lei na fila de IA", "lei.com_lei" in _texto("gateway", "ai_queue.py")),
                 ("manual do Jano", existe("docs", "playbooks", "jano.md")), ("doc do guardião", existe("docs", "JANO.md")),
                 ("retrato", existe("gateway", "static", "olimpo", "cena", "jano.jpg")),
                 ("tela de controle", "quadro_do_jano" in _texto("gateway", "controle.py"))],
    }


def avaliar_jano(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("jano")
    ca = comum_agente(ctx, "jano")
    ca["slos_lista"] = jano_guardiao.slos_agente()["slos"]
    for dim, itens in _verificacoes().items():
        for i, (nome, ok) in enumerate(itens, 1):
            c.add(dim, f"{dim.lower()}_{i:02d}", f"{dict((d['id'], d['nome']) for d in DIMS_JANO)[dim]}: {nome}",
                  "sim" if ok else "não", "sim", bool(ok), f"Verifica: {nome}.",
                  "O porteiro da prod precisa disso para não deixar passar o que quebra.", f"Garantir: {nome}.")
    _add_padrao_agente(c, "JA10", "jano", "🚪 Jano", ctx, ca, _n2_label("jano"))
    return fechar_resultado_agente("jano", DIMS_JANO, c.itens, ctx, persistir=persistir)
