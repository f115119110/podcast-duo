"""Text-to-speech with edge-tts (free, no key): one voice per host, joined into one MP3."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import edge_tts

from .scriptgen import Turn

# For each host: the first voice is preferred, the others are used if it is not working
# (a single edge-tts voice can be down for a while on the service side).
VOICES = {
    "zh": (
        ("zh-TW-HsiaoChenNeural", "zh-TW-HsiaoYuNeural"),  # host A, woman
        ("zh-TW-YunJheNeural", "zh-CN-YunxiNeural"),  # host B, man
    ),
    "en": (
        ("en-US-JennyNeural", "en-US-AriaNeural"),
        ("en-US-GuyNeural", "en-US-DavisNeural"),
    ),
}
PROBE_TEXT = {"zh": "好", "en": "OK"}

MAX_PARALLEL = 4  # be polite to the free service
PROBE_TIMEOUT = 8  # seconds to wait when testing whether a voice works
SPEAK_TIMEOUT = 30  # seconds for one line
CACHE_SECONDS = 600  # remember a working voice for 10 minutes

_voice_cache: dict[tuple[str, ...], tuple[float, str]] = {}


class TTSError(Exception):
    """Speech could not be made."""


def rate_text(speed: float) -> str:
    """1.0 -> '+0%', 1.2 -> '+20%', 0.8 -> '-20%' (the format edge-tts wants)."""
    return f"{round((speed - 1) * 100):+d}%"


async def _collect(text: str, voice: str, rate: str) -> bytes:
    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
    return bytes(audio)


async def _works(voice: str, text: str) -> bool:
    try:
        return bool(await asyncio.wait_for(_collect(text, voice, "+0%"), PROBE_TIMEOUT))
    except Exception:
        return False


async def _pick_voice(candidates: tuple[str, ...], probe_text: str) -> str:
    """Return the first voice that really works now. One voice per host keeps the whole episode consistent."""
    cached = _voice_cache.get(candidates)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]
    for voice in candidates:
        if await _works(voice, probe_text):
            _voice_cache[candidates] = (time.time(), voice)
            return voice
    return candidates[0]  # none worked: let the real request report the error


async def _speak(text: str, voice: str, rate: str) -> bytes:
    """Make the audio for one turn. edge-tts sometimes fails: retry a few times."""
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            audio = await asyncio.wait_for(_collect(text, voice, rate), SPEAK_TIMEOUT)
            if audio:
                return audio
            last_error = TTSError("empty audio")
        except Exception as exc:
            last_error = exc
        await asyncio.sleep(1 + attempt)
    raise TTSError(f"edge-tts failed for: {text[:30]!r} with voice {voice} ({last_error})")


async def _speak_all(turns: list[Turn], language: str, speed: float, on_done) -> list[bytes]:
    probe_text = PROBE_TEXT[language]
    voices = await asyncio.gather(*(_pick_voice(c, probe_text) for c in VOICES[language]))
    rate = rate_text(speed)
    gate = asyncio.Semaphore(MAX_PARALLEL)
    finished = 0

    async def one(turn: Turn) -> bytes:
        nonlocal finished
        async with gate:
            data = await _speak(turn.text, voices[turn.speaker], rate)
        finished += 1
        on_done(finished, len(turns))
        return data

    return await asyncio.gather(*(one(t) for t in turns))


def synthesize(turns: list[Turn], language: str, speed: float, out_path: Path, on_done=lambda done, total: None) -> Path:
    """Speak every turn with the host's voice and save the whole show as one MP3 file."""
    if not turns:
        raise TTSError("There is nothing to say.")
    parts = asyncio.run(_speak_all(turns, language, speed, on_done))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # edge-tts returns plain MP3 frames, so joining the bytes in order makes one playable file.
    out_path.write_bytes(b"".join(parts))
    return out_path
