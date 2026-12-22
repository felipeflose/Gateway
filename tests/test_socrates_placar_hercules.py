"""O placar do Hércules diz o que o Sócrates ainda cobra: ele não elogia ninguém."""
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "gateway" / "static" / "hercules_painel.js").read_text(encoding="utf-8")


def test_placar_mostra_cobranca_e_nao_elogio():
    assert "elogios do Sócrates" not in JS
    assert "o Sócrates ainda cobra" in JS
    assert "const soc = d.socrates || {}, cobra = (soc.perguntas || 0) - (soc.elogios || 0);" in JS
    assert '`${cobra} de ${soc.perguntas || 0}`, cobra ? "var(--bad)" : "var(--ok)"' in JS
    assert "pct + \"%\"" not in JS
