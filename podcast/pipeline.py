"""The whole flow: source -> script (LLM) -> voices (edge-tts) -> MP3 file."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from . import config
from .article import get_source_text
from .scriptgen import LANGUAGES, SAMPLES, Turn, generate_script
from .tts import synthesize


@dataclass
class Episode:
    title: str
    turns: list[Turn]
    language: str
    audio_path: Path
    script_path: Path

    def transcript_markdown(self) -> str:
        hosts = LANGUAGES[self.language]["hosts"]
        lines = [f"### {self.title}", ""] if self.title else []
        lines += [f"**{hosts[t.speaker]}:** {t.text}\n" for t in self.turns]
        return "\n".join(lines)


def make_episode(
    source: str,
    language: str,
    length: str,
    style: str,
    audience: str,
    speed: float,
    use_sample: bool = False,
    progress=lambda fraction, text: None,
) -> Episode:
    """Make one episode. `progress(fraction, text)` is called so the screen can show the steps."""
    if use_sample:
        title, turns = SAMPLES[language]
    else:
        progress(0.05, "Reading the source...")
        text, was_link = get_source_text(source)
        progress(0.15, "Writing the script with the LLM...")
        title, turns = generate_script(config.llm_config(), text, language, length, style, audience)

    progress(0.45, "Making the voices...")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    audio_path = config.OUTPUT_DIR / f"podcast-{stamp}.mp3"
    synthesize(
        turns,
        language,
        speed,
        audio_path,
        on_done=lambda done, total: progress(0.45 + 0.5 * done / total, f"Voices: {done}/{total} turns"),
    )

    hosts = LANGUAGES[language]["hosts"]
    script_path = audio_path.with_suffix(".txt")
    script_path.write_text(
        (title + "\n\n" if title else "") + "\n".join(f"{hosts[t.speaker]}: {t.text}" for t in turns),
        encoding="utf-8",
    )
    progress(1.0, "Done")
    return Episode(title, turns, language, audio_path, script_path)
