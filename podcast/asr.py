"""Speech to text: let the user say the topic instead of typing it."""
from __future__ import annotations

from openai import OpenAI

from .config import ServiceConfig


class ASRError(Exception):
    """The speech could not be turned into text."""


def _to_traditional(text: str) -> str:
    """The school 'Asr' model writes Chinese in simplified characters; convert to Taiwan usage."""
    try:
        from opencc import OpenCC

        return OpenCC("s2twp").convert(text)
    except ImportError:
        return text


def transcribe(cfg: ServiceConfig, audio_path: str, language: str) -> str:
    if not cfg.ready:
        raise ASRError("No speech-recognition key found. Add it to .env (see .env.example).")
    if not audio_path:
        raise ASRError("Record something with the microphone first.")
    client = OpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=60)
    try:
        with open(audio_path, "rb") as f:
            result = client.audio.transcriptions.create(model=cfg.model, file=f, language=language)
    except Exception as exc:
        raise ASRError(f"The speech-recognition service failed: {exc}") from exc
    text = (result.text or "").strip()
    if not text:
        raise ASRError("I could not hear any words. Please try again.")
    return _to_traditional(text) if language == "zh" else text
