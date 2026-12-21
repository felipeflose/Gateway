"""session_lost do WhatsApp não pode virar a família timeout (falso alarme que mais pesa no Tártaro).

O Baileys cai e reconecta sozinho com frequência ("session_lost: timed out"); isso é oscilação
transitória de rede, não timeout de LLM. A classificação determinística tem que separar os dois.
"""
from gateway import tartaro


def test_session_lost_timed_out_nao_e_timeout_de_llm():
    cat, sev, mot = tartaro.classificar_erro("session_lost: timed out", "whatsapp", "session_lost")
    assert cat == "rede_http"
    assert sev == "baixa"
    assert "WhatsApp" in mot


def test_session_lost_loggedOut_tambem_nao_e_timeout():
    cat, _sev, _mot = tartaro.classificar_erro(
        "session_lost: loggedOut: sessão removida do celular; novo QR necessário", "whatsapp", "session_lost")
    assert cat == "rede_http"


def test_timeout_real_de_llm_continua_timeout_alta():
    cat, sev, _mot = tartaro.classificar_erro(
        "Ollama 500 [qwen2.5-coder:14b]: timed out waiting for llama-server to start", "ai_queue", "generate")
    assert cat == "timeout"
    assert sev == "alta"
