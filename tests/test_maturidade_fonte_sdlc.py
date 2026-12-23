"""A esteira mora no repo sdlc: os medidores têm que ler o código real, não o apelido de 6 linhas."""
from pathlib import Path

from gateway.maturidade.base import fonte
from gateway.maturidade_agentes.nucleo import _src_gw

GW = Path(__file__).resolve().parents[1]


def test_apelido_leva_ao_codigo_real():
    assert "nextPageToken" in _src_gw(GW, "gateway/sdlc_agente.py")
    assert "def exportar_prometheus" in _src_gw(GW, "gateway/sdlc_metricas.py")


def test_testes_da_esteira_sao_achados_no_repo_sdlc():
    assert fonte(GW, "tests/test_sdlc_seguranca_e_merge.py").is_file()


def test_nao_inventa_arquivo(tmp_path):
    assert not fonte(tmp_path, "tests/test_sdlc_seguranca_e_merge.py").is_file()
    assert not fonte(tmp_path, "gateway/sdlc_agente.py").is_file()
    assert not fonte(GW, "tests/test_sdlc_que_nao_existe.py").is_file()


def test_arquivo_local_de_verdade_tem_preferencia(tmp_path):
    (tmp_path / "gateway").mkdir()
    local = tmp_path / "gateway" / "sdlc_agente.py"
    local.write_text("x = 1\n")
    assert fonte(tmp_path, "gateway/sdlc_agente.py") == local


def test_medidores_reconhecem_o_codigo_atual():
    """Pool, tradutor de SQL e trava da faxina existem; o medidor procurava nomes antigos."""
    from gateway import maturidade_agentes as ma

    nomes = {
        "demeter": ("Camada `gateway/db.py` com pool thread-safe PG", "Tradutor seguro `? -> %s` em `db.py` ativo"),
        "hestia": ("Trava contra apagar modelos em uso ou aprovados",),
    }
    for agente, esperadas in nomes.items():
        r = ma.calcular_maturidade_agente(agente, forcar=True, persistir=False)
        achadas = {m["nome"]: m["ok"] for m in r["metricas"] if m["nome"] in esperadas}
        assert achadas == {n: True for n in esperadas}
