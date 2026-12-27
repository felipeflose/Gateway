"""Busca na internet sobre um modelo: Ollama e Hugging Face. O texto de fora é dado, nunca ordem."""
import json

from gateway import modelo_pesquisa as m

OLLAMA = '<html><meta name="description" content="Family of small &amp; fast\n models."/></html>'
HF = json.dumps([{"id": "HuggingFaceTB/SmolLM2-135M", "downloads": 9, "pipeline_tag": "text-generation"},
                 {"id": "HuggingFaceTB/SmolLM-135M", "downloads": 1500, "pipeline_tag": "text-generation"}])


def pega(paginas, vistos=None):
    def _p(url):
        if vistos is not None:
            vistos.append(url)
        for pedaco, texto in paginas.items():
            if pedaco in url:
                return texto
        raise RuntimeError("404")
    return _p


def test_junta_as_duas_fontes():
    vistos = []
    r = m.pesquisar("smollm:135m", pegar=pega({"ollama.com": OLLAMA, "huggingface.co": HF}, vistos))
    assert r["resumo"] == "Family of small & fast models. Hugging Face: HuggingFaceTB/SmolLM-135M, text-generation, 1500 downloads."
    assert r["fontes"] == ["https://ollama.com/library/smollm", "https://huggingface.co/HuggingFaceTB/SmolLM-135M"]
    assert vistos == ["https://ollama.com/library/smollm", "https://huggingface.co/api/models?search=smollm-135m&sort=downloads&limit=10"]


def test_modelo_parecido_nao_serve():
    so_o_2 = json.dumps([{"id": "HuggingFaceTB/SmolLM2-135M", "downloads": 9, "pipeline_tag": "text-generation"}])
    r = m.pesquisar("smollm:135m", pegar=pega({"ollama.com": OLLAMA, "huggingface.co": so_o_2}))
    assert "SmolLM2" not in r["resumo"] and r["fontes"] == ["https://ollama.com/library/smollm"]


def test_derivado_de_terceiro_nao_serve():
    hf = json.dumps([{"id": "alguem/TextSynth-Phi4-14B-GGUF", "downloads": 9, "pipeline_tag": None}])
    assert m.pesquisar("phi4:14b", pegar=pega({"huggingface.co": hf})) == {"resumo": "", "fontes": []}


def test_uma_fonte_fora_nao_derruba_a_outra():
    r = m.pesquisar("smollm:135m", pegar=pega({"huggingface.co": HF}))
    assert r["resumo"].startswith("Hugging Face: ") and len(r["fontes"]) == 1


def test_sem_internet_diz_que_nao_achou():
    assert m.pesquisar("smollm:135m", pegar=pega({})) == {"resumo": "", "fontes": []}


def test_descricao_longa_e_cortada():
    r = m.pesquisar("x:1b", pegar=pega({"ollama.com": '<meta name="description" content="' + "a" * 900 + '"/>'}))
    assert len(r["resumo"]) == 300


def test_nome_estranho_nao_vira_endereco():
    vistos = []
    assert m.pesquisar("../../etc?x=1", pegar=pega({"ollama.com": OLLAMA}, vistos)) == {"resumo": "", "fontes": []}
    assert vistos == []
