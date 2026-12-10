from gateway import ai_queue


def test_modelos_da_esteira_nunca_saem_na_faxina():
    assert {"qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.1:8b"} <= ai_queue.PROTECTED_CORE_MODELS
    assert "qwen2.5:0.5b" in ai_queue.PROTECTED_CORE_MODELS


def test_o_resto_da_fila_continua_inteiro():
    # 09/12: o 3b reescreveu o ai_queue.py inteiro com 12 linhas e o teste acima passou; o auditor pegou.
    from pathlib import Path
    assert len(Path(ai_queue.__file__).read_text().splitlines()) > 1000
    assert hasattr(ai_queue, "MAX_ALLOWED_MODEL_SIZE_GB")
