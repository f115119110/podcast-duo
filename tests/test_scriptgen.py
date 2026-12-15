import pytest

from podcast.article import ArticleError, get_source_text, looks_like_url
from podcast.scriptgen import ScriptError, parse_script
from podcast.tts import rate_text


def test_parse_clean_json():
    raw = '{"title": "T", "dialogue": [{"speaker": "A", "text": "Hi"}, {"speaker": "B", "text": "Hello"}]}'
    title, turns = parse_script(raw)
    assert title == "T"
    assert [(t.speaker, t.text) for t in turns] == [(0, "Hi"), (1, "Hello")]


def test_parse_json_in_code_fence_with_chatter():
    raw = 'Sure! Here it is:\n```json\n{"title": "T", "dialogue": [{"speaker": "A", "text": "Hi"}, {"speaker": "B", "text": "Yo"}]}\n```'
    _, turns = parse_script(raw)
    assert len(turns) == 2


def test_parse_strips_think_block_and_markdown():
    raw = '<think>hmm</think>{"dialogue": [{"speaker": "A", "text": "**Hi** see https://x.com now"}, {"speaker": "B", "text": "ok"}]}'
    _, turns = parse_script(raw)
    assert turns[0].text == "Hi see now"


def test_parse_plain_lines_fallback():
    raw = "A: Welcome!\n**Host B:** Thanks for having me.\nA: Let's start."
    _, turns = parse_script(raw)
    assert [t.speaker for t in turns] == [0, 1, 0]


def test_parse_garbage_raises():
    with pytest.raises(ScriptError):
        parse_script("I cannot help with that.")


class _FakeLLM:
    """Stands in for the OpenAI client: returns the given answers one by one."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.calls += 1
        content = self.answers.pop(0)
        message = type("M", (), {"content": content})
        return type("R", (), {"choices": [type("C", (), {"message": message})]})


def _cfg():
    from podcast.config import ServiceConfig

    return ServiceConfig("http://x", "key", "model")


def test_generate_script_retries_once_on_bad_answer(monkeypatch):
    from podcast import scriptgen

    good = '{"title": "T", "dialogue": [{"speaker": "A", "text": "Hi"}, {"speaker": "B", "text": "Yo"}]}'
    fake = _FakeLLM(["Sorry, no JSON here", good])
    monkeypatch.setattr(scriptgen, "OpenAI", lambda **kw: fake)
    title, turns = scriptgen.generate_script(_cfg(), "topic", "en", "short", "casual", "")
    assert fake.calls == 2 and title == "T" and len(turns) == 2


def test_generate_script_gives_up_after_two_bad_answers(monkeypatch):
    from podcast import scriptgen

    fake = _FakeLLM(["nope", "still nope"])
    monkeypatch.setattr(scriptgen, "OpenAI", lambda **kw: fake)
    with pytest.raises(ScriptError):
        scriptgen.generate_script(_cfg(), "topic", "en", "short", "casual", "")


def test_generate_script_without_key_explains_what_to_do():
    from podcast import scriptgen
    from podcast.config import ServiceConfig

    with pytest.raises(ScriptError, match=".env"):
        scriptgen.generate_script(ServiceConfig("", "", "m"), "topic", "en", "short", "casual", "")


def test_parse_speakers_written_as_real_names():
    # This is what a real LLM did once the prompt named the hosts.
    raw = '{"dialogue": [{"speaker": "Mia", "text": "Hi Leo"}, {"speaker": "Leo", "text": "Hi Mia"}, {"speaker": "mia", "text": "Ready?"}]}'
    _, turns = parse_script(raw, ("Mia", "Leo"))
    assert [t.speaker for t in turns] == [0, 1, 0]


def test_parse_name_lines_in_chinese():
    raw = "小晴: 大家好\n**阿哲：** 你好\n小晴: 開始吧"
    _, turns = parse_script(raw, ("小晴", "阿哲"))
    assert [t.speaker for t in turns] == [0, 1, 0]


def test_one_speaker_for_everything_becomes_taking_turns():
    raw = '{"dialogue": [' + ",".join('{"speaker": "Narrator", "text": "line %d"}' % i for i in range(6)) + "]}"
    _, turns = parse_script(raw, ("Mia", "Leo"))
    assert [t.speaker for t in turns] == [0, 1, 0, 1, 0, 1]


def test_prompt_gives_hosts_real_names():
    from podcast.scriptgen import build_messages

    system = build_messages("topic", "zh", "short", "casual", "")[0]["content"]
    assert "小晴" in system and "阿哲" in system
    for placeholder in ("{language}", "{turns}", "{style}", "{audience}", "{name_a}", "{name_b}"):
        assert placeholder not in system


def test_rate_text():
    assert rate_text(1.0) == "+0%"
    assert rate_text(1.2) == "+20%"
    assert rate_text(0.8) == "-20%"


def test_source_text():
    assert looks_like_url("https://example.com/a")
    assert not looks_like_url("how do vaccines work? https://example.com")
    assert get_source_text("how do vaccines work?") == ("how do vaccines work?", False)
    with pytest.raises(ArticleError):
        get_source_text("   ")
    with pytest.raises(ArticleError):
        get_source_text("http://127.0.0.1:8000/secret")
