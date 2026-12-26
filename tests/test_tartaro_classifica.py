"""O que caía em "desconhecido" ganha categoria, sem criar cópia do que já estava gravado."""
import pytest

from gateway import db, tartaro


@pytest.mark.parametrize("texto, categoria", [
    ("om_write: OpenMetadata indisponível (ConnectError)", "rede_http"),
    ("modelo 'x:1b' não está no SSD, não tem as 6 provas e quem pediu não tem prioridade do Zeus para baixar",
     "download_modelo"),
    ("app_down: sem detalhe", "rede_http"),
    ("o pedido encheu o contexto de 4096 tokens", "contexto_estouro"),
    ("GET /v1/admin/omega: name 'conex_tot' is not defined", "codigo_teste"),
    ("Ollama 404: model 'phi:1b' not found", "download_modelo"),
    ("NVIDIA respondeu vazio (fim: length)", "json_invalido"),
    ("NVIDIA passou de 40 passos sem terminar", "timeout"),
    ('send_failed: {"error":"WhatsApp não conectado (status=starting)"}', "rede_http"),
])
def test_mensagens_comuns_tem_categoria(texto, categoria):
    assert tartaro.classificar_erro(texto, "teste")[0] == categoria


def _antigo(texto: str) -> str:
    """Grava como era antes das regras: categoria desconhecido."""
    return tartaro.registrar_erro(origem="teste_classe", erro_bruto=texto, categoria_erro="desconhecido",
                                  criado_em=7200.0, capturar_infra=False)["erro_id"]


def _linhas(texto: str) -> list:
    return db.query("SELECT erro_id, categoria_erro, ocorrencias FROM tartaro_erros WHERE erro_bruto=?", (texto,))


def test_historico_relido_nao_cria_copia():
    texto = "om_write: OpenMetadata indisponível (ConnectError) zz"
    eid = _antigo(texto)
    tartaro.registrar_erro(origem="teste_classe", erro_bruto=texto, criado_em=7200.0, ocorrencias_alvo=1,
                           capturar_infra=False)
    assert [(r["erro_id"], r["categoria_erro"], r["ocorrencias"]) for r in _linhas(texto)] == [(eid, "rede_http", 1)]


def test_reclassifica_o_que_ja_estava_gravado_sem_mudar_a_identidade():
    texto = "app_down: sem detalhe ww"
    eid = _antigo(texto)
    assert tartaro.reclassificar_desconhecidos() >= 1
    assert [(r["erro_id"], r["categoria_erro"]) for r in _linhas(texto)] == [(eid, "rede_http")]
