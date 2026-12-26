"""O Zeus responde pela skill antes de gastar IA ou chamar o Felipe (Felipe, 24/12/2026)."""
from gateway import zeus_respostas

SKILL = """# x
- * | *token* => NÃO | nunca | lei
- * | apagar dado* => FELIPE | pede o Felipe | lei
- falador | usar a fila de IA: * => SIM | use a fila | código
texto solto => SIM
"""


def _skill(tmp_path, monkeypatch):
    p = tmp_path / "SKILL.md"
    p.write_text(SKILL, encoding="utf-8")
    monkeypatch.setenv("ZEUS_RESPOSTAS", str(p))


def test_sim_nao_e_felipe(tmp_path, monkeypatch):
    _skill(tmp_path, monkeypatch)
    assert zeus_respostas.consultar("falador", "usar a fila de IA: videos/escrever") == {
        "aprova": True, "porque": "use a fila", "quem": "respostas"}
    assert zeus_respostas.consultar("argos", "mostrar o TOKEN do app")["aprova"] is False
    r = zeus_respostas.consultar("hestia", "apagar dado antigo")
    assert r["aprova"] is False and r["porque"].startswith("NAO SEI")


def test_sem_linha_ou_sem_arquivo_devolve_none(tmp_path, monkeypatch):
    _skill(tmp_path, monkeypatch)
    assert zeus_respostas.consultar("argos", "trocar a porta") is None
    for caminho in ("", str(tmp_path / "nao-existe.md")):
        monkeypatch.setenv("ZEUS_RESPOSTAS", caminho)
        assert zeus_respostas.consultar("falador", "usar a fila de IA: x") is None
