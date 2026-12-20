from pathlib import Path

from gateway import ai_queue


def test_coder_14b_fica_no_ssd_e_o_auditor_nao():
    assert "qwen2.5-coder:14b" in ai_queue.PROTECTED_CORE_MODELS
    assert "phi4:14b" in ai_queue.PROTECTED_CORE_MODELS
    assert "qwen2.5-coder:32b" not in ai_queue.PROTECTED_CORE_MODELS
    assert len(Path(ai_queue.__file__).read_text().splitlines()) > 1000
