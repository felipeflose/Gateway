import json

import pytest

from gateway import db, odisseu, odisseu_portao

APELIDO = "import sys\nfrom sdlc import sdlc_x as _m\nsys.modules[__name__] = _m\n"
MOLDE = "O QUE: x\nASSINATURA: x\nEXEMPLOS: x\nCASOS-LIMITE: x\nPASSOS: x\nNÃO FAÇA: x\n"


def _issue(arquivos, labels=("gateway", "sdlc")):
    d = f"Pedido: mexer em {arquivos}\nSpec: card\nNível: 1\nArquivos: {arquivos}\nAceite: python3 -c 'import a'\n{MOLDE}"
    return {"key": "KAN-1", "fields": {"summary": "Card", "labels": list(labels), "description": d}}


class Jira:
    def __init__(self, cai=False):
        self.cai, self.feito = cai, []

    def atualizar_card(self, key, descricao, add_labels=()):
        if self.cai:
            raise RuntimeError("Jira caiu")
        self.feito.append(("desc", descricao, tuple(add_labels)))

    def tirar_label(self, key, label):
        self.feito.append(("tirar", label))

    def comentar(self, key, texto):
        self.feito.append(("comentar", texto))


@pytest.fixture
def repos(tmp_path):
    gw, sd = tmp_path / "gw", tmp_path / "sd"
    for p in (gw / "gateway", sd / "sdlc"):
        p.mkdir(parents=True)
    (gw / "gateway" / "sdlc_x.py").write_text(APELIDO)
    (gw / "gateway" / "fila.py").write_text("X = 1\n")
    (sd / "sdlc" / "sdlc_x.py").write_text("X = 1\n")
    for nome, pasta in (("gateway", gw), ("sdlc", sd)):
        db.execute("INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
                   (nome, json.dumps({"sdlc": {"pasta": str(pasta)}, "jira_epic": "KAN-1"})))
    return gw


def _pedir(*a, **k):
    raise AssertionError("não precisa do modelo")


def test_card_do_atalho_vai_para_o_sdlc_e_sai_pronto(repos):
    j = Jira()
    r = odisseu.processar_card(_issue("gateway/sdlc_x.py"), jira=j, pedir=_pedir)
    desc = j.feito[0][1]
    assert "Arquivos: sdlc/sdlc_x.py" in desc and "gateway/sdlc_x.py" not in desc
    assert ("tirar", "gateway") in j.feito and r["status"] in ("aprovado", "ajustado")
    assert db.one("SELECT app FROM odisseu_cards WHERE card_key='KAN-1'")["app"] == "sdlc"


def test_so_muda_quando_todo_arquivo_principal_e_atalho(repos):
    assert odisseu_portao.mudar_para_sdlc(repos, _issue("gateway/fila.py")["fields"]["description"], ["gateway"]) is None
    assert odisseu_portao.mudar_para_sdlc(repos, _issue("gateway/fila.py, gateway/sdlc_x.py")["fields"]["description"], ["gateway"]) is None
    assert odisseu_portao.mudar_para_sdlc(repos, "Pedido: sem arquivos", ["gateway"]) is None


def test_jira_fora_do_ar_deixa_o_card_como_estava(repos):
    issue = _issue("gateway/sdlc_x.py")
    aud = odisseu.auditar_card(issue)
    assert odisseu._levar_para_o_sdlc(issue, aud, Jira(cai=True)) is issue
