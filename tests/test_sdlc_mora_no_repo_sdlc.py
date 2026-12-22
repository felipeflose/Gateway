"""A esteira mora no repo sdlc (~/sdlc, github.com/felipeflose/sdlc). Em gateway/sdlc*.py fica só o apelido.

Card do Gateway que reescrever um desses arquivos com código de verdade cai aqui: a mudança vai para o app `sdlc`.
"""
import importlib
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_cada_gateway_sdlc_e_apelido_do_pacote_sdlc():
    arquivos = sorted((RAIZ / "gateway").glob("sdlc*.py"))
    assert len(arquivos) >= 26
    for p in arquivos:
        texto = p.read_text()
        assert len(texto.splitlines()) <= 12, f"{p.name} tem código: a esteira mora em ~/sdlc"
        assert f"from sdlc import {p.stem} as _m" in texto, p.name
        try:
            m = importlib.import_module(f"gateway.{p.stem}")
        except ModuleNotFoundError as e:   # sdlc_dashboard pede aiohttp, que o venv não tem (já era assim)
            assert e.name not in ("sdlc", f"sdlc.{p.stem}"), e
            continue
        assert m is sys.modules[f"sdlc.{p.stem}"], p.name


def test_skill_do_coder_vem_do_repo_sdlc():
    from gateway import sdlc_skill
    assert Path(sdlc_skill.ARQUIVO).is_file()
    assert not (RAIZ / "docs" / "sdlc" / "SKILL_CODER.md").exists()


def test_aba_esteira_leva_ao_repo_sdlc():
    html = (RAIZ / "gateway" / "panel.html").read_text()
    aba = html.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert 'href="https://github.com/felipeflose/sdlc"' in aba


def test_acessos_rapidos_tem_a_sdlc():
    html = (RAIZ / "gateway" / "panel.html").read_text()
    links = html.split("const APP_LINKS=", 1)[1].split(";", 1)[0]
    assert '["sdlc",' in links and '"/#esteira"' in links
