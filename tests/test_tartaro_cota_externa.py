"""🌋 Tártaro: cota/limite de serviço externo (agy/claude) não pode inflar a família timeout (26/12/2026).

A cadeia de motores do Iolau falhava com "agy sem cota" + "claude: weekly limit" + "local não respondeu em 300 s";
o texto inteiro caía em timeout/alta e virava a maior família do Tártaro, gerando falsos alarmes de código.
"""
from gateway import tartaro


def test_cota_externa_nao_vira_timeout():
    bruto = ("Iolau (braco_reserva): agy: agy sem cota até 27/12 07:57 | "
             "claude: claude: You've hit your weekly limit · resets Dec 29 at 4am (America/Sao_Paulo) | "
             "local: qwen2.5-coder:14b não respondeu em 300 s (pela fila)")
    cat, sev, mot = tartaro.classificar_erro(bruto, "iolau", "iolau:socorro")
    assert cat == "auth_permissao" and sev == "baixa"
    assert "Cota/limite" in mot


def test_quota_reached_individua_nao_vira_timeout():
    bruto = ("Iolau (braco_reserva): agy: agy sem cota: Individual quota reached. "
             "Please upgrade your subscription to increase your limits. Resets in 5h20m59s. | "
             "claude: You've hit your weekly limit | local: qwen3:1.7b não respondeu em 300 s (pela fila)")
    cat, sev, _ = tartaro.classificar_erro(bruto, "iolau", "iolau:socorro")
    assert cat == "auth_permissao" and sev == "baixa"


def test_timeout_puro_continua_timeout_alta():
    bruto = "qwen2.5-coder:14b não respondeu em 300 s (pela fila)"
    cat, sev, _ = tartaro.classificar_erro(bruto, "ai_queue")
    assert cat == "timeout" and sev == "alta"


def test_pytest_timeout_da_cadeia_nao_vira_timeout():
    bruto = ("Iolau (braco_reserva): Command '[...pytest...]' timed out after 1500 seconds | "
             "claude: You've hit your weekly limit | local: qwen2.5-coder:14b não respondeu em 300 s")
    cat, sev, _ = tartaro.classificar_erro(bruto, "iolau", "iolau:socorro")
    assert cat == "auth_permissao" and sev == "baixa"
