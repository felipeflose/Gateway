"""Motor de 100 Métricas de Performance do 💪 Hércules Contra os Erros (HP01–HP10 × 10 = HRP-001..HRP-100).

Mede exclusivamente RESULTADOS REAIS em batalha (sem checagens estáticas de código):
  HP01: Taxa de Vitória & Eliminação de Monstros
  HP02: Redução de Ocorrências & Pontos de Gravidade
  HP03: Conversão do Funil de Rodadas
  HP04: Velocidade & Cadência de Combate
  HP05: Saldo Líquido & Pressão do Tártaro
  HP06: Cobertura por Categoria de Erro
  HP07: Cobertura por Agente, Lei & Sócrates
  HP08: Eficiência dos Motores em Batalha
  HP09: Qualidade & Precisão dos Consertos
  HP10: Estabilidade Operacional & Tendência Semanal
"""
from __future__ import annotations

import json
import time
from typing import Any

from . import cura, db, forja_nvidia, hercules, iolau, olimpo
from .maturidade.base import Coletor, classificar_nivel

AGENTE = "hercules_perf"
PREFIXO = "HRP"
CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

DIMENSOES_PERF: tuple[dict[str, str], ...] = (
    {"id": "HP01", "nome": "HP01 · Vitórias & Eliminação de Monstros"},
    {"id": "HP02", "nome": "HP02 · Redução de Ocorrências & Pontos"},
    {"id": "HP03", "nome": "HP03 · Conversão do Funil de Rodadas"},
    {"id": "HP04", "nome": "HP04 · Velocidade & Cadência de Combate"},
    {"id": "HP05", "nome": "HP05 · Saldo Líquido & Pressão do Tártaro"},
    {"id": "HP06", "nome": "HP06 · Cobertura por Categoria de Erro"},
    {"id": "HP07", "nome": "HP07 · Cobertura por Agente, Lei & Sócrates"},
    {"id": "HP08", "nome": "HP08 · Eficiência dos Motores em Batalha"},
    {"id": "HP09", "nome": "HP09 · Qualidade & Precisão dos Consertos"},
    {"id": "HP10", "nome": "HP10 · Estabilidade & Tendência Semanal"},
)

_ENTREGUES = ("aplicado", "vencido", "parcial")
_CONFERIDOS = ("vencido", "parcial", "sem_efeito", "revertido")


def limpar_cache() -> None:
    _CACHE.clear()


def _q1(sql: str, params: tuple = (), default: Any = 0) -> Any:
    try:
        r = db.one(sql, params)
        if not r:
            return default
        return next(iter(r.values()))
    except Exception:
        return default


def _qall(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return db.query(sql, params)
    except Exception:
        return []


def _p95(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, int(0.95 * (len(s) - 1)))
    return float(s[idx])


def _j(v: Any) -> Any:
    try:
        return json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v
    except Exception:
        return v


def _coletar_contexto() -> dict[str, Any]:
    now = time.time()
    h6 = now - 6 * 3600
    h24 = now - 86400
    d3 = now - 3 * 86400
    d7 = now - 7 * 86400
    hercules._tabela()
    iolau._tabela()
    cura._tabela()
    forja_nvidia._tabela()

    trabs = _qall("SELECT * FROM hercules_trabalhos ORDER BY criado_em DESC LIMIT 500")
    trabs_24 = [t for t in trabs if float(t.get("criado_em") or 0) >= h24]
    trabs_7d = [t for t in trabs if float(t.get("criado_em") or 0) >= d7]
    acoes_iolau = _qall("SELECT * FROM iolau_acoes ORDER BY criado_em DESC LIMIT 300")
    erros_ab = _qall("SELECT * FROM tartaro_erros WHERE status='aberto'")
    erros_res = _qall("SELECT erro_id, origem, agente, categoria_erro, motivo, criado_em, resolvido_em FROM tartaro_erros WHERE status='resolvido'")
    provas = _qall("SELECT modelo, ok, criado_em FROM prometeu_nvidia_provas WHERE criado_em >= ?", (h24,))
    ai_tasks = _qall("SELECT status, model, duration_s, created_at FROM ai_tasks WHERE created_at >= ? AND category IN ('hercules', 'iolau')", (h24,))
    curas_7d = _qall("SELECT status, criado_em FROM curas_manuais WHERE criado_em >= ?", (d7,))

    soc_24 = int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE veredito<>'OK' AND status NOT LIKE 'resolvido%' AND criado_em >= ?", (h24,), 0) or 0)
    soc_3d = int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE veredito<>'OK' AND status NOT LIKE 'resolvido%' AND criado_em >= ?", (d3,), 0) or 0)
    nota_soc = db.kv_get("socrates_nota", None) or {}
    soc_tot = int(nota_soc.get("total") or 0)
    soc_bons = int(nota_soc.get("bons") or 0)

    try:
        fams = hercules.familias()
    except Exception:
        fams = []

    return {
        "now": now, "h6": h6, "h24": h24, "d7": d7,
        "trabs": trabs, "trabs_24": trabs_24, "trabs_7d": trabs_7d,
        "acoes_iolau": acoes_iolau, "erros_ab": erros_ab, "erros_res": erros_res,
        "provas": provas, "ai_tasks": ai_tasks, "curas_7d": curas_7d,
        "soc_24": soc_24, "soc_3d": soc_3d, "soc_tot": soc_tot, "soc_bons": soc_bons,
        "fams": fams,
    }


def calcular_performance_hercules(
    *,
    forcar: bool = False,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    """Calcula e persiste as 100 métricas de performance real do 💪 Hércules contra os erros (`HRP-001`..`HRP-100`)."""
    t0 = time.time()
    cached = _CACHE.get(AGENTE)
    if not forcar and cached and (t0 - cached[0]) < CACHE_TTL_S and not dimensao and not status and incluir_metricas:
        return cached[1]

    ctx = _coletar_contexto()
    now, h6, h24, d7 = ctx["now"], ctx["h6"], ctx["h24"], ctx["d7"]
    trabs = ctx["trabs"]
    trabs_24 = ctx["trabs_24"]
    trabs_7d = ctx["trabs_7d"]
    erros_ab = ctx["erros_ab"]
    erros_res = ctx["erros_res"]
    acoes_iolau = ctx["acoes_iolau"]
    fams = ctx["fams"]

    entregues = [t for t in trabs if t.get("status") in _ENTREGUES]
    entregues_24 = [t for t in trabs_24 if t.get("status") in _ENTREGUES]
    entregues_7d = [t for t in trabs_7d if t.get("status") in _ENTREGUES]
    conferidos = [t for t in trabs if t.get("status") in _CONFERIDOS]
    vencidos = [t for t in trabs if t.get("status") == "vencido"]
    parciais = [t for t in trabs if t.get("status") == "parcial"]
    vitorias = vencidos + parciais
    lei_quem = olimpo.LEI_FILA | olimpo.LEI_ESTEIRA | olimpo.LEI_ROTEIRO

    c = Coletor(PREFIXO)

    # ---------------- HP01: Vitórias & Eliminação de Monstros (HRP-001..HRP-010)
    c.add("HP01", "hp01_vencidos_total", "Monstros completamente zerados (`vencido`)",
          len(vencidos), ">= 1", len(vencidos) >= 1,
          "Trabalhos em que a família de erro parou de ocorrer após 20 h.",
          "Prova definitiva de eliminação do problema em produção.",
          "Aguardar janela de 20 h dos aplicados e manter consertos na causa raiz.", nv=3)
    c.add("HP01", "hp01_parciais_total", "Monstros reduzidos em mais de 50% (`parcial`)",
          len(parciais), ">= 1", len(parciais) >= 1,
          "Trabalhos conferidos em que a taxa diária caiu pela metade ou mais.",
          "Mostra redução expressiva mesmo em famílias com múltiplas causas.",
          "Atacar causas secundárias das famílias parciais.", nv=3)
    taxa_vit = round(len(vitorias) / len(conferidos) * 100, 1) if conferidos else 0.0
    c.add("HP01", "hp01_taxa_vitoria_real", "Taxa real de vitórias entre consertos conferidos",
          f"{taxa_vit}% ({len(vitorias)}/{len(conferidos)})" if conferidos else "0/0 (sem conf.)", ">= 50%",
          bool(conferidos) and taxa_vit >= 50.0,
          "Proporção de `(vencido + parcial)` sobre todos os trabalhos conferidos.",
          "Mede assertividade real das mudanças que chegam em produção.",
          "Garantir testes que reproduzam fielmente o erro antes de aplicar.", nv=4, warn=bool(entregues) and not conferidos)
    taxa_venc = round(len(vencidos) / len(conferidos) * 100, 1) if conferidos else 0.0
    c.add("HP01", "hp01_taxa_vencido_puro", "Taxa de eliminação total (`vencido`) entre conferidos",
          f"{taxa_venc}% ({len(vencidos)}/{len(conferidos)})" if conferidos else "0/0", ">= 30%",
          bool(conferidos) and taxa_venc >= 30.0,
          "Percentual de conferidos que zeraram 100% as novas ocorrências.",
          "Separa cura definitiva de paliativo.",
          "Priorizar solução definitiva na causa raiz.", nv=4, warn=bool(entregues) and not conferidos)
    vit_7d = [t for t in trabs_7d if t.get("status") in ("vencido", "parcial")]
    c.add("HP01", "hp01_vitorias_7d", "Vitórias conquistadas nos últimos 7 dias",
          len(vit_7d), ">= 1", len(vit_7d) >= 1,
          "Contagem de trabalhos `vencido` ou `parcial` iniciados na última semana.",
          "Mede ritmo recente de resolução de monstros.",
          "Manter fluxo contínuo de aplicações até a conferência de 20 h.", nv=3)
    fams_venc = {(t.get("categoria"), t.get("origem"), t.get("agente")) for t in vencidos}
    c.add("HP01", "hp01_familias_distintas_vencidas", "Famílias únicas de erro já eliminadas",
          len(fams_venc), ">= 1", len(fams_venc) >= 1,
          "Quantidade de famílias `(categoria, origem, agente)` distintas vencidas.",
          "Mede avanço real na lista dos 12 trabalhos do Hércules.",
          "Converter aplicados em vencidos após a janela de conferência.", nv=3)
    res_hi = [e for e in erros_res if any(k in str(e.get("motivo") or "") for k in ("Hércules", "Iolau")) or e.get("origem") in ("hercules", "iolau")]
    c.add("HP01", "hp01_erros_resolvidos_hercules", "Erros encerrados diretamente por Hércules/Iolau no Tártaro",
          len(res_hi), ">= 5", len(res_hi) >= 5,
          "Registros `status='resolvido'` com resolução atribuída a Hércules/Iolau.",
          "Mostra baixa direta real no estoque de erros do Tártaro.",
          "Fechar famílias vencidas e erros superados via conferência/Iolau.", nv=2)
    vit_lei = [t for t in vitorias if {str(t.get("origem") or ""), str(t.get("agente") or "")} & lei_quem]
    c.add("HP01", "hp01_vitorias_lei_critica", "Vitórias em famílias protegidas por lei (fila/esteira/roteiro)",
          len(vit_lei), ">= 1", len(vit_lei) >= 1,
          "Monstros vencidos/feridos pertencentes às leis centrais do projeto.",
          "Garante que o ganho acontece onde mais importa para o Gateway e apps.",
          "Atacar topo da pauta do Olimpo (fila e esteira).", nv=4)
    seq_ok = 0
    for t in conferidos:
        if t.get("status") in ("vencido", "parcial"):
            seq_ok += 1
        else:
            break
    c.add("HP01", "hp01_sequencia_sem_derrota", "Sequência atual de conferências sem `sem_efeito`/`revertido`",
          seq_ok, ">= 2", seq_ok >= 2,
          "Vitórias consecutivas nas últimas conferências pós-aplicação.",
          "Mede consistência de acerto sem regressão.",
          "Conferir e acertar os próximos consertos em observação.", nv=4, warn=seq_ok == 1)
    c.add("HP01", "hp01_taxa_aplicado_ou_vitoria", "Total de entregas efetivas em produção (`aplicado` + vitórias)",
          len(entregues), ">= 5", len(entregues) >= 5,
          "Total acumulado de correções que passaram nas travas e entraram no código real.",
          "Mostra volume concreto de trabalho produtivo entregue.",
          "Converter rodadas em patches aplicados com teste verde.", nv=2)

    # ---------------- HP02: Redução de Ocorrências & Pontos (HRP-011..HRP-020)
    poupadas = sum(max(0.0, float(t.get("ocorr_antes") or 0) - float(t.get("ocorr_depois") or 0))
                   for t in conferidos if t.get("ocorr_antes") is not None and t.get("ocorr_depois") is not None)
    # Em conferências onde ocorr_depois mede o total acumulado desde o início, a redução de taxa se mede comparando taxa_antes vs novas/dia:
    red_taxas: list[float] = []
    for t in conferidos:
        if t.get("ocorr_antes") is None or t.get("ocorr_depois") is None or not t.get("aplicado_em") or not t.get("avaliado_em"):
            continue
        dias = max(1.0, (float(t["avaliado_em"]) - float(t["aplicado_em"])) / 86400.0)
        novas = (float(t["ocorr_depois"]) - float(t["ocorr_antes"])) / dias
        antes_taxa = float(t.get("taxa_antes") or 0.0)
        if antes_taxa > 0:
            red_taxas.append((antes_taxa - novas) / antes_taxa * 100.0)
    c.add("HP02", "hp02_ocorr_poupadas_total", "Redução positiva de taxa em trabalhos conferidos",
          f"{sum(1 for x in red_taxas if x > 0)}/{len(red_taxas)}" if red_taxas else "0/0", ">= 1",
          any(x > 0 for x in red_taxas),
          "Conferências cuja taxa diária caiu após o patch aplicado.",
          "Comprova desaceleração real dos erros após a mudança.",
          "Conferir famílias aplicadas e comparar taxa antes vs depois.", nv=3)
    taxas_antes = [float(t["taxa_antes"]) for t in entregues if t.get("taxa_antes") is not None]
    med_taxa_antes = round(sum(taxas_antes) / len(taxas_antes), 1) if taxas_antes else 0.0
    c.add("HP02", "hp02_taxa_antes_media", "Pressão média antes do conserto (`taxa_antes` nos entregues)",
          f"{med_taxa_antes}/dia" if taxas_antes else "0/dia", ">= 1.0/dia", med_taxa_antes >= 1.0,
          "Média de ocorrências/dia das famílias efetivamente atacadas.",
          "Garante que o Hércules está atacando monstros relevantes e não ruído mínimo.",
          "Atacar famílias vivas de alta recorrência na pauta.", nv=2)
    med_red = round(sum(red_taxas) / len(red_taxas), 1) if red_taxas else 0.0
    c.add("HP02", "hp02_reducao_taxa_familia", "Redução percentual média da taxa diária nas famílias conferidas",
          f"{med_red}%" if red_taxas else "aguardando conf.", ">= 50%",
          bool(red_taxas) and med_red >= 50.0,
          "Queda percentual média de ocorrências/dia após 20 h da aplicação.",
          "KPI principal de eficácia contra reincidência da família.",
          "Eliminar a causa raiz para derrubar a taxa diária a zero.", nv=4, warn=bool(entregues) and not red_taxas)
    pts_24 = round(sum(float(t.get("pontos") or 0) for t in entregues_24), 1)
    c.add("HP02", "hp02_peso_aplicado_24h", "Pontos de gravidade atacados e aplicados nas últimas 24 h",
          pts_24, ">= 10", pts_24 >= 10.0,
          "Soma de `pontos` das famílias com entrega aplicada nas últimas 24 h.",
          "Mede impacto diário ponderado pela gravidade dos erros.",
          "Aplicar consertos para as famílias mais pesadas do Tártaro.", nv=3)
    pts_7d = round(sum(float(t.get("pontos") or 0) for t in entregues_7d), 1)
    c.add("HP02", "hp02_peso_aplicado_7d", "Pontos acumulados em entregas nos últimos 7 dias",
          pts_7d, ">= 50", pts_7d >= 50.0,
          "Volume ponderado de gravidade combatida na última semana.",
          "Mostra consistência semanal contra monstros pesados.",
          "Manter entregas contínuas em famílias de alto peso.", nv=3)
    oc_crit = sum(int(e.get("ocorrencias") or 0) for e in erros_ab if e.get("severidade") == "critica")
    c.add("HP02", "hp02_ocorr_abertas_criticas", "Ocorrências abertas de severidade `critica` no Tártaro",
          oc_crit, "<= 10", oc_crit <= 10,
          "Soma de ocorrências abertas em erros críticos.",
          "Erros críticos travam diretamente fila, dados ou segurança.",
          "Zerar famílias críticas no topo da pauta.", nv=3, warn=oc_crit <= 50)
    oc_alt = sum(int(e.get("ocorrencias") or 0) for e in erros_ab if e.get("severidade") == "alta")
    c.add("HP02", "hp02_ocorr_abertas_altas", "Ocorrências abertas de severidade `alta` no Tártaro",
          oc_alt, "<= 500", oc_alt <= 500,
          "Soma de ocorrências abertas de severidade alta.",
          "Redução indica saneamento estrutural de fila e esteira.",
          "Priorizar erros altos mais frequentes.", nv=4, warn=oc_alt <= 3000)
    tot_oc_ab = sum(int(e.get("ocorrencias") or 0) for e in erros_ab)
    dens = round(tot_oc_ab / len(erros_ab), 2) if erros_ab else 0.0
    c.add("HP02", "hp02_media_ocorr_por_erro", "Densidade média de repetições por erro aberto no Tártaro",
          dens, "<= 4.0", dens <= 4.0,
          "Razão `ocorrências abertas / registros abertos`.",
          "Densidade alta mostra erros em loop repetindo dezenas de vezes.",
          "Cortar loops de repetição e retries sem backoff.", nv=3, warn=dens <= 6.0)
    pioras_glob = [t for t in conferidos if t.get("status") == "revertido"]
    c.add("HP02", "hp02_impacto_global_neutro", "Zero conferências revertidas por piorar o Tártaro global (>10%)",
          len(pioras_glob), "= 0", len(pioras_glob) == 0,
          "Quantidade de consertos que tiveram de ser desfeitos por regressão.",
          "Garante que o Hércules melhora sem efeitos colaterais globais.",
          "Validar efeitos globais antes de aceitar mudanças amplas.", nv=2)
    recorr_50 = sum(1 for e in erros_ab if int(e.get("ocorrencias") or 0) >= 50)
    c.add("HP02", "hp02_erros_recorrentes_baixos", "Erros abertos em rajada (`>= 50` ocorrências cada)",
          recorr_50, "<= 25", recorr_50 <= 25,
          "Contagem de erros individuais que já acumularam 50+ repetições.",
          "Cada item desse representa um gargalo crônico ainda aberto.",
          "Atacar primeiro famílias com maior contagem acumulada.", nv=4, warn=recorr_50 <= 60)

    # ---------------- HP03: Conversão do Funil de Rodadas (HRP-021..HRP-030)
    tot_t = len(trabs)
    conv_g = round(len(entregues) / tot_t * 100, 1) if tot_t else 0.0
    c.add("HP03", "hp03_conv_aplicacao_global", "Conversão global de rodadas em entrega aplicada (`(apl+vit)/total`)",
          f"{conv_g}% ({len(entregues)}/{tot_t})" if tot_t else "0%", ">= 30%",
          tot_t > 0 and conv_g >= 30.0,
          "Percentual de todas as rodadas do Hércules que geraram código aplicado.",
          "Mede produtividade real ponta a ponta contra o estoque de erros.",
          "Reduzir quedas de motor e conflitos de aplicação.", nv=3, warn=conv_g >= 15.0)
    conv_24 = round(len(entregues_24) / len(trabs_24) * 100, 1) if trabs_24 else 0.0
    c.add("HP03", "hp03_conv_aplicacao_24h", "Conversão de rodadas em entrega aplicada nas últimas 24 h",
          f"{conv_24}% ({len(entregues_24)}/{len(trabs_24)})" if trabs_24 else "0%", ">= 25%",
          bool(trabs_24) and conv_24 >= 25.0,
          "Eficiência recente de entrega nas últimas 24 horas.",
          "Detecta rapidamente se o funil travou hoje.",
          "Acionar Iolau e usar motores estáveis quando NVIDIA oscilar.", nv=3, warn=conv_24 >= 15.0)
    erros_t = [t for t in trabs if t.get("status") == "erro"]
    tx_err_g = round(len(erros_t) / tot_t * 100, 1) if tot_t else 0.0
    c.add("HP03", "hp03_taxa_erro_trabalhos", "Taxa global de rodadas que terminaram em `erro`",
          f"{tx_err_g}% ({len(erros_t)}/{tot_t})" if tot_t else "0%", "<= 25%",
          tot_t > 0 and tx_err_g <= 25.0,
          "Percentual de trabalhos perdidos por erro técnico ou queda de modelo.",
          "Taxa alta mostra desperdício de tempo de execução.",
          "Diminuir falhas de motor e timeouts em `hercules`/`iolau`.", nv=3, warn=tx_err_g <= 45.0)
    erros_24 = [t for t in trabs_24 if t.get("status") == "erro"]
    tx_err_24 = round(len(erros_24) / len(trabs_24) * 100, 1) if trabs_24 else 0.0
    c.add("HP03", "hp03_taxa_erro_24h", "Taxa de `erro` nas rodadas das últimas 24 h",
          f"{tx_err_24}% ({len(erros_24)}/{len(trabs_24)})" if trabs_24 else "0%", "<= 25%",
          bool(trabs_24) and tx_err_24 <= 25.0,
          "Percentual de falhas por rodada no último dia.",
          "Mostra se a estabilidade operacional melhorou após ajustes.",
          "Manter modelos NVIDIA estáveis no topo e fallback via Iolau.", nv=3, warn=tx_err_24 <= 45.0)
    sm_t = [t for t in trabs if t.get("status") == "sem_mudanca"]
    tx_sm = round(len(sm_t) / tot_t * 100, 1) if tot_t else 0.0
    c.add("HP03", "hp03_taxa_sem_mudanca", "Proporção de rodadas encerradas como `sem_mudanca`",
          f"{tx_sm}% ({len(sm_t)}/{tot_t})" if tot_t else "0%", "<= 35%",
          tx_sm <= 35.0,
          "Percentual de trabalhos que não alteraram código.",
          "Excesso de `sem_mudanca` em erros de código sinaliza baixa capacidade de diagnóstico.",
          "Melhorar leitura de contexto e acionar N2 quando confiança não for alta.", nv=3)
    rep_t = [t for t in trabs if t.get("status") == "reprovado"]
    tx_rep = round(len(rep_t) / tot_t * 100, 1) if tot_t else 0.0
    c.add("HP03", "hp03_taxa_reprovado_travas", "Taxa global de patches barrados pelas travas (`reprovado`)",
          f"{tx_rep}% ({len(rep_t)}/{tot_t})" if tot_t else "0%", "<= 15%",
          tx_rep <= 15.0,
          "Patches gerados que falharam em testes, tamanho ou escopo.",
          "Menos reprovações significam menos retrabalho perdido.",
          "Incentivar rodada local de pytest na Oficina antes da entrega final.", nv=2)
    esp_t = [t for t in trabs if t.get("status") == "esperando"]
    tx_esp = round(len(esp_t) / tot_t * 100, 1) if tot_t else 0.0
    c.add("HP03", "hp03_taxa_esperando_travado", "Proporção de trabalhos presos em `esperando`",
          f"{tx_esp}% ({len(esp_t)}/{tot_t})" if tot_t else "0%", "<= 10%",
          tx_esp <= 10.0,
          "Percentual do histórico ainda aguardando aplicação.",
          "Mantém o fluxo de entrega desembaraçado.",
          "Destravar `esperando` via Iolau e fallback `--only`.", nv=2)
    apl_e_rev = entregues + [t for t in trabs if t.get("status") in ("sem_efeito", "revertido")]
    rev_t = [t for t in trabs if t.get("status") == "revertido"]
    tx_rev = round(len(rev_t) / len(apl_e_rev) * 100, 1) if apl_e_rev else 0.0
    c.add("HP03", "hp03_taxa_revertidos", "Taxa de reversão sobre entregas aplicadas",
          f"{tx_rev}% ({len(rev_t)}/{len(apl_e_rev)})" if apl_e_rev else "0%", "<= 10%",
          tx_rev <= 10.0,
          "Percentual de consertos aplicados que precisaram voltar atrás.",
          "Mede segurança pós-deploy das entregas do Hércules.",
          "Garantir testes mais próximos do comportamento real.", nv=2)
    se_t = [t for t in conferidos if t.get("status") == "sem_efeito"]
    tx_se = round(len(se_t) / len(conferidos) * 100, 1) if conferidos else 0.0
    c.add("HP03", "hp03_taxa_sem_efeito", "Taxa de ineficácia (`sem_efeito`) entre conferidos",
          f"{tx_se}% ({len(se_t)}/{len(conferidos)})" if conferidos else "0/0", "<= 25%",
          bool(conferidos) and tx_se <= 25.0,
          "Percentual de consertos que não alteraram a taxa da família.",
          "Consertos `sem_efeito` indicam correção no sintoma em vez da causa raiz.",
          "Refinar dossiês e validar eficácia após 20 h.", nv=4, warn=not conferidos and bool(entregues))
    presos_trab = [t for t in trabs if t.get("status") == "trabalhando" and float(t.get("criado_em") or now) < now - 3600]
    c.add("HP03", "hp03_trabalhos_travados_agora", "Zero trabalhos presos em `status='trabalhando'` há > 1 h",
          len(presos_trab), "= 0", len(presos_trab) == 0,
          "Detecta registros órfãos que morreram no banco sem fechar status.",
          "Evita bloqueio silencioso de famílias na função `escolher()`.",
          "Fechar trabalhos órfãos ou garantir `finally` em quedas.", nv=2)

    # ---------------- HP04: Velocidade & Cadência de Combate (HRP-031..HRP-040)
    tempos_apl = [float(t["aplicado_em"]) - float(t["criado_em"]) for t in trabs
                  if t.get("aplicado_em") and t.get("criado_em") and float(t["aplicado_em"]) >= float(t["criado_em"])]
    t_med_apl = round(sum(tempos_apl) / len(tempos_apl), 1) if tempos_apl else 0.0
    c.add("HP04", "hp04_tempo_medio_aplicar", "Tempo médio até aplicar um conserto (`criado -> aplicado`)",
          f"{round(t_med_apl / 60, 1)} min" if tempos_apl else "-", "<= 30 min",
          bool(tempos_apl) and t_med_apl <= 1800.0,
          "Latência média ponta a ponta de um trabalho bem-sucedido.",
          "Rodadas rápidas permitem atacar mais famílias por dia.",
          "Evitar modelos lentos/mortos e acelerar suíte na cópia.", nv=3, warn=bool(tempos_apl) and t_med_apl <= 3600.0)
    p95_apl = _p95(tempos_apl)
    c.add("HP04", "hp04_tempo_p95_aplicar", "Tempo p95 até aplicar um conserto",
          f"{round(p95_apl / 60, 1)} min" if tempos_apl else "-", "<= 60 min",
          bool(tempos_apl) and p95_apl <= 3600.0,
          "Pior caso (95º percentil) de duração dos trabalhos aplicados.",
          "Revela atrasos por `esperando` ou retomadas longas.",
          "Destravar `esperando` rapidamente via Iolau.", nv=3)
    tempos_conf = [float(t["avaliado_em"]) - float(t["aplicado_em"]) for t in conferidos
                   if t.get("avaliado_em") and t.get("aplicado_em") and float(t["avaliado_em"]) >= float(t["aplicado_em"])]
    t_med_conf = round(sum(tempos_conf) / len(tempos_conf), 1) if tempos_conf else 0.0
    c.add("HP04", "hp04_tempo_medio_conferir", "Tempo médio para fechar conferência pós-aplicação",
          f"{round(t_med_conf / 3600, 1)} h" if tempos_conf else "-", "<= 28 h",
          bool(tempos_conf) and t_med_conf <= 28 * 3600,
          "Tempo entre aplicar no código e receber veredito (`vencido`/`parcial`/etc.).",
          "Ciclo de feedback rápido acelera aprendizado e reversão se necessário.",
          "Garantir execução contínua de `conferir()` nas rodadas.", nv=3, warn=not tempos_conf and bool(entregues))
    c.add("HP04", "hp04_cadencia_entregas_24h", "Cadência de consertos aplicados nas últimas 24 h",
          len(entregues_24), ">= 2", len(entregues_24) >= 2,
          "Total de entregas válidas aplicadas nas últimas 24 horas.",
          "Mostra ritmo diário efetivo de combate aos erros.",
          "Manter rodadas verdes com entrega contínua.", nv=3, warn=len(entregues_24) == 1)
    c.add("HP04", "hp04_cadencia_entregas_7d", "Cadência semanal de consertos aplicados (7 d)",
          len(entregues_7d), ">= 6", len(entregues_7d) >= 6,
          "Total de entregas aplicadas nos últimos 7 dias.",
          "Mede sustentação semanal além de picos pontuais.",
          "Reduzir erros de execução para manter >= 1 entrega/dia.", nv=3, warn=len(entregues_7d) >= 2)
    ult_apl = max((float(t["aplicado_em"]) for t in entregues if t.get("aplicado_em")), default=0.0)
    idade_apl_h = round((now - ult_apl) / 3600, 1) if ult_apl else None
    c.add("HP04", "hp04_idade_ultima_entrega", "Recência da última entrega aplicada em produção",
          f"{idade_apl_h} h" if idade_apl_h is not None else "nunca", "<= 6 h",
          bool(ult_apl and (now - ult_apl) <= 6 * 3600),
          "Horas decorridas desde o último conserto aplicado.",
          "Detecta rapidamente estagnação operacional.",
          "Investigar motivo se passar de 6 h sem entrega.", nv=3, warn=bool(ult_apl and (now - ult_apl) <= 24 * 3600))
    rod_dia = round(len(trabs_7d) / 7.0, 1)
    c.add("HP04", "hp04_taxa_rodadas_dia", "Média de rodadas iniciadas por dia (7 d)",
          f"{rod_dia}/dia", ">= 6/dia", rod_dia >= 6.0,
          "Frequência média diária de disparos do Hércules.",
          "Sem frequência regular, o backlog de erros acumula.",
          "Verificar estabilidade do `launchd` e evitar travamentos longos.", nv=2)
    dir_apl = [t for t in entregues if "esperando" not in str(t.get("erro") or "").lower()
               and (not t.get("aplicado_em") or not t.get("criado_em") or float(t["aplicado_em"]) - float(t["criado_em"]) <= 3600)]
    tx_1a = round(len(dir_apl) / len(entregues) * 100, 1) if entregues else 0.0
    c.add("HP04", "hp04_aplicado_1a_tentativa", "Entregas aplicadas direto na 1ª tentativa (sem espera longa)",
          f"{tx_1a}% ({len(dir_apl)}/{len(entregues)})" if entregues else "0%", ">= 70%",
          bool(entregues) and tx_1a >= 70.0,
          "Percentual de aplicados que entraram em <= 1 h sem travar em `esperando`.",
          "Mostra fluidez entre geração do patch e deploy.",
          "Evitar conflitos de índice e artefatos gerados no commit.", nv=3)
    ai_ok_s = [float(a["duration_s"]) for a in ctx["ai_tasks"] if a.get("status") == "completed" and a.get("duration_s") is not None]
    med_ai_s = round(sum(ai_ok_s) / len(ai_ok_s), 1) if ai_ok_s else 0.0
    c.add("HP04", "hp04_latencia_n1_sucesso", "Latência média das chamadas de IA concluídas (24 h)",
          f"{med_ai_s} s" if ai_ok_s else "-", "<= 90 s",
          bool(ai_ok_s) and med_ai_s <= 90.0,
          "Tempo médio por passo de tool-calling em `ai_tasks` (`hercules`/`iolau`).",
          "Chamadas ágeis permitem resolver dentro da janela de 30 min.",
          "Manter modelos responsivos no topo da Forja NVIDIA.", nv=3)
    ts_24 = sorted(float(t["criado_em"]) for t in trabs_24 if t.get("criado_em"))
    max_gap_h = round(max([b - a for a, b in zip(ts_24, ts_24[1:])], default=0.0) / 3600, 1)
    c.add("HP04", "hp04_gap_max_entre_rodadas", "Maior intervalo sem rodada nas últimas 24 h",
          f"{max_gap_h} h" if len(ts_24) >= 2 else "-", "<= 4 h",
          len(ts_24) >= 2 and max_gap_h <= 4.0,
          "Maior lacuna entre duas rodadas consecutivas em 24 h.",
          "Garante que o Hércules não ficou parado durante madrugadas/quedas.",
          "Evitar bloqueios longos de modelo morto ou lock preso.", nv=2)

    # ---------------- HP05: Saldo Líquido & Pressão do Tártaro (HRP-041..HRP-050)
    novos_24 = sum(1 for e in erros_ab if float(e.get("criado_em") or 0) >= h24) + sum(1 for e in erros_res if float(e.get("criado_em") or 0) >= h24)
    res_24 = sum(1 for e in erros_res if float(e.get("resolvido_em") or 0) >= h24)
    saldo_24 = res_24 - novos_24
    c.add("HP05", "hp05_saldo_24h", "Saldo líquido do Tártaro nas últimas 24 h (`resolvidos - novos`)",
          f"{saldo_24:+d} (+{res_24}/-{novos_24})", ">= 0", saldo_24 >= 0,
          "Diferença entre erros resolvidos e novos erros abertos em 24 h.",
          "Indica se o Tártaro está encolhendo ou crescendo no dia.",
          "Aumentar taxa de fechamento por conferência e reduzir novos erros.", nv=4, warn=res_24 > 0)
    tot_mov_24 = res_24 + novos_24
    tx_fech_24 = round(res_24 / tot_mov_24 * 100, 1) if tot_mov_24 else 100.0
    c.add("HP05", "hp05_taxa_fechamento_24h", "Taxa de fechamento do Tártaro (24 h)",
          f"{tx_fech_24}% ({res_24}/{tot_mov_24})" if tot_mov_24 else "0 mov.", ">= 50%",
          tx_fech_24 >= 50.0,
          "Proporção de erros resolvidos sobre todo o movimento (abertos + fechados) em 24 h.",
          "Mede capacidade de drenar o Tártaro mais rápido do que ele enche.",
          "Atacar famílias recorrentes que geram novos erros todos os dias.", nv=4)
    novos_7d = sum(1 for e in erros_ab if float(e.get("criado_em") or 0) >= d7) + sum(1 for e in erros_res if float(e.get("criado_em") or 0) >= d7)
    res_7d = sum(1 for e in erros_res if float(e.get("resolvido_em") or 0) >= d7)
    tot_mov_7d = res_7d + novos_7d
    tx_fech_7d = round(res_7d / tot_mov_7d * 100, 1) if tot_mov_7d else 100.0
    c.add("HP05", "hp05_taxa_fechamento_7d", "Taxa de fechamento do Tártaro (7 dias)",
          f"{tx_fech_7d}% ({res_7d}/{tot_mov_7d})" if tot_mov_7d else "0 mov.", ">= 50%",
          tx_fech_7d >= 50.0,
          "Relação de encerramento vs abertura semanal.",
          "Tendência semanal real da saúde do sistema.",
          "Sustentar saldo positivo durante a semana.", nv=4)
    vivos_6h = sum(1 for e in erros_ab if float(e.get("atualizado_em") or 0) >= h6)
    c.add("HP05", "hp05_erros_abertos_vivos_6h", "Erros distintos ainda ativos nas últimas 6 h",
          vivos_6h, "<= 100", vivos_6h <= 100,
          "Quantidade de registros abertos que voltaram a ocorrer recentemente.",
          "Separa incêndios ativos de passivo histórico parado.",
          "Atacar famílias vivas (`ainda acontecendo (6 h)`).", nv=3, warn=vivos_6h <= 300)
    novos_24_ab = sum(1 for e in erros_ab if float(e.get("criado_em") or 0) >= h24)
    c.add("HP05", "hp05_ocorr_novas_24h", "Novos erros distintos nascidos e abertos em 24 h",
          novos_24_ab, "<= 50", novos_24_ab <= 50,
          "Registros abertos com `criado_em` nas últimas 24 h.",
          "Mede quantas falhas inéditas surgiram no dia.",
          "Corrigir regressões e causas-raiz recorrentes.", nv=3, warn=novos_24_ab <= 150)
    c.add("HP05", "hp05_familias_elegiveis_pauta", "Famílias abertas elegíveis na fila do Hércules",
          len(fams), "<= 10", len(fams) <= 10,
          "Quantidade de monstros distintos aguardando o Hércules.",
          "Mostra o tamanho real da fila de batalha do Olimpo.",
          "Zerar famílias da pauta uma a uma.", nv=4, warn=len(fams) <= 25)
    fams_vivas_6h = sum(1 for f in fams if float(f.get("ultima") or 0) >= h6)
    c.add("HP05", "hp05_familias_ativas_6h", "Famílias na pauta que ainda erraram nas últimas 6 h",
          fams_vivas_6h, "<= 5", fams_vivas_6h <= 5,
          "Monstros ativos em tempo real no Gateway/apps.",
          "Foco imediato do Hércules no curto prazo.",
          "Zerar as famílias vivas com prioridade máxima.", nv=3, warn=fams_vivas_6h <= 15)
    max_pts = float(fams[0]["pontos"]) if fams else 0.0
    c.add("HP05", "hp05_maior_monstro_pontos", "Gravidade do maior monstro aberto (`pontos` da família #1)",
          round(max_pts, 1), "<= 200", max_pts <= 200.0,
          "Pontuação bruta da família mais pesada do Tártaro.",
          "Um monstro gigante concentra a maior parte da dor do sistema.",
          "Derrubar o monstro #1 da pauta.", nv=4, warn=max_pts <= 600.0)
    top3_pts = round(sum(float(f["pontos"]) for f in fams[:3]), 1)
    c.add("HP05", "hp05_concentracao_top3", "Peso acumulado das 3 piores famílias do Tártaro",
          top3_pts, "<= 500", top3_pts <= 500.0,
          "Soma dos pontos das 3 famílias no topo da pauta.",
          "Mostra a concentração Pareto dos principais problemas.",
          "Concluir o ataque às 3 maiores famílias.", nv=4, warn=top3_pts <= 1500.0)
    antigos_7d = sum(1 for e in erros_ab if float(e.get("atualizado_em") or 0) < d7)
    c.add("HP05", "hp05_erros_antigos_abertos", "Erros antigos parados há > 7 dias ainda abertos",
          antigos_7d, "<= 500", antigos_7d <= 500,
          "Passivo histórico sem atualização na última semana que segue aberto.",
          "Indica backlog velho não drenado ou não encerrado.",
          "Aplicar e conferir correções ou encerrar passivos superados.", nv=4, warn=antigos_7d <= 2000)

    # ---------------- HP06: Cobertura por Categoria de Erro (HRP-051..HRP-060)
    por_cat: dict[str, int] = {}
    for e in erros_ab:
        cat = str(e.get("categoria_erro") or "desconhecido")
        por_cat[cat] = por_cat.get(cat, 0) + 1
    metas_cat = [
        ("hp06_cat_timeout_abertos", "timeout", "Monstros `timeout` (Sísifo) abertos no Tártaro", 50, 300),
        ("hp06_cat_rede_http_abertos", "rede_http", "Monstros `rede_http` (Caronte) abertos no Tártaro", 100, 600),
        ("hp06_cat_contexto_abertos", "contexto_estouro", "Monstros `contexto_estouro` (Danaides) abertos", 30, 200),
        ("hp06_cat_ssd_abertos", "ssd_disco", "Monstros `ssd_disco` (Cronos) abertos no Tártaro", 50, 300),
        ("hp06_cat_ram_abertos", "ram_oom", "Monstros `ram_oom` (Tifão) abertos no Tártaro", 30, 200),
        ("hp06_cat_codigo_teste_abertos", "codigo_teste", "Monstros `codigo_teste` (Fúrias) abertos", 30, 150),
        ("hp06_cat_json_abertos", "json_invalido", "Monstros `json_invalido` (Quimera) abertos", 30, 150),
        ("hp06_cat_git_worktree_abertos", "git_worktree", "Monstros `git_worktree` (Hidra) abertos", 10, 50),
        ("hp06_cat_desconhecido_abertos", "desconhecido", "Monstros `desconhecido` (Nix) abertos no Tártaro", 100, 500),
    ]
    for mid, cat, nome_m, meta_ok, meta_w in metas_cat:
        qtd = por_cat.get(cat, 0)
        c.add("HP06", mid, nome_m, qtd, f"<= {meta_ok}", qtd <= meta_ok,
              f"Contagem de erros abertos da categoria `{cat}`.",
              f"Acompanha a redução específica dos erros de `{cat}`.",
              f"Atacar família `{cat}` na pauta do Hércules.", nv=3, warn=qtd <= meta_w)
    cats_ent = {str(t.get("categoria") or "") for t in entregues if t.get("categoria")}
    c.add("HP06", "hp06_diversidade_categorias_atacadas", "Categorias distintas já resolvidas/aplicadas pelo Hércules",
          len(cats_ent), ">= 3", len(cats_ent) >= 3,
          "Variedade de tipos de monstro com pelo menos 1 conserto aplicado.",
          "Prova que o Hércules resolve múltiplos domínios e não só 1 tipo.",
          "Expandir entregas para novas categorias abertas.", nv=3, warn=len(cats_ent) >= 1)

    # ---------------- HP07: Cobertura por Agente, Lei & Sócrates (HRP-061..HRP-070)
    ab_fila = sum(1 for e in erros_ab if (e.get("origem") in olimpo.LEI_FILA or e.get("agente") in olimpo.LEI_FILA))
    ab_est = sum(1 for e in erros_ab if (e.get("origem") in olimpo.LEI_ESTEIRA or e.get("agente") in olimpo.LEI_ESTEIRA))
    ab_rot = sum(1 for e in erros_ab if (e.get("origem") in olimpo.LEI_ROTEIRO or e.get("agente") in olimpo.LEI_ROTEIRO))
    c.add("HP07", "hp07_lei_fila_abertos", "Erros abertos na Lei da Fila (`ai_queue`/`cerbero`/`prometeu`)",
          ab_fila, "<= 100", ab_fila <= 100,
          "Erros abertos nos componentes protegidos pela Lei #1 (a fila nunca para).",
          "Prioridade máxima do projeto segundo AGENTS/CLAUDE.",
          "Zerar erros da fila e do Cérbero/Prometeu.", nv=4, warn=ab_fila <= 600)
    c.add("HP07", "hp07_lei_esteira_abertos", "Erros abertos na Lei da Esteira (`atlas`/`sdlc`)",
          ab_est, "<= 50", ab_est <= 50,
          "Erros abertos na esteira SDLC.",
          "Esteira parada trava evolução autônoma de código.",
          "Atacar famílias de `atlas` e `sdlc`.", nv=4, warn=ab_est <= 250)
    c.add("HP07", "hp07_lei_roteiro_abertos", "Erros abertos na Lei do Roteiro (`falador`/`orfeu`)",
          ab_rot, "<= 30", ab_rot <= 30,
          "Erros abertos ligados à geração de roteiros do Falador.",
          "Protege a entrega principal do produto.",
          "Corrigir falhas de infra que afetam o Falador.", nv=4, warn=ab_rot <= 150)
    ent_fila = sum(1 for t in entregues if {t.get("origem"), t.get("agente")} & olimpo.LEI_FILA)
    ent_est = sum(1 for t in entregues if {t.get("origem"), t.get("agente")} & olimpo.LEI_ESTEIRA)
    ent_wa = sum(1 for t in entregues if {t.get("origem"), t.get("agente")} & {"whatsapp", "hermes"})
    c.add("HP07", "hp07_entregas_fila", "Consertos aplicados na Lei da Fila",
          ent_fila, ">= 2", ent_fila >= 2,
          "Entregas aplicadas diretamente em `ai_queue`, `cerbero`, `prometeu` ou `nemesis`.",
          "Protege o coração do Gateway.",
          "Priorizar famílias da fila quando estiverem no topo.", nv=3, warn=ent_fila >= 1)
    c.add("HP07", "hp07_entregas_esteira", "Consertos aplicados na Lei da Esteira (`sdlc`/`atlas`)",
          ent_est, ">= 2", ent_est >= 2,
          "Entregas aplicadas diretamente na esteira SDLC.",
          "Aumenta taxa de aprovação da esteira local.",
          "Resolver gargalos de contexto/worktree no SDLC.", nv=3, warn=ent_est >= 1)
    c.add("HP07", "hp07_entregas_whatsapp", "Consertos aplicados em `whatsapp`/`hermes`",
          ent_wa, ">= 1", ent_wa >= 1,
          "Entregas aplicadas na camada de mensageria.",
          "Mantém entrega confiável ao usuário.",
          "Tratar falhas de entrega/timeout no `hermes`.", nv=3)
    c.add("HP07", "hp07_socrates_queixas_24h", "Reclamações abertas do Sócrates nas últimas 24 h",
          ctx["soc_24"], "<= 50", ctx["soc_24"] <= 50,
          "Interrogatórios não-OK ainda abertos no último dia.",
          "Mede diretamente a insatisfação do Sócrates com o Gateway.",
          "Atacar agentes mais cobrados pelo Sócrates.", nv=4, warn=ctx["soc_24"] <= 200)
    c.add("HP07", "hp07_socrates_sem_resposta", "Pendências do Sócrates ainda sem resolução (3 d)",
          ctx["soc_3d"], "<= 200", ctx["soc_3d"] <= 200,
          "Volume de cobranças recentes aguardando queda dos indicadores ruins.",
          "Mostra se as correções estão fechando o ciclo do Sócrates.",
          "Reduzir backlog de erros cobrados.", nv=4, warn=ctx["soc_3d"] <= 600)
    ags_ent = {str(t.get("agente") or t.get("origem") or "") for t in entregues if (t.get("agente") or t.get("origem"))}
    c.add("HP07", "hp07_agentes_distintos_atendidos", "Agentes/origens distintos com entrega aplicada",
          len(ags_ent), ">= 3", len(ags_ent) >= 3,
          "Diversidade de agentes já beneficiados por patches do Hércules.",
          "Evita foco estreito em um único componente.",
          "Avançar pelas demais famílias da pauta.", nv=3, warn=len(ags_ent) >= 1)
    ent_lei = sum(1 for t in entregues if {str(t.get("origem") or ""), str(t.get("agente") or "")} & lei_quem)
    tx_lei = round(ent_lei / len(entregues) * 100, 1) if entregues else 0.0
    c.add("HP07", "hp07_prioridade_lei_cumprida", "Alinhamento das entregas com a lei do projeto (%)",
          f"{tx_lei}% ({ent_lei}/{len(entregues)})" if entregues else "0%", ">= 50%",
          bool(entregues) and tx_lei >= 50.0,
          "Proporção de consertos aplicados pertencentes a fila, esteira ou roteiro.",
          "Confirma obediência prática à pauta do Olimpo.",
          "Manter foco nos alvos prioritários do Olimpo.", nv=3)

    # ---------------- HP08: Eficiência dos Motores em Batalha (HRP-071..HRP-080)
    qwen_t = [t for t in trabs if "qwen" in str(t.get("motor") or "")]
    qwen_ent = [t for t in qwen_t if t.get("status") in _ENTREGUES]
    tx_qwen = round(len(qwen_ent) / len(qwen_t) * 100, 1) if qwen_t else 0.0
    c.add("HP08", "hp08_nvidia_qwen_sucesso", "Taxa de entrega do `qwen4-35b-a3b` em batalha",
          f"{tx_qwen}% ({len(qwen_ent)}/{len(qwen_t)})" if qwen_t else "0/0", ">= 20%",
          len(qwen_ent) >= 1 and tx_qwen >= 20.0,
          "Percentual de trabalhos em que o Qwen entregou patch aplicado.",
          "Mede desempenho prático do modelo que tem liderado a Forja.",
          "Melhorar ferramentas da Oficina e prompts curtos.", nv=3)
    kimi_p = [p for p in ctx["provas"] if "kimi" in str(p.get("modelo") or "")]
    kimi_ok = round(sum(int(p.get("ok") or 0) for p in kimi_p) / len(kimi_p) * 100, 1) if kimi_p else 0.0
    c.add("HP08", "hp08_nvidia_kimi_saude", "Saúde do `kimi-k3.1-pro` nas últimas 24 h",
          f"{kimi_ok}% ({sum(int(p.get('ok') or 0) for p in kimi_p)}/{len(kimi_p)})" if kimi_p else "sem provas", ">= 50%",
          bool(kimi_p) and kimi_ok >= 50.0,
          "Taxa de aprovação do Kimi na Forja NVIDIA e uso real (24 h).",
          "Kimi fora do ar consome tempo na fila se estiver no topo.",
          "Deixar o Prometeu rebaixar Kimi quando instável.", nv=3)
    glm_p = [p for p in ctx["provas"] if "glm" in str(p.get("modelo") or "")]
    glm_ok = round(sum(int(p.get("ok") or 0) for p in glm_p) / len(glm_p) * 100, 1) if glm_p else 0.0
    c.add("HP08", "hp08_nvidia_glm_saude", "Saúde do `glm-5.3-flash` nas últimas 24 h",
          f"{glm_ok}% ({sum(int(p.get('ok') or 0) for p in glm_p)}/{len(glm_p)})" if glm_p else "sem provas", ">= 50%",
          bool(glm_p) and glm_ok >= 50.0,
          "Taxa de aprovação do GLM na Forja NVIDIA e uso real (24 h).",
          "Ajuda a evitar fallback longo em modelo indisponível.",
          "Monitorar provas do Prometeu na aba Forja.", nv=3)
    ent_n1 = [t for t in entregues if str(t.get("motor") or "").startswith("nvidia/")]
    c.add("HP08", "hp08_entregas_n1_direto", "Entregas concluídas direto pelo N1 (sem gastar N2/reserva)",
          len(ent_n1), ">= 3", len(ent_n1) >= 3,
          "Trabalhos resolvidos e aplicados puramente pelo motor principal NVIDIA.",
          "Prova autonomia do motor principal sem consumir cotas externas.",
          "Manter leitura paginada e Oficina enxuta.", nv=3, warn=len(ent_n1) >= 1)
    cl_t = [t for t in trabs if t.get("motor") == "claude" or '"motor": "claude"' in str(t.get("tentativas") or "")]
    cl_ent = [t for t in cl_t if t.get("status") in _ENTREGUES]
    tx_cl = round(len(cl_ent) / len(cl_t) * 100, 1) if cl_t else 0.0
    c.add("HP08", "hp08_aproveitamento_claude_n2", "Aproveitamento do Claude N2 quando acionado",
          f"{tx_cl}% ({len(cl_ent)}/{len(cl_t)})" if cl_t else "não acionado", ">= 50%",
          (not cl_t) or tx_cl >= 50.0,
          "Efetividade da ajuda diária do Claude em gerar entrega aplicada.",
          "Como a cota é 1×/dia, cada chamada precisa converter bem.",
          "Passar diff e erro completos quando o N1 pedir ajuda.", nv=3, warn=bool(cl_ent))
    iol_res_h = [t for t in entregues if str(t.get("motor") or "").startswith("iolau:")]
    iol_apl_a = [a for a in acoes_iolau if a.get("status") in ("aplicado", "aplicada")]
    tot_iol_ent = len(iol_res_h) + len(iol_apl_a)
    c.add("HP08", "hp08_iolau_reserva_eficaz", "Entregas/correções aplicadas diretamente pelo parceiro Iolau",
          tot_iol_ent, ">= 1", tot_iol_ent >= 1,
          "Correções entregues pelo Iolau em modo reserva, Hércules ou Asclépio.",
          "Comprova que a rede de segurança funciona em produção.",
          "Deixar Iolau atuar quando Hércules travar ou errar.", nv=2)
    iol_util = [a for a in acoes_iolau if a.get("status") in ("aplicado", "aplicada", "limpo", "superado", "recusada")]
    tx_iol = round(len(iol_util) / len(acoes_iolau) * 100, 1) if acoes_iolau else 0.0
    c.add("HP08", "hp08_iolau_taxa_sucesso", "Taxa de ações produtivas do Iolau",
          f"{tx_iol}% ({len(iol_util)}/{len(acoes_iolau)})" if acoes_iolau else "sem ações", ">= 40%",
          bool(acoes_iolau) and tx_iol >= 40.0,
          "Proporção de ações do Iolau que destravaram, limparam ou aplicaram.",
          "Mede eficiência prática do agente parceiro.",
          "Ajustar escopo e fallbacks do Iolau quando ações reprovarem.", nv=3)
    custos_ent = [float(t["custo_usd"] or 0.0) for t in entregues]
    custo_med_ent = round(sum(custos_ent) / len(custos_ent), 3) if custos_ent else 0.0
    c.add("HP08", "hp08_custo_por_entrega", "Custo médio em USD por entrega aplicada",
          f"${custo_med_ent:.3f}" if custos_ent else "$0.000", "<= $0.50",
          custo_med_ent <= 0.5,
          "Gasto médio direto em API paga por conserto aplicado.",
          "Mantém escala sustentável operando com NVIDIA e assinaturas.",
          "Nunca habilitar chaves pagas no ambiente.", nv=2)
    ai_ok_cnt = sum(1 for a in ctx["ai_tasks"] if a.get("status") == "completed")
    passos_por_ent = round(ai_ok_cnt / len(entregues_24), 1) if entregues_24 else float(ai_ok_cnt)
    c.add("HP08", "hp08_passos_ia_eficientes", "Chamadas de IA gastas por entrega aplicada (24 h)",
          f"{passos_por_ent}/entrega" if entregues_24 else f"{ai_ok_cnt} (0 entregas)", "<= 40",
          bool(entregues_24) and passos_por_ent <= 40.0,
          "Relação de chamadas à fila para produzir cada entrega em 24 h.",
          "Detecta excesso de idas e vindas sem gerar patch.",
          "Usar leitura paginada para achar o ponto certo em menos passos.", nv=3)
    seq_erros = 0
    for t in trabs:
        if t.get("status") == "erro":
            seq_erros += 1
        elif t.get("status") != "trabalhando":
            break
    c.add("HP08", "hp08_fallback_sem_paralisia", "Sequência atual de `erro` consecutivos no topo da fila",
          seq_erros, "<= 3", seq_erros <= 3,
          "Quantos trabalhos mais recentes deram `erro` seguidos sem fechar com sucesso.",
          "Detecta paralisia em tempo real do fluxo do Hércules.",
          "Verificar motores e disparo do Iolau.", nv=2)

    # ---------------- HP09: Qualidade & Precisão dos Consertos (HRP-081..HRP-090)
    reaberturas = 0
    for tv in vencidos:
        cat, org, ag, av_em = tv.get("categoria"), tv.get("origem"), tv.get("agente") or "", float(tv.get("avaliado_em") or 0)
        if any(e.get("categoria_erro") == cat and e.get("origem") == org and (e.get("agente") or "") == ag and float(e.get("atualizado_em") or 0) > av_em
               for e in erros_ab):
            reaberturas += 1
    c.add("HP09", "hp09_zero_reincidencia_vencidos", "Famílias `vencido` que não voltaram a abrir erro depois",
          f"{len(vencidos) - reaberturas}/{len(vencidos)}" if vencidos else "0/0", "0 reaberturas (>=1 vencido)",
          bool(vencidos) and reaberturas == 0,
          "Mede durabilidade real dos monstros declarados vencidos.",
          "Confirma que o erro não voltou após a conferência.",
          "Garantir correções completas até zerar famílias.", nv=4, warn=not vencidos and bool(entregues))
    linhas_ent = [int(t["linhas"]) for t in entregues if t.get("linhas") is not None]
    med_lin_ent = round(sum(linhas_ent) / len(linhas_ent), 1) if linhas_ent else 0.0
    c.add("HP09", "hp09_linhas_por_entrega", "Média de linhas por entrega aplicada (precisão cirúrgica)",
          f"{med_lin_ent} linhas" if linhas_ent else "-", "<= 120 linhas",
          bool(linhas_ent) and med_lin_ent <= 120.0,
          "Tamanho médio dos patches que chegaram a produção.",
          "Patches enxutos minimizam risco de efeitos colaterais.",
          "Preferir alterações mínimas e focadas.", nv=2)
    arqs_cnt = [len(_j(t.get("arquivos") or "[]") or []) for t in entregues]
    med_arqs = round(sum(arqs_cnt) / len(arqs_cnt), 1) if arqs_cnt else 0.0
    c.add("HP09", "hp09_arquivos_por_entrega", "Média de arquivos tocados por entrega aplicada",
          f"{med_arqs} arq." if arqs_cnt else "-", "<= 4.0 arq.",
          bool(arqs_cnt) and med_arqs <= 4.0,
          "Quantidade média de arquivos modificados em cada entrega.",
          "Mudanças concentradas em poucos arquivos são mais fáceis de auditar.",
          "Evitar tocar arquivos fora do foco do erro.", nv=2)
    com_teste = sum(1 for t in entregues if any(str(a).startswith("tests/") for a in (_j(t.get("arquivos") or "[]") or [])))
    tx_teste = round(com_teste / len(entregues) * 100, 1) if entregues else 0.0
    c.add("HP09", "hp09_testes_adicionados", "Entregas aplicadas que incluem teste em `tests/`",
          f"{tx_teste}% ({com_teste}/{len(entregues)})" if entregues else "0%", "100%",
          bool(entregues) and com_teste == len(entregues),
          "Garantia empírica de que toda entrega trouxe cobertura de teste.",
          "Sem teste, o erro pode voltar numa edição futura.",
          "Manter exigência das travas em todas as entregas.", nv=1)
    conf_alta_ent = sum(1 for t in entregues if str((_j(t.get("resumo") or "{}") or {}).get("confianca", "")).lower() == "alta")
    tx_conf_ent = round(conf_alta_ent / len(entregues) * 100, 1) if entregues else 0.0
    c.add("HP09", "hp09_confianca_alta_entregas", "Entregas aplicadas com `confianca='alta'` declarada",
          f"{tx_conf_ent}% ({conf_alta_ent}/{len(entregues)})" if entregues else "0%", ">= 70%",
          bool(entregues) and tx_conf_ent >= 70.0,
          "Confiança declarada pelo modelo nos patches entregues.",
          "Baixa confiança em entregas indica incerteza no diagnóstico.",
          "Aprimorar leitura de contexto antes de aplicar.", nv=3)
    sm_alta = sum(1 for t in sm_t if str((_j(t.get("resumo") or "{}") or {}).get("confianca", "")).lower() == "alta")
    tx_sm_alta = round(sm_alta / len(sm_t) * 100, 1) if sm_t else 100.0
    c.add("HP09", "hp09_sem_mudanca_confianca_alta", "Encerramentos `sem_mudanca` com certeza real (`confianca='alta'`)",
          f"{tx_sm_alta}% ({sm_alta}/{len(sm_t)})" if sm_t else "100%", ">= 50%",
          tx_sm_alta >= 50.0,
          "Separa causas realmente externas de desistência por falta de visibilidade.",
          "Evita pular bugs reais do Gateway achando que eram externos.",
          "Acionar N2 sempre que `sem_mudanca` vier com confiança baixa/média.", nv=3)
    livres_doc = sum(1 for t in entregues if "docs/TARTARO_LLMS.md" not in (_j(t.get("arquivos") or "[]") or []))
    tx_livres = round(livres_doc / len(entregues) * 100, 1) if entregues else 100.0
    c.add("HP09", "hp09_zero_conflito_gerados", "Entregas limpas sem artefato `docs/TARTARO_LLMS.md`",
          f"{tx_livres}% ({livres_doc}/{len(entregues)})" if entregues else "100%", "100%",
          livres_doc == len(entregues),
          "Confirma que os commits entregues não carregam lixo gerado pelos testes.",
          "Evita conflito de cherry-pick em produção.",
          "Usar staging cirúrgico sem `git add -A`.", nv=2)
    mant_dep = len(entregues)
    tot_dep = len(entregues) + len(rev_t)
    tx_estab = round(mant_dep / tot_dep * 100, 1) if tot_dep else 100.0
    c.add("HP09", "hp09_zero_regressao_pos_deploy", "Taxa de estabilidade pós-deploy (entregas não revertidas)",
          f"{tx_estab}% ({mant_dep}/{tot_dep})" if tot_dep else "100%", "100%",
          tot_dep > 0 and len(rev_t) == 0,
          "Proporção de mudanças aplicadas que mantiveram o Gateway saudável.",
          "Mede confiabilidade em produção real.",
          "Validar integrações críticas nos testes antes do deploy.", nv=2)
    com_dos = sum(1 for t in trabs if t.get("dossie") and t.get("testes_antes") is not None)
    tx_dos = round(com_dos / tot_t * 100, 1) if tot_t else 100.0
    c.add("HP09", "hp09_taxa_dossie_completo", "Trabalhos com dossiê e baseline `testes_antes` completos",
          f"{tx_dos}% ({com_dos}/{tot_t})" if tot_t else "100%", ">= 90%",
          tx_dos >= 90.0,
          "Garante que cada batalha teve linha de base de testes medida antes de editar.",
          "Sem baseline, não há como impedir regressão.",
          "Sempre rodar `testes(pasta)` antes de chamar o modelo.", nv=2)
    curas_err_7 = sum(1 for cr in ctx["curas_7d"] if cr.get("status") == "erro")
    ult_cura_err = bool(ctx["curas_7d"] and ctx["curas_7d"][0].get("status") == "erro")
    c.add("HP09", "hp09_asclepio_saude_iolau", "Templo de Asclépio sem última consulta travada em `erro`",
          "travada" if ult_cura_err else f"ok ({curas_err_7} erro(s) 7d)", "sem erro pendente",
          not ult_cura_err,
          "Verifica se a consulta mais recente do Asclépio concluiu ou foi socorrida pelo Iolau.",
          "Mantém a melhoria contínua dos manuais dos agentes operante.",
          "Executar `iolau.socorrer_asclepio()` quando consulta falhar.", nv=2)

    # ---------------- HP10: Estabilidade Operacional & Tendência Semanal (HRP-091..HRP-100)
    conv_7d = round(len(entregues_7d) / len(trabs_7d) * 100, 1) if trabs_7d else 0.0
    c.add("HP10", "hp10_taxa_sucesso_24h_vs_7d", "Tendência de conversão (24 h >= média 7 d)",
          f"24h {conv_24}% vs 7d {conv_7d}%", "24h >= 7d (>0%)",
          bool(entregues_24) and conv_24 >= conv_7d,
          "Compara eficiência recente de entrega contra a média semanal.",
          "Sinaliza se as correções no Hércules estão realmente melhorando o desempenho.",
          "Elevar taxa de entrega nas rodadas de hoje.", nv=3, warn=conv_24 > 0)
    eh_24 = sum(1 for e in erros_ab if e.get("origem") == "hercules" and float(e.get("atualizado_em") or 0) >= h24)
    c.add("HP10", "hp10_erros_hercules_24h", "Novos/ativos erros próprios do Hércules em 24 h",
          eh_24, "<= 1", eh_24 <= 1,
          "Falhas de `origem='hercules'` registradas ou reocorrendo nas últimas 24 h.",
          "Mede estabilidade operacional diária do executor.",
          "Corrigir causa recorrente via Iolau.", nv=3, warn=eh_24 <= 3)
    ei_24 = sum(1 for e in erros_ab if e.get("origem") == "iolau" and float(e.get("atualizado_em") or 0) >= h24)
    c.add("HP10", "hp10_erros_iolau_24h", "Zero erros próprios do Iolau abertos em 24 h",
          ei_24, "= 0", ei_24 == 0,
          "Falhas ativas de `origem='iolau'` no último dia.",
          "Garante que o parceiro de socorro não está quebrando.",
          "Resolver erro aberto de `origem='iolau'`.", nv=2)
    ult_st = str(trabs[0]["status"]) if trabs else "nenhum"
    ult_ok = ult_st in _ENTREGUES or (
        ult_st == "sem_mudanca" and str((_j(trabs[0].get("resumo") or "{}") or {}).get("confianca", "")).lower() == "alta"
    )
    c.add("HP10", "hp10_desempenho_ultimo_trabalho", "Desempenho do trabalho mais recente do Hércules",
          ult_st, "aplicado/vencido/parcial", ult_ok,
          "Mostra o desfecho da última batalha registrada.",
          "Retrato imediato do momento atual.",
          "Acompanhar e destravar caso o último tenha falhado.", nv=2)
    ent_u5 = sum(1 for t in trabs[:5] if t.get("status") in _ENTREGUES)
    c.add("HP10", "hp10_ultimos_5_com_entrega", "Pelo menos 1 entrega aplicada nos últimos 5 trabalhos",
          f"{ent_u5}/5", ">= 1/5", ent_u5 >= 1,
          "Garante que o fluxo recente continua produzindo entregas.",
          "Evita longos períodos sem nenhuma correção entregue.",
          "Garantir ao menos 1 entrega a cada 5 tentativas.", nv=2)
    err_u10 = sum(1 for t in trabs[:10] if t.get("status") == "erro")
    c.add("HP10", "hp10_ultimos_10_baixa_falha", "No máximo 3 erros técnicos nos últimos 10 trabalhos",
          f"{err_u10}/10", "<= 3/10", err_u10 <= 3,
          "Mede estabilidade recente na janela móvel de 10 trabalhos.",
          "Isola a melhora recente do passivo antigo dos primeiros dias.",
          "Manter queda de erros na janela recente.", nv=3, warn=err_u10 <= 5)
    c.add("HP10", "hp10_erros_resolvidos_semana", "Erros encerrados no Tártaro nos últimos 7 dias",
          res_7d, ">= 10", res_7d >= 10,
          "Volume semanal de registros de erro movidos para `resolvido`.",
          "Comprova progresso concreto de limpeza do Tártaro.",
          "Conferir aplicados e drenar famílias repetidas.", nv=3)
    c.add("HP10", "hp10_meta_ouro_tartaro", "Meta ouro dos 12 trabalhos: Tártaro perto de zero (`<= 100` abertos)",
          len(erros_ab), "<= 100", len(erros_ab) <= 100,
          "Distância para zerar todos os erros abertos do Tártaro.",
          "Objetivo final declarado do Hércules.",
          "Seguir zerando família por família até esvaziar o Tártaro.", nv=5, warn=len(erros_ab) <= 1000)
    pct_soc = round(ctx["soc_bons"] / ctx["soc_tot"] * 100, 1) if ctx["soc_tot"] else 0.0
    c.add("HP10", "hp10_meta_ouro_socrates", "Meta ouro dos 12 trabalhos: Sócrates elogiando (`>= 80%`)",
          f"{pct_soc}%" if ctx["soc_tot"] else "0%", ">= 80%",
          pct_soc >= 80.0,
          "Aprovação dos indicadores na auditoria contínua do Sócrates.",
          "Segundo objetivo final declarado do Hércules.",
          "Reduzir falhas até o Sócrates elogiar a maioria dos KPIs.", nv=5, warn=pct_soc >= 50.0)
    c.add("HP10", "hp10_cardinalidade_perf_100", "Motor de performance entrega exatas 100 métricas (`HRP-001`..`HRP-100`)",
          len(c.itens) + 1, "= 100", len(c.itens) + 1 == 100,
          "Garante integridade estrutural das 10 dimensões de performance × 10 métricas.",
          "Assegura cobertura completa das 100 métricas focadas contra os erros.",
          "Manter 10 métricas por dimensão HP01–HP10.", nv=1)

    itens = c.itens
    total_m = len(itens)
    m_ok = sum(1 for x in itens if x["status"] == "ok")
    m_warn = sum(1 for x in itens if x["status"] == "warn")
    m_bad = sum(1 for x in itens if x["status"] == "bad")
    nota_pct = round(m_ok / total_m * 100.0, 1) if total_m else 0.0
    nv = classificar_nivel(nota_pct)

    dimensoes: list[dict[str, Any]] = []
    for d in DIMENSOES_PERF:
        did = d["id"]
        sub = [x for x in itens if x["dimensao"] == did]
        dtot = len(sub)
        dok = sum(1 for x in sub if x["status"] == "ok")
        dbad = sum(1 for x in sub if x["status"] == "bad")
        dnota = round(dok / dtot * 100.0, 1) if dtot else 0.0
        dimensoes.append({"id": did, "nome": d["nome"], "nota_pct": dnota, "ok": dok, "bad": dbad, "total": dtot})

    alavancas = [
        {"codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"], "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"]}
        for m in itens if m["status"] != "ok"
    ][:12]

    if persistir:
        try:
            db.execute(
                "INSERT OR REPLACE INTO agente_maturidade("
                "agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (AGENTE, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, total_m,
                 json.dumps(dimensoes, ensure_ascii=False), json.dumps(itens, ensure_ascii=False),
                 json.dumps(alavancas, ensure_ascii=False), now),
            )
            db.execute(
                "INSERT INTO agente_maturidade_hist(agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?)",
                (AGENTE, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, now),
            )
        except Exception:
            pass

    filtradas = itens
    if dimensao:
        filtradas = [m for m in filtradas if m["dimensao"] == dimensao.upper()]
    if status:
        filtradas = [m for m in filtradas if m["status"] == status.lower()]

    res: dict[str, Any] = {
        "agente": AGENTE,
        "prefixo": PREFIXO,
        "nivel_int": nv["nivel_int"],
        "nivel_float": nv["nivel_float"],
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota_pct,
        "metricas_ok": m_ok,
        "metricas_warn": m_warn,
        "metricas_bad": m_bad,
        "total_metricas": total_m,
        "total_dimensoes": len(dimensoes),
        "dimensoes": dimensoes,
        "alavancas": alavancas,
        "duracao_ms": round((time.time() - t0) * 1000, 1),
        "calculado_em": now,
    }
    if incluir_metricas:
        res["metricas"] = filtradas
    if not dimensao and not status and incluir_metricas:
        _CACHE[AGENTE] = (now, res)
    return res


def obter_performance_hercules_salva(max_age_s: float = 3600.0) -> dict[str, Any]:
    """Lê a performance salva (`hercules_perf`) no banco ou recalcula caso vencida/ausente."""
    row = db.one("SELECT * FROM agente_maturidade WHERE agente=?", (AGENTE,))
    if not row or (max_age_s > 0 and (time.time() - float(row.get("calculado_em") or 0)) > max_age_s):
        return calcular_performance_hercules(forcar=True)
    nota = float(row.get("nota_pct") or 0.0)
    nv = classificar_nivel(nota)
    metricas_raw = json.loads(row.get("metricas_json") or "[]")
    return {
        "agente": AGENTE,
        "prefixo": PREFIXO,
        "nivel_int": int(row.get("nivel_int") or 0),
        "nivel_float": float(row.get("nivel_float") or 0.0),
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota,
        "metricas_ok": int(row.get("metricas_ok") or 0),
        "metricas_warn": sum(1 for m in metricas_raw if m.get("status") == "warn"),
        "metricas_bad": sum(1 for m in metricas_raw if m.get("status") == "bad"),
        "total_metricas": int(row.get("total_metricas") or 100),
        "total_dimensoes": len(DIMENSOES_PERF),
        "dimensoes": json.loads(row.get("dimensoes_json") or "[]"),
        "metricas": metricas_raw,
        "alavancas": json.loads(row.get("alavancas_json") or "[]"),
        "calculado_em": float(row.get("calculado_em") or 0.0),
    }


def historico_performance_hercules(limit: int = 30) -> list[dict[str, Any]]:
    return db.query(
        "SELECT agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT ?",
        (AGENTE, max(1, min(int(limit), 200))),
    )
