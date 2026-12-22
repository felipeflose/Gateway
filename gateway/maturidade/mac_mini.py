"""100 medidas exclusivas de 🗿 Talos (`mac-mini`, prefixo MAC, dimensões M01..M10).

Todas saem de número medido: leituras por minuto, diário de decisões, auditoria, fila, relatórios do macOS e launchd.
Sem leitura no período a medida fica "sem leitura" em amarelo: não conta como boa.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .. import config, db, quiron_memoria, talos
from .base import Coletor, fechar_resultado

DIMENSOES_MAC: tuple[dict[str, str], ...] = (
    {"id": "M01", "icone": "💥", "nome": "Travamentos do Mac"},
    {"id": "M02", "icone": "🔌", "nome": "Sempre ligado: sono, luz e paradas"},
    {"id": "M03", "icone": "🫁", "nome": "Memória livre e pressão"},
    {"id": "M04", "icone": "🌊", "nome": "Swap"},
    {"id": "M05", "icone": "🧱", "nome": "Memória presa"},
    {"id": "M06", "icone": "🧠", "nome": "Fila de IA e modelos"},
    {"id": "M07", "icone": "🧩", "nome": "Programas fora da IA"},
    {"id": "M08", "icone": "💾", "nome": "Disco, a casa do swap"},
    {"id": "M09", "icone": "🛑", "nome": "Decisões do Talos e o efeito delas"},
    {"id": "M10", "icone": "🔎", "nome": "Conselheiro Claude"},
)
H, D = 3600, 86400


def _arquivos(agora: float, padrao: str, dias: float, pasta: Path) -> int:
    return sum(1 for p in Path(pasta).glob(padrao) if agora - p.stat().st_mtime <= dias * D)


def _conta(sql: str, *params) -> int:
    return int((db.one("SELECT COUNT(*) AS n " + sql, params) or {}).get("n") or 0)


def _media(v: list) -> float | None:
    return round(sum(v) / len(v), 2) if v else None


def _pct(v: list, teste) -> float | None:
    return round(100 * sum(1 for x in v if teste(x)) / len(v), 1) if v else None


def _p(v: list, q: float) -> float | None:
    return round(sorted(v)[min(len(v) - 1, int(len(v) * q))], 2) if v else None


def _maior_subida(ls: list[dict], janela: int = 300) -> float | None:
    if not ls:
        return None
    maior, ini = 0.0, 0
    for i, x in enumerate(ls):
        while x["ts"] - ls[ini]["ts"] > janela:
            ini += 1
        maior = max(maior, x["swap_gb"] - min(y["swap_gb"] for y in ls[ini:i + 1]))
    return round(maior, 2)


def medir(agora: float, pasta: Path) -> list[tuple]:
    """(dimensão, id, nome, valor, sinal, meta, por que importa). Valor None = sem leitura."""
    l7 = db.query("SELECT ts, nivel, livre_gb, swap_gb, wired_gb, disco_gb, modelo FROM memoria_leituras WHERE ts>? ORDER BY ts", (agora - 7 * D,))
    l24 = [x for x in l7 if agora - x["ts"] <= D]
    l1 = [x for x in l24 if agora - x["ts"] <= H]
    col = lambda ls, c: [x[c] for x in ls if x[c] is not None]  # noqa: E731
    mx = lambda v: round(max(v), 2) if v else None  # noqa: E731
    mn = lambda v: round(min(v), 2) if v else None  # noqa: E731
    ult = l7[-1] if l7 else {}
    vivo = {m["id"]: m["valor"] for m in talos.todas(agora)}
    lim = talos.limite_swap()
    par7 = talos.paradas(agora)
    par24 = [p for p in par7 if agora - p["ate"] <= D]
    progs = [json.loads(x["programas"]) for x in db.query("SELECT programas FROM memoria_leituras WHERE ts>? ORDER BY ts", (agora - D,))]
    fora = [round(sum(v for k, v in p.items() if k != "Ollama (IA)"), 2) for p in progs]
    pico = lambda nome: mx([p.get(nome, 0.0) for p in progs])  # noqa: E731
    dec = db.query("SELECT * FROM memoria_decisoes WHERE ts>? ORDER BY ts", (agora - 7 * D,))
    d24 = [d for d in dec if agora - d["ts"] <= D]
    maduras = [d for d in dec if d["quem"] == "regra" and agora - d["ts"] > 300]
    hist = db.kv_get("talos_analises") or []
    an = hist[-1] if hist else {}
    jobs = {ln.split("\t")[-1]: ln.split("\t") for ln in talos._sh("launchctl", "list").splitlines() if ln.count("\t") == 2}
    aud = lambda acao, s: _conta("FROM audit_events WHERE action=? AND ts>?", acao, agora - s)  # noqa: E731
    fila = lambda extra, s: _conta(f"FROM ai_tasks WHERE created_at>? AND {extra}", agora - s)  # noqa: E731
    disco = col(l24, "disco_gb")
    d1 = col(l1, "disco_gb")
    queda24 = round(disco[0] - disco[-1], 2) if disco else None
    horas = (l24[-1]["ts"] - l24[0]["ts"]) / H if len(l24) > 1 else 0
    resta = None if not disco else 999.0 if horas < 1 or queda24 <= 0 else round(max(0.0, disco[-1] - 5) / (queda24 / horas), 1)
    logs = sum(p.stat().st_size for p in (config.ROOT / "logs").glob("*") if p.is_file()) / 2**20
    trabalhos_freados: dict[str, int] = {}
    for d in d24:
        if d["acao"] == "frear" and d["ref"]:
            trabalhos_freados[d["ref"]] = trabalhos_freados.get(d["ref"], 0) + 1
    A = lambda pad, dias: _arquivos(agora, pad, dias, pasta)  # noqa: E731
    idades = [(agora - p.stat().st_mtime) / D for pad in quiron_memoria.PADROES for p in Path(pasta).glob(pad)]
    ligado = talos._sh("sysctl", "-n", "kern.boottime").split("sec = ")
    ligado_h = round((agora - float(ligado[1].split(",")[0])) / H, 1) if len(ligado) > 1 else None

    return [
        # M01
        ("M01", "trav_24h", "Travamentos em 24 h", quiron_memoria._travamentos_7d(agora + 6 * D, pasta), "<=", 0, "O objetivo de tudo é zero."),
        ("M01", "trav_7d", "Travamentos em 7 dias", vivo["travamentos_7d"], "<=", 0, "Mostra se o conserto segurou a semana."),
        ("M01", "trav_30d", "Relatórios de travamento em 30 dias", sum(A(p, 30) for p in quiron_memoria.PADROES), "<=", 1, "Tendência do mês."),
        ("M01", "trav_configd", "Quedas do configd em 7 dias", A("configd-*.ips", 7), "<=", 0, "Foi o serviço que travou em 21/12."),
        ("M01", "trav_tela", "Quedas da tela (WindowServer) em 7 dias", A("WindowServer-*.ips", 7), "<=", 0, "Quando ele cai, a sessão fecha e tudo para."),
        ("M01", "trav_panic", "Reinícios forçados (panic) em 7 dias", A("panic-full-*.panic", 7), "<=", 0, "Aqui o Mac inteiro reinicia."),
        ("M01", "trav_spin", "Avisos de sessão congelada em 7 dias", A("*userspace_watchdog_timeout.spin", 7), "<=", 0, "O macOS desistiu de esperar um serviço."),
        ("M01", "trav_jetsam", "Programas mortos por falta de memória em 7 dias", A("JetsamEvent-*.ips", 7), "<=", 0, "Vem antes do travamento."),
        ("M01", "trav_dias", "Dias desde o último travamento", round(min(idades), 1) if idades else 999, ">=", 7, "Quanto maior, melhor."),
        ("M01", "trav_ligado", "Horas desde que o Mac ligou", ligado_h, ">=", 24, "Pouco tempo ligado indica reinício recente."),
        # M02
        ("M02", "lig_acordado", "Mac impedido de dormir (1 = sim)", vivo["mac_acordado"], ">=", 1, "Dormindo, tudo para por ~15 min de cada vez."),
        ("M02", "lig_servico", "Serviço que segura o sono está rodando (1 = sim)", int(jobs.get("com.flose.mac-acordado", ["-"])[0].isdigit()), ">=", 1, "Sem ele, o Mac volta a dormir."),
        ("M02", "lig_luz", "Religa sozinho após falta de luz (1 = sim)", vivo["religa_apos_luz"], ">=", 1, "Pede a senha do Felipe: sudo pmset -a autorestart 1."),
        ("M02", "lig_min24", "Minutos parado em 24 h", round(sum(p["min"] for p in par24), 1), "<=", 5, "Tempo sem nenhuma leitura."),
        ("M02", "lig_min7", "Minutos parado em 7 dias", vivo["minutos_parado_7d"], "<=", 10, "Queda, sono ou tela de senha."),
        ("M02", "lig_maior24", "Maior parada em 24 h (min)", max((p["min"] for p in par24), default=0), "<=", 5, "Tempo até tudo voltar."),
        ("M02", "lig_maior7", "Maior parada em 7 dias (min)", vivo["maior_parada_7d_min"], "<=", 5, "Em 21/12 foram 117 minutos."),
        ("M02", "lig_n24", "Paradas em 24 h", len(par24), "<=", 1, "Um reinício do Gateway não chega a contar."),
        ("M02", "lig_n7", "Paradas em 7 dias", len(par7), "<=", 2, "Muitas paradas curtas são sinal de sono."),
        ("M02", "lig_cobertura", "Leituras feitas na última hora (%)", round(100 * min(1, len(l1) / max(1, min(60, (agora - l7[0]["ts"]) / 60)))) if l7 else None, ">=", 90, "Talos só protege o que enxerga."),
        # M03
        ("M03", "liv_agora", "Memória livre agora (GB)", vivo["livre_gb"], ">=", 1.5, "Folga para o sistema respirar."),
        ("M03", "liv_min1", "Menor memória livre na última hora (GB)", mn(col(l1, "livre_gb")), ">=", 1.0, "O pior momento é o que trava."),
        ("M03", "liv_min24", "Menor memória livre em 24 h (GB)", mn(col(l24, "livre_gb")), ">=", 0.8, "O pior momento do dia."),
        ("M03", "liv_min7", "Menor memória livre em 7 dias (GB)", mn(col(l7, "livre_gb")), ">=", 0.5, "O pior momento da semana."),
        ("M03", "liv_media", "Memória livre média em 24 h (GB)", _media(col(l24, "livre_gb")), ">=", 3.0, "Mostra se o Mac vive apertado."),
        ("M03", "liv_p5", "Memória livre nos 5% piores minutos (GB)", _p(col(l24, "livre_gb"), .05), ">=", 1.2, "Ignora picos isolados."),
        ("M03", "liv_aperto", "Tempo com menos de 1,5 GB livre em 24 h (%)", _pct(col(l24, "livre_gb"), lambda v: v < 1.5), "<=", 5, "Aperto longo vira swap."),
        ("M03", "liv_aviso", "Tempo com aviso de pressão em 24 h (%)", _pct(col(l24, "nivel"), lambda v: v >= 2), "<=", 10, "O macOS já está pedindo ajuda."),
        ("M03", "liv_critico", "Tempo em pressão crítica em 24 h (%)", _pct(col(l24, "nivel"), lambda v: v >= 4), "<=", 0, "Perto do travamento."),
        ("M03", "liv_nivel", "Nível de pressão na última leitura (1 = normal)", ult.get("nivel"), "<=", 1, "Situação do momento."),
        # M04
        ("M04", "swp_agora", "Swap agora (GB)", vivo["swap_gb"], "<=", 4.5, "Em 21/12 chegou a 8,4 GB antes da queda."),
        ("M04", "swp_max1", "Maior swap na última hora (GB)", mx(col(l1, "swap_gb")), "<=", 5.0, "Pico recente."),
        ("M04", "swp_max24", "Maior swap em 24 h (GB)", mx(col(l24, "swap_gb")), "<=", 6.0, "Passou disso, o freio deveria ter agido."),
        ("M04", "swp_max7", "Maior swap em 7 dias (GB)", mx(col(l7, "swap_gb")), "<=", 6.5, "Pico da semana."),
        ("M04", "swp_media", "Swap médio em 24 h (GB)", _media(col(l24, "swap_gb")), "<=", 4.0, "Mostra se ele vive alto."),
        ("M04", "swp_acima", "Tempo acima do limite do freio em 24 h (%)", _pct(col(l24, "swap_gb"), lambda v: v >= lim), "<=", 1, "O freio precisa ser rápido."),
        ("M04", "swp_sobe", "Subida do swap em 5 min (GB)", vivo["subida_swap_5min_gb"], "<=", 2.0, "Foi o sinal antes da queda."),
        ("M04", "swp_sobe24", "Maior subida em 5 min nas 24 h (GB)", _maior_subida(l24), "<=", 2.0, "Mede o susto do dia."),
        ("M04", "swp_margem", "Distância até o freio (GB)", round(lim - vivo["swap_gb"], 2), ">=", 1.0, "Quanto falta para Talos agir."),
        ("M04", "swp_limite", "Limite do freio em uso (GB)", lim, "<=", talos.SWAP_MAX_GB, "O Claude só ajusta dentro da faixa."),
        # M05
        ("M05", "pre_agora", "Memória presa agora (GB)", vivo["wired_gb"], "<=", 12.5, "O Mac não consegue liberar esta parte."),
        ("M05", "pre_max1", "Maior memória presa na última hora (GB)", mx(col(l1, "wired_gb")), "<=", 12.0, "Pico recente."),
        ("M05", "pre_max24", "Maior memória presa em 24 h (GB)", mx(col(l24, "wired_gb")), "<=", 12.5, "Em 21/12 eram 11,9 GB."),
        ("M05", "pre_max7", "Maior memória presa em 7 dias (GB)", mx(col(l7, "wired_gb")), "<=", 13.0, "Pico da semana."),
        ("M05", "pre_media", "Memória presa média em 24 h (GB)", _media(col(l24, "wired_gb")), "<=", 9.0, "Modelo grande o dia todo sobe este número."),
        ("M05", "pre_p95", "Memória presa nos 5% piores minutos (GB)", _p(col(l24, "wired_gb"), .95), "<=", 12.0, "Ignora picos isolados."),
        ("M05", "pre_alta", "Tempo com mais de 12 GB presos em 24 h (%)", _pct(col(l24, "wired_gb"), lambda v: v > 12), "<=", 5, "Sobra pouco para o resto."),
        ("M05", "pre_sem_ia", "Memória presa média sem modelo rodando (GB)", _media([x["wired_gb"] for x in l24 if not x["modelo"]]), "<=", 5.0, "Se é alta, algum modelo ficou para trás."),
        ("M05", "pre_varia", "Variação da memória presa na última hora (GB)", round(max(col(l1, "wired_gb")) - min(col(l1, "wired_gb")), 2) if l1 else None, "<=", 11.0, "Troca de modelo grande por grande."),
        ("M05", "pre_fatia", "Parte da memória total que está presa (%)", round(100 * ult["wired_gb"] / 16) if ult else None, "<=", 75, "Acima disso, o resto vai para o swap."),
        # M06
        ("M06", "ia_trocas1", "Trocas de modelo em 1 h", vivo["trocas_modelo_1h"], "<=", 20, "Cada troca carrega vários GB de novo."),
        ("M06", "ia_trocas24", "Trocas de modelo por hora, média de 24 h", round(sum(1 for a, b in zip(l24, l24[1:]) if a["modelo"] and b["modelo"] and a["modelo"] != b["modelo"]) / max(1, horas), 1) if l24 else None, "<=", 15, "Ritmo do dia, visto nas leituras."),
        ("M06", "ia_cedeu1", "Tarefas cortadas na última hora", aud("cedeu_a_vez", H), "<=", 3, "Trabalho cortado é refeito."),
        ("M06", "ia_cedeu24", "Tarefas cortadas em 24 h", vivo["cedeu_a_vez_24h"], "<=", 40, "Gasta memória à toa."),
        ("M06", "ia_critico1", "Memória crítica sem alívio na última hora", aud("memory_critical", H), "<=", 0, "Faltou memória e nada foi solto."),
        ("M06", "ia_critico24", "Memória crítica sem alívio em 24 h", vivo["critico_sem_alivio_24h"], "<=", 0, "O mesmo, no dia."),
        ("M06", "ia_negadas", "Pedidos de IA recusados por falta de memória em 24 h", aud("denied_memory", D) + aud("denied_memory_total", D), "<=", 5, "O freio não pode parar a fila."),
        ("M06", "ia_modelos", "Modelos diferentes usados na última hora", _conta("FROM (SELECT DISTINCT model FROM ai_tasks WHERE started_at>? AND model NOT LIKE ? AND model NOT LIKE ?) x", agora - H, "nvidia/%", "claude/%"), "<=", 5, "Menos variedade, menos troca."),
        ("M06", "ia_espera", "Tarefas esperando há mais de 30 min", _conta("FROM ai_tasks WHERE status='queued' AND created_at<? AND created_at>?", agora - 1800, agora - D), "<=", 3, "Proteger a memória não pode travar a fila."),
        ("M06", "ia_andou", "Tarefas concluídas na última hora", fila("status='completed'", H), ">=", 1, "A fila está viva."),
        # M07
        ("M07", "prg_agora", "Programas fora da IA agora (GB)", vivo["fora_da_ia_gb"] if progs else None, "<=", 5.0, "O que sobra para a IA depende disto."),
        ("M07", "prg_max", "Maior soma fora da IA em 24 h (GB)", mx(fora), "<=", 6.5, "Pico do dia."),
        ("M07", "prg_chrome", "Pico do Chrome em 24 h (GB)", pico("Chrome"), "<=", 1.5, "Abas abertas custam memória."),
        ("M07", "prg_code", "Pico do VS Code em 24 h (GB)", pico("VS Code"), "<=", 1.0, "Janelas e extensões abertas."),
        ("M07", "prg_claude", "Pico do Claude em 24 h (GB)", pico("Claude"), "<=", 1.0, "Sessões esquecidas somam."),
        ("M07", "prg_agy", "Pico do agy em 24 h (GB)", pico("agy"), "<=", 0.7, "Há sessões abertas há dias."),
        ("M07", "prg_java", "Pico do Java em 24 h (GB)", pico("Java"), "<=", 1.5, "Catálogo e busca."),
        ("M07", "prg_pg", "Pico do PostgreSQL em 24 h (GB)", pico("PostgreSQL"), "<=", 1.0, "Bancos de todas as apps."),
        ("M07", "prg_python", "Pico do Python em 24 h (GB)", pico("Python"), "<=", 3.0, "Gateway, vídeos e suítes de teste."),
        ("M07", "prg_outros", "Pico do sistema e outros em 24 h (GB)", pico("Sistema e outros"), "<=", 3.0, "Se sobe, há programa novo pesado."),
        # M08
        ("M08", "dsk_agora", "Disco livre agora (GB)", vivo["disco_livre_gb"] if ult else None, ">=", 15, "O swap mora no disco."),
        ("M08", "dsk_min24", "Menor disco livre em 24 h (GB)", mn(disco), ">=", 12, "O pior momento do dia."),
        ("M08", "dsk_min7", "Menor disco livre em 7 dias (GB)", mn(col(l7, "disco_gb")), ">=", 10, "O pior momento da semana."),
        ("M08", "dsk_media", "Disco livre médio em 24 h (GB)", _media(disco), ">=", 18, "Folga de verdade."),
        ("M08", "dsk_queda24", "Quanto o disco encheu em 24 h (GB)", queda24, "<=", 5, "Crescimento sem dono."),
        ("M08", "dsk_queda1", "Quanto o disco encheu na última hora (GB)", round(d1[0] - d1[-1], 2) if d1 else None, "<=", 3, "Download ou swap crescendo."),
        ("M08", "dsk_resta", "Horas até sobrar 5 GB, no ritmo de hoje", resta, ">=", 72, "Dá tempo de agir antes."),
        ("M08", "dsk_aperto", "Tempo com menos de 15 GB livres em 24 h (%)", _pct(disco, lambda v: v < 15), "<=", 5, "Aperto longo no disco."),
        ("M08", "dsk_swap", "Disco que sobra se o swap chegar ao limite (GB)", round(disco[-1] - max(0, lim - vivo["swap_gb"]), 1) if disco else None, ">=", 10, "O swap precisa caber."),
        ("M08", "dsk_logs", "Tamanho dos logs do Gateway (MB)", round(logs), "<=", 1000, "Log não pode comer o disco."),
        # M09
        ("M09", "dec_ajudou", "Ações que aliviaram a memória em 7 dias (%)", vivo["acoes_que_ajudaram_pct"], ">=", 70, "Se cair, a regra está errada."),
        ("M09", "dec_nada", "Alertas sem nada a soltar em 24 h", vivo["alertas_sem_acao_24h"], "<=", 2, "O peso está em algo que Talos não fecha."),
        ("M09", "dec_freio1", "Freios na última hora", aud("freio_memoria", H), "<=", 1, "Freio repetido atrasa a fila."),
        ("M09", "dec_freio24", "Freios em 24 h", vivo["freios_24h"], "<=", 3, "Muitos freios = a causa continua lá."),
        ("M09", "dec_total", "Decisões da regra em 24 h", sum(1 for d in d24 if d["quem"] == "regra"), "<=", 10, "O normal é não precisar agir."),
        ("M09", "dec_motivo", "Decisões com o motivo escrito em 7 dias (%)", _pct(dec, lambda d: bool(d["porque"])) if dec else 100, ">=", 100, "Toda ação tem de ser explicada."),
        ("M09", "dec_efeito", "Decisões com o efeito medido em 7 dias (%)", _pct(maduras, lambda d: d["ajudou"] is not None) if maduras else 100, ">=", 100, "Sem medir depois, não há prova."),
        ("M09", "dec_repete", "Tarefas freadas 2 vezes em 24 h", sum(1 for n in trabalhos_freados.values() if n >= 2), "<=", 1, "A mesma tarefa insiste em não caber."),
        ("M09", "dec_solta", "Vezes que soltou modelos em 24 h", sum(1 for d in d24 if d["acao"] == "soltar_modelos"), "<=", 10, "Modelo parado não deveria ficar na memória."),
        ("M09", "dec_pulso", "Segundos desde a última leitura", round(agora - ult["ts"]) if ult else None, "<=", 120, "Talos está acordado?"),
        # M10
        ("M10", "cla_horas", "Horas desde a última análise", vivo["horas_sem_analise"], "<=", 8, "O segundo par de olhos está vivo?"),
        ("M10", "cla_n24", "Análises em 24 h", sum(1 for h in hist if agora - h["quando"] <= D), "<=", 8, "Teto para não gastar a assinatura."),
        ("M10", "cla_min", "Análises em 7 dias", sum(1 for h in hist if agora - h["quando"] <= 7 * D), ">=", 1, "Pelo menos uma por semana, sempre."),
        ("M10", "cla_job", "Conferência de 30 min instalada (1 = sim)", int("com.flose.gateway-talos" in jobs), ">=", 1, "É ela que chama o Claude."),
        ("M10", "cla_falhou", "Última conferência terminou com erro (0 = não)", int(jobs.get("com.flose.gateway-talos", ["", "0"])[1] not in ("0", "-")), "<=", 0, "Login vencido ou Gateway fora."),
        ("M10", "cla_risco", "Risco na última análise (1 baixo, 2 médio, 3 alto)", {"baixo": 1, "medio": 2, "médio": 2, "alto": 3}.get(an.get("risco")), "<=", 1, "A opinião do Claude em um número."),
        ("M10", "cla_alto", "Análises de risco alto em 7 dias", sum(1 for h in hist if h.get("risco") == "alto" and agora - h["quando"] <= 7 * D), "<=", 0, "Cada uma avisa no WhatsApp."),
        ("M10", "cla_recusa", "Pedidos do Claude recusados em 7 dias", sum(1 for d in dec if d["quem"] == "claude" and d["resultado"].startswith("recusada")), "<=", 0, "Ele tentou algo fora da lista."),
        ("M10", "cla_ajuste", "Mudanças no limite do freio em 7 dias", sum(1 for d in dec if d["acao"] == "ajustar_limite_swap"), "<=", 3, "Limite que muda sempre não é limite."),
        ("M10", "cla_causa", "Última análise explica a causa (1 = sim)", int(bool(an.get("causa")) and not an["causa"].lower().startswith("não sei")) if an else None, ">=", 1, "\"Não sei\" é honesto, mas pede mais dados."),
    ]


def avaliar(ctx: dict[str, Any], *, persistir: bool = True, pasta: Path | None = None) -> dict[str, Any]:
    c = Coletor("MAC")
    for dim, mid, nome, v, sinal, meta, porque in medir(float(ctx.get("now") or time.time()), pasta or quiron_memoria.RELATORIOS):
        ok = v is not None and (v <= meta if sinal == "<=" else v >= meta)
        c.add(dim, f"mac_{mid}", nome, "sem leitura" if v is None else v, f"{sinal} {meta}", ok,
              "Medida pelo Talos no próprio Mac.", porque,
              "Esperar as leituras chegarem." if v is None else f"Trazer para {sinal} {meta}; veja o diário na aba 🗿 Talos.", warn=v is None)
    return fechar_resultado("mac-mini", DIMENSOES_MAC, c.itens, ctx, persistir=persistir)
