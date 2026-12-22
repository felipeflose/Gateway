"""21/12/2026 (Tártaro, família 'desconhecido' de cerbero/ai): apagar modelo é rotina do Gateway.
'model_deleted: <modelo>' (Ollama recusou o DELETE) é falha de gestão de modelos, não erro desconhecido;
e 'model_delete_denied' (proteção funcionando) não pode voltar a contar como erro no Tártaro."""
from gateway import ai_queue, audit, tartaro
from tests.conftest import manifest, pais
from tests.test_ai_queue import FakeOllama, make_queue


def test_model_deleted_nao_e_mais_desconhecido():
    cat, sev, mot = tartaro.classificar_erro("model_deleted: qwen2.5-coder:1.5b", "ai", "model_deleted")
    assert cat == "download_modelo" and sev == "baixa" and "gestão de modelos" in mot.lower()
    assert tartaro.classificar_erro("Ollama recusou", "ai", "model_deleted")[0] == "download_modelo"


def test_delete_recusado_pela_fila_nao_vira_erro_no_tartaro():
    audit.record("ai", "model_delete_denied", status="denied", error="em uso na fila (t1)")
    audit.record("ai", "model_delete_denied", status="denied", error="modelo base protegido")
    assert tartaro.listar_erros(origem="ai") == []          # proteção funcionando não é erro
    audit.record("ai", "denied_too_long", status="denied", error="~9000 tokens > 4096")
    assert len(tartaro.listar_erros(origem="ai")) == 1      # recusa de verdade continua contando


def test_faxina_apagando_modelo_registra_categoria_de_gestao_nao_desconhecido():
    """O DELETE que falha (Ollama fora/ocupado) chega ao Tártaro classificado, sem inflar 'desconhecido'."""
    import httpx

    class OllamaCaido(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/delete":
                return httpx.Response(500, text="boom")
            return super().__call__(req)

    q = make_queue(OllamaCaido(), start=False)
    pais(apps=["demo"], modelos=["qwen2.5-coder:1.5b"])
    ok, why = q.delete_model("qwen2.5-coder:1.5b")
    assert ok is False and why == "Ollama recusou"
    (e,) = tartaro.listar_erros(origem="ai")
    assert e["categoria_erro"] == "download_modelo" and e["severidade"] == "baixa"
    assert "model_deleted" in e["erro_bruto"]
