"""O Odisseu escolhe o Modelo: do card pelo placar do tipo de trabalho (Felipe, 30/12/2026)."""
import pytest

from gateway import arena_prometeu, atlas, odisseu, tartaro


@pytest.mark.parametrize("arquivos,pedido,esperada", [
    ("tests/test_a.py (novo)", "cobrir o limite", "escrever_teste"),
    ("app/novo.py (novo), tests/test_novo.py (novo)", "somar", "funcao_nova"),
    ("app/a.py, tests/test_a.py", "validar a prioridade", "validar_e_levantar_erro"),
    ("app/a.py, tests/test_a.py", "corrigir o bug da divisão", "corrigir_defeito"),
    ("app/a.py, tests/test_a.py", "acrescentar a média", "acrescentar_em_arquivo"),
    ("app/a.py, tests/test_a.py", "mostrar em reais", "trocar_trecho"),
])
def test_tipo_de_trabalho_do_card(arquivos, pedido, esperada):
    assert odisseu._habilidade(f"Pedido: {pedido}\nArquivos: {arquivos}\nAceite: x") == esperada


def test_a_linha_modelo_recebe_quem_mais_acerta_aquilo(monkeypatch):
    nota = lambda a: {"corrigir_defeito": {"acertos": a, "total": 3}}
    monkeypatch.setattr(arena_prometeu, "placar_habilidades", lambda: {"fraco:7b": nota(1), "bom:7b": nota(3), "fora:7b": nota(3), "banido:7b": nota(3)})
    monkeypatch.setattr(atlas, "_modelos_instalados_fila", lambda: ["fraco:7b", "bom:7b", "banido:7b"])
    monkeypatch.setattr(tartaro, "modelos_no_tartaro", lambda: [{"model": "banido:7b"}])
    desc = "Pedido: corrigir o bug\nModelo: fraco:7b\nArquivos: a.py\n"
    assert "Modelo: bom:7b\n" in odisseu._com_a_arma_da_habilidade(desc)


def test_sem_prova_o_card_fica_como_estava(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "placar_habilidades", lambda: {})
    desc = "Pedido: corrigir\nModelo: x:7b\nArquivos: a.py\n"
    assert odisseu._com_a_arma_da_habilidade(desc) == desc
