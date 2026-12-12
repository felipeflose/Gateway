from gateway import sdlc as s


def test_campo_com_ou_sem_negrito():          # o aceite do KAN-1583 (spec gateway-esteira-revisao-2)
    assert s._campo('Spec: card\nAceite: pytest -q\n', 'Spec') == 'card'
    assert s._campo('Spec: card\nAceite: pytest -q\n', 'Aceite') == 'pytest -q'
    assert s._campo('**Spec:** docs/x.md', 'Spec') == 'docs/x.md'
    assert s._campo('x\n  **Arquivos:** a.py, b.py', 'Arquivos') == 'a.py, b.py'
    assert s._campo('Spec completa: y', 'Spec') is None
    assert s._campo('nada', 'Spec') is None


def test_card_criado_pelo_claude_com_negrito_como_marca():
    def p(*textos):
        return {"type": "paragraph", "content": list(textos)}
    neg = lambda t: {"type": "text", "text": t, "marks": [{"type": "strong"}]}
    txt = lambda t: {"type": "text", "text": t}
    desc = {"type": "doc", "content": [p(neg("Spec:"), txt(" card")), p(neg("Aceite:"), txt(" pytest -q")),
                                       p(neg("Arquivos:"), txt(" a.py")), p(neg("Nível:"), txt(" junior"))]}
    card, = s.cards_prontos(buscar=lambda jql: [{"key": "KAN-9", "fields": {"labels": ["sdlc", "app1", "pronto-para-ia"], "description": desc}}])
    assert (card["app"], card["spec"], card["aceite"], card["arquivos"], card["nivel"]) == ("app1", "card", "pytest -q", ["a.py"], "junior")
