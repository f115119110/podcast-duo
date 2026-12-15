"""Ask an LLM to write a two-host dialogue, and read its answer safely."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from openai import OpenAI

from .config import ServiceConfig


class ScriptError(Exception):
    """The script could not be written or understood."""


@dataclass
class Turn:
    speaker: int  # 0 = host A, 1 = host B
    text: str


LANGUAGES = {
    "zh": {"label": "中文 (繁體)", "name": "Traditional Chinese (Taiwan usage)", "hosts": ("小晴", "阿哲")},
    "en": {"label": "English", "name": "English", "hosts": ("Mia", "Leo")},
}

# (number of turns, how long it sounds)
LENGTHS = {
    "short": (10, "about 1 minute"),
    "medium": (28, "about 2-3 minutes"),
}

STYLES = {
    "casual": "a relaxed, friendly chat between two friends; light humour is welcome",
    "explainer": "an explainer for beginners: Host A asks the questions a beginner would ask, Host B explains simply with examples",
    "news": "a short news briefing: clear, neutral, and to the point, with one host adding context",
}

_SYSTEM = """You write scripts for a short two-host podcast that people will LISTEN to.
Host A and Host B talk to each other. Output ONLY valid JSON, nothing else:
{"title": "<short episode title>", "dialogue": [{"speaker": "A", "text": "..."}, {"speaker": "B", "text": "..."}]}

Rules:
- Write in {language}.
- Host A is named {name_a} and Host B is named {name_b}. They may call each other by these names. In the JSON, "speaker" must be exactly "A" or "B", and the two hosts must take turns. The letters A and B are only labels: never say "Host A", "Host B", "A" or "B" in the spoken text.
- Use {turns} turns in total. Host A opens with a short welcome and the topic; Host B closes with a one-sentence summary.
- Every turn is 1 to 3 SHORT spoken sentences. Plain speech only: no markdown, no lists, no emojis, no stage directions, no links.
- Use only facts that are in the source material. If the source is just a topic, say only well-known facts and do not invent numbers, names or quotes.
- Sound like real people: short sentences, natural reactions ("Right!", "Wait, really?"), but no filler that adds nothing.
- Style: {style}.
- Audience: {audience}.
"""


def build_messages(source: str, language: str, length: str, style: str, audience: str) -> list[dict]:
    turns, _ = LENGTHS[length]
    name_a, name_b = LANGUAGES[language]["hosts"]
    system = (
        _SYSTEM.replace("{language}", LANGUAGES[language]["name"])
        .replace("{name_a}", name_a)
        .replace("{name_b}", name_b)
        .replace("{turns}", str(turns))
        .replace("{style}", STYLES[style])
        .replace("{audience}", audience.strip() or "a general audience")
    )
    user = f"Source material (article, text or topic):\n\n{source}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---------- reading the answer ----------

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_LINE_RE = re.compile(r"^[\s*#>\-]*\**\s*([^:：*\n]{1,30}?)\s*\**\s*[:：]\s*\**\s*(.+)$")
_LABEL_RE = re.compile(r"(?:host\s*|主持人\s*)?([ab])", re.IGNORECASE)


def clean_for_speech(text: str) -> str:
    """Remove things a voice would read out loud by mistake."""
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*_`#>~]+", "", text)
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _load_json(raw: str):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start, end = text.find(open_ch), text.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


def _host_index(label: str, hosts: tuple[str, str]) -> int | None:
    """Which host is this speaker label? Accepts 'A', 'Host B', or the host's real name. None if unknown."""
    label = label.strip().strip("*[]()").strip()
    for index, name in enumerate(hosts):
        if name and label.lower() == name.lower():
            return index
    match = _LABEL_RE.fullmatch(label)
    if match:
        return 0 if match.group(1).lower() == "a" else 1
    return None


def parse_script(raw: str, hosts: tuple[str, str] = ("", "")) -> tuple[str, list[Turn]]:
    """Turn the LLM answer into (title, turns).

    Accepts JSON or plain 'Name: ...' lines. A speaker can be written as A/B, 'Host B' or the host's real name
    (pass the names in `hosts`). If the speakers cannot be told apart, the two hosts take turns.
    """
    raw = _THINK_RE.sub("", raw or "").strip()
    title = ""
    items: list[tuple[str, str]] = []

    data = _load_json(raw)
    if isinstance(data, dict):
        title = str(data.get("title", "")).strip()
        data = data.get("dialogue") or data.get("turns") or data.get("script")
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                items.append((str(item.get("speaker", "")), str(item.get("text", ""))))

    if not items:  # fallback: lines such as "A: hello", "**Host B:** hi" or "Mia: hello"
        for line in raw.splitlines():
            match = _LINE_RE.match(line.strip())
            if match and _host_index(match.group(1), hosts) is not None:
                items.append((match.group(1), match.group(2)))

    turns: list[Turn] = []
    for speaker, text in items:
        text = clean_for_speech(text)
        if not text:
            continue
        who = _host_index(speaker, hosts)
        if who is None:  # unknown label: the other host speaks after the previous one
            who = 1 - turns[-1].speaker if turns else 0
        turns.append(Turn(who, text))

    if len(turns) < 2:
        raise ScriptError("The LLM did not return a usable dialogue.")
    if len({t.speaker for t in turns}) == 1 and len(turns) >= 4:
        # one voice for everything would sound wrong for a two-host show: take turns instead
        for i, turn in enumerate(turns):
            turn.speaker = i % 2
    return title, turns


# ---------- calling the LLM ----------

def generate_script(
    cfg: ServiceConfig, source: str, language: str, length: str, style: str, audience: str
) -> tuple[str, list[Turn]]:
    if not cfg.ready:
        raise ScriptError(
            "No LLM key found. Copy .env.example to .env and add your key, "
            "or tick 'Use the sample script' to try the voices without a key."
        )
    client = OpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=90)
    messages = build_messages(source, language, length, style, audience)

    last_error: Exception | None = None
    for attempt in range(2):  # one retry if the answer cannot be read
        try:
            reply = client.chat.completions.create(model=cfg.model, messages=messages, temperature=0.7)
            return parse_script(reply.choices[0].message.content or "", LANGUAGES[language]["hosts"])
        except ScriptError as exc:
            last_error = exc
            messages = messages + [
                {"role": "user", "content": "Your answer was not valid JSON. Answer again with ONLY the JSON object."}
            ]
        except Exception as exc:  # network, key or quota problems
            raise ScriptError(f"The LLM service failed: {exc}") from exc
    raise ScriptError(str(last_error))


# ---------- built-in sample (works without any key) ----------

SAMPLES = {
    "en": (
        "Why do we need sleep?",
        [
            Turn(0, "Welcome to Podcast Duo! Today's question: why do we need sleep?"),
            Turn(1, "Great question, Mia. Short answer: sleep is when the brain cleans up and saves what you learned."),
            Turn(0, "So an all-nighter before an exam is a bad idea?"),
            Turn(1, "Pretty much. Without sleep, memories do not settle well, and you also focus worse the next day."),
            Turn(0, "What can people do to sleep better?"),
            Turn(1, "Keep a regular bedtime, avoid screens late at night, and keep the room dark and cool."),
            Turn(0, "Simple enough. Anything else?"),
            Turn(1, "To sum up: sleep helps memory and focus, so protect it. Thanks for listening!"),
        ],
    ),
    "zh": (
        "為什麼我們需要睡覺？",
        [
            Turn(0, "歡迎收聽 Podcast Duo！今天的問題是：為什麼我們需要睡覺？"),
            Turn(1, "這個問題很棒。簡單說，睡覺的時候大腦會整理資料，也會把白天學到的東西存起來。"),
            Turn(0, "所以考試前熬夜念書，其實不太好嗎？"),
            Turn(1, "沒錯。沒睡飽的話，記憶不容易穩固，隔天也比較難專心。"),
            Turn(0, "那怎麼樣才能睡得更好？"),
            Turn(1, "固定時間上床，晚上少看手機，房間保持暗一點、涼一點。"),
            Turn(0, "聽起來不難。還有嗎？"),
            Turn(1, "總結一下：睡眠幫助記憶和專注，所以要好好保護它。謝謝大家收聽！"),
        ],
    ),
}
