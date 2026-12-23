import pytest

from gateway.lei import com_lei


@pytest.mark.parametrize("categoria", ["atlas", "odisseu", "semideus", "hercules", "socrates", "olimpo"])
def test_agente_recebe_a_lei_no_prompt(categoria):
    antes = {"prompt": "faça", "x": 1}
    depois = com_lei(categoria, antes, "LEI")
    assert depois == {"prompt": "LEI\n\nfaça", "x": 1}
    assert antes == {"prompt": "faça", "x": 1}


def test_chat_recebe_como_system():
    antes = {"messages": [{"role": "user", "content": "oi"}]}
    depois = com_lei("atlas", antes, "LEI")
    assert depois["messages"] == [{"role": "system", "content": "LEI"}, {"role": "user", "content": "oi"}]
    assert len(antes["messages"]) == 1


@pytest.mark.parametrize("categoria", ["sdlc", "prometeu_arena", "", None])
def test_coder_prova_e_app_nao_recebem(categoria):
    assert com_lei(categoria, {"prompt": "faça"}, "LEI") == {"prompt": "faça"}


def test_nao_repete():
    uma = com_lei("atlas", {"prompt": "faça"}, "LEI")
    assert com_lei("atlas", uma, "LEI") == uma
    chat = com_lei("atlas", {"messages": []}, "LEI")
    assert com_lei("atlas", chat, "LEI") == chat


def test_sem_texto_ou_sem_prompt_nao_muda():
    assert com_lei("atlas", {"prompt": "faça"}, "") == {"prompt": "faça"}
    assert com_lei("atlas", {"arquivo": "a.mp3"}, "LEI") == {"arquivo": "a.mp3"}


def test_texto_padrao_vem_do_documento():
    assert com_lei("atlas", {"prompt": "faça"})["prompt"].startswith("LEI DOS AMBIENTES")
