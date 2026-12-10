"""Transcrição de áudio local (Whisper em MLX, Apple Silicon) para a fila de IA.

Modelos aceitos (nome curto → repositório MLX no Hugging Face, baixado na primeira vez):
    whisper-large-v3-turbo  (padrão, ~1.6 GB, rápido e bom em português)
    whisper-small           (~0.5 GB, mais leve)
Não usa nuvem: o áudio nunca sai do Mac.
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from typing import Any

log = logging.getLogger("gateway.whisper")

MODELOS = {
    "whisper-large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "whisper-small": "mlx-community/whisper-small-mlx",
}
PADRAO = "whisper-large-v3-turbo"


def repo_para(model: str) -> str:
    base = (model or PADRAO).split(":")[0]
    if base == "whisper":
        base = PADRAO
    if base not in MODELOS:
        raise ValueError(f"modelo de transcrição desconhecido '{model}' (use: {', '.join(MODELOS)})")
    return MODELOS[base]


def liberar() -> None:
    """Solta o modelo do Whisper da memória (o mlx-whisper guarda em cache e segura ~2 GB no processo do Gateway,
    o que tirava espaço dos modelos do Ollama no Mac de 16 GB)."""
    import gc
    try:
        from mlx_whisper import transcribe as _t
        import mlx.core as mx
        holder = getattr(__import__("sys").modules.get("mlx_whisper.transcribe"), "ModelHolder", None)
        if holder is not None:
            holder.model = None
            holder.model_path = None
        gc.collect()
        mx.clear_cache() if hasattr(mx, "clear_cache") else mx.metal.clear_cache()
        del _t
    except Exception as e:  # noqa: BLE001
        log.warning("não consegui liberar a memória do Whisper: %s", e)


def _ffmpeg() -> str:
    for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg"):
        if p == "ffmpeg" or os.path.exists(p):
            return p
    return "ffmpeg"


def transcrever(model: str, payload: dict) -> dict[str, Any]:
    """payload: {"file_path": caminho de áudio ou vídeo, "language": "pt" (opcional)}."""
    import mlx_whisper  # import tardio: só carrega MLX quando há transcrição

    src = payload["file_path"]
    lang = payload.get("language") or None
    # Extrai o áudio em WAV mono 16 kHz (aceita vídeo direto) com o ffmpeg do Homebrew
    with tempfile.TemporaryDirectory(prefix="gw_whisper_") as tmp:
        wav = os.path.join(tmp, "audio.wav")
        r = subprocess.run([_ffmpeg(), "-nostdin", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav],
                           capture_output=True, timeout=600)
        if r.returncode != 0 or not os.path.exists(wav):
            raise RuntimeError(f"ffmpeg não conseguiu extrair o áudio: {r.stderr.decode(errors='ignore')[-300:]}")
        try:
            out = mlx_whisper.transcribe(wav, path_or_hf_repo=repo_para(model), language=lang,
                                         condition_on_previous_text=False, verbose=None)
        finally:
            liberar()
    segs = [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
            for s in out.get("segments", [])]
    return {"text": (out.get("text") or "").strip(), "language": out.get("language"), "segments": segs}
