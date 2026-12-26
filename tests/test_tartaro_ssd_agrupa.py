"""25/12/2026 (família ssd_disco de ai_queue): a mesma falta de espaço virava uma linha crítica por pedido, porque o
texto muda (GB livres do momento, "cooldown" nas repetições)."""
from gateway import db, tartaro

FALHA = "modelo 'qwen2.5vl:3b' não instalado e o download falhou: faxina do SSD "


def _registrar(fim: str, quando: float, modelo: str = "qwen2.5vl:3b") -> str:
    return tartaro.registrar_erro(origem="ai_queue", agente="perseu", modelo=modelo, erro_bruto=FALHA + fim,
                                  criado_em=quando, capturar_infra=False)["erro_id"]


def test_recusas_pela_mesma_falta_de_espaco_somam_numa_linha_so():
    ids = {
        _registrar("não conseguiu liberar espaço suficiente: caches: 0.0 GB (livre: 22.1 GB, precisa: 22.9 GB)", 7200.0),
        _registrar("em cooldown (22.3 GB livres; aguarde liberar espaço para 'qwen2.5vl:3b')", 7260.0),
        _registrar("em cooldown (21.6 GB livres; aguarde liberar espaço para 'qwen2.5vl:3b')", 7320.0),
    }
    assert len(ids) == 1
    assert db.one("SELECT ocorrencias FROM tartaro_erros WHERE erro_id=?", (ids.pop(),))["ocorrencias"] == 3


def test_outro_modelo_continua_em_linha_propria():
    fim = "em cooldown (22.3 GB livres; aguarde liberar espaço)"
    assert _registrar(fim, 7200.0) != _registrar(fim, 7200.0, modelo="qwen2.5vl:7b")


def test_registro_antigo_com_o_texto_inteiro_nao_duplica_na_releitura():
    fim = "em cooldown (22.3 GB livres; aguarde liberar espaço para 'qwen2.5vl:3b')"
    bruto = FALHA + fim
    fp, eid = tartaro._identidade("ai_queue", "perseu", None, "qwen2.5vl:3b", "ssd_disco", bruto, 2)
    db.garantir_modelo("qwen2.5vl:3b")
    db.execute("INSERT INTO tartaro_erros(erro_id, fingerprint, origem, agente, modelo, categoria_erro, severidade, "
               "motivo, erro_bruto, ocorrencias, status, criado_em, atualizado_em) "
               "VALUES(?,?,'ai_queue','perseu','qwen2.5vl:3b','ssd_disco','critica','m',?,1,'aberto',7200,7200)",
               (eid, fp, bruto))
    assert _registrar(fim, 7200.0) == eid
    assert db.one("SELECT COUNT(*) AS n FROM tartaro_erros")["n"] == 1
