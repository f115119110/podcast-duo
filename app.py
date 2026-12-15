"""Podcast Duo: a Gradio app that turns an article, a link or a spoken topic into a two-host podcast."""
from __future__ import annotations

import gradio as gr

from podcast import config
from podcast.article import ArticleError
from podcast.asr import ASRError, transcribe
from podcast.pipeline import make_episode
from podcast.scriptgen import LANGUAGES, LENGTHS, STYLES, ScriptError
from podcast.tts import TTSError

LANG_CHOICES = [(v["label"], k) for k, v in LANGUAGES.items()]
LENGTH_CHOICES = [(f"{k.capitalize()} ({desc})", k) for k, (_, desc) in LENGTHS.items()]
STYLE_CHOICES = [("Casual chat", "casual"), ("Explainer for beginners", "explainer"), ("News briefing", "news")]


def on_generate(source, language, length, style, audience, speed, use_sample, progress=gr.Progress()):
    try:
        episode = make_episode(
            source,
            language,
            length,
            style,
            audience,
            speed,
            use_sample=use_sample,
            progress=lambda fraction, text: progress(fraction, desc=text),
        )
    except (ArticleError, ScriptError, TTSError) as exc:
        raise gr.Error(str(exc)) from exc
    return str(episode.audio_path), episode.transcript_markdown(), str(episode.script_path)


def on_transcribe(audio_path, language):
    try:
        return transcribe(config.asr_config(), audio_path, language)
    except ASRError as exc:
        raise gr.Error(str(exc)) from exc


with gr.Blocks(title="Podcast Duo") as demo:
    gr.Markdown(
        "# 🎙️ Podcast Duo\n"
        "Turn an article, a web link, or a topic you say out loud into a two-host podcast. "
        "*Both voices are synthetic (edge-tts).*"
    )
    with gr.Row():
        with gr.Column(scale=5):
            source = gr.Textbox(
                label="Article, link or topic",
                lines=8,
                placeholder="Paste an article, a web link (https://...), or just a topic such as 'How do vaccines work?'",
            )
            mic = gr.Audio(sources=["microphone"], type="filepath", label="Or say your topic")
            speak_btn = gr.Button("Turn my voice into text")
            with gr.Row():
                language = gr.Radio(LANG_CHOICES, value="en", label="Podcast language")
                length = gr.Radio(LENGTH_CHOICES, value="short", label="Length")
            style = gr.Dropdown(STYLE_CHOICES, value="casual", label="Style")
            audience = gr.Textbox(
                label="Who will listen? (optional)", placeholder="e.g. first-year students who commute by bus"
            )
            speed = gr.Slider(0.8, 1.3, value=1.0, step=0.05, label="Speaking speed")
            use_sample = gr.Checkbox(label="Use the sample script (no API key needed, to try the voices)")
            go_btn = gr.Button("Make my podcast", variant="primary")
        with gr.Column(scale=5):
            audio_out = gr.Audio(label="Your episode", type="filepath")
            transcript = gr.Markdown()
            script_file = gr.File(label="Download the script")

    speak_btn.click(on_transcribe, [mic, language], source)
    go_btn.click(
        on_generate,
        [source, language, length, style, audience, speed, use_sample],
        [audio_out, transcript, script_file],
    )

if __name__ == "__main__":
    demo.launch()
