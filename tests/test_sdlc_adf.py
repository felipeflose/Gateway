from gateway import sdlc


def _p(*nos):
    return {"type": "paragraph", "content": list(nos)}


def _t(s):
    return {"type": "text", "text": s}


def test_adf_de_verdade_vira_uma_linha_por_paragrafo():
    doc = {"type": "doc", "version": 1, "content": [_p(_t("**Spec:** card")), _p(_t("**Aceite:** "), _t("python3 x.py"))]}
    assert sdlc.adf_to_text(doc) == "**Spec:** card\n**Aceite:** python3 x.py"


def test_quebra_de_linha_e_lista_e_bloco_de_codigo():
    doc = {"type": "doc", "content": [
        _p(_t("a"), {"type": "hardBreak"}, _t("b")),
        {"type": "bulletList", "content": [{"type": "listItem", "content": [_p(_t("c"))]},
                                           {"type": "listItem", "content": [_p(_t("d"))]}]},
        {"type": "codeBlock", "content": [_t("x = 1")]},
        {"type": "rule"}]}
    assert sdlc.adf_to_text(doc) == "a\nb\nc\nd\nx = 1\n"


def test_formato_antigo_e_texto_e_nada():
    assert sdlc.adf_to_text({"content": [[_t("a"), _t("b")], [_t("c")]]}) == "a\nb\nc"
    assert sdlc.adf_to_text("**Spec:** card") == "**Spec:** card"
    assert sdlc.adf_to_text(None) == ""
