# Podcast Duo: Turn Any Article Into a Two-Host Podcast

> A voice app that turns an article, a web link, or a topic you say out loud into a short two-host podcast, for students who would rather listen than read.

## Demo Video

[![Watch the demo video (3 min 3 s)](https://img.youtube.com/vi/uAWqc2d1EOg/hqdefault.jpg)](https://www.youtube.com/watch?v=uAWqc2d1EOg)

The video shows the app making one English and one Chinese episode with its real sound, then explains the method and the architecture. The narration is in simple English with a synthetic male voice, and the subtitles are in Chinese. (Link: <https://youtu.be/uAWqc2d1EOg>)

## Screenshots

| Main screen | A finished episode | Chinese episode |
|---|---|---|
| ![main screen](images/screen1.png) | ![episode](images/screen2.png) | ![chinese](images/screen3.png) |

## 1. The Problem and Who It Is For

| | |
|---|---|
| The situation | A student has a long article, a news page or a set of notes to read, but is on the bus, walking, or too tired to read a screen. |
| Who uses it | University students (and anyone who prefers listening), in Chinese or English. |
| The problem today | Reading long text takes effort. Text-to-speech readers just read every word in one flat voice, which is boring and hard to follow. |
| My goal | Turn a page of text into a lively 1 to 3 minute conversation in under one minute, so the main ideas are easy to remember. |
| Its strengths | Two distinct voices that talk to each other, a style for the listener (casual chat, beginner explainer or news briefing), speech input for the topic, and it works in Chinese and English. |

## 2. What It Does

- Takes an **article text, a web link, or a topic** (typed or spoken).
- Uses an LLM to write a **two-host dialogue** in short spoken sentences, in Traditional Chinese or English, in the style and length you choose.
- Reads it with **two different voices** and joins everything into one MP3 you can play or download.
- Shows the **transcript** and lets you download the script as a text file.

## 3. How It Works

### System architecture

![System architecture](images/architecture.png)

1. **Input**: the user pastes text, a link or a topic. A link is downloaded and its main text is extracted (`trafilatura`); a spoken topic goes through speech recognition (ASR) first.
2. **Script writer**: an LLM (OpenAI-compatible API) gets the text plus the chosen language, length, style and audience, and returns a JSON dialogue between Host A and Host B. The program cleans the answer (markdown, links, `<think>` blocks) and retries once if it is not valid.
3. **Voices**: before each episode the app tests the voices of both hosts with a very short line and picks the first one that works (every host has a backup voice). Each line is then turned into speech with `edge-tts`, four lines at a time, and all lines are joined into one MP3.
4. **Screen**: a Gradio page shows the audio player, the transcript and the script download.

### Technologies and frameworks

| | What I used |
|---|---|
| Language | Python 3 |
| Speech models and APIs | edge-tts (text to speech, no key); School iAI `Asr` or Groq Whisper (speech to text) |
| LLM, agent or RAG | School iAI `Furen-large` or any OpenAI-compatible LLM (for example Groq), called with the `openai` library |
| User interface | Gradio |
| Other libraries and tools | trafilatura (article extraction), OpenCC (simplified to traditional Chinese), pytest |
| Where it runs | My laptop (no GPU needed) |

### The hardest part

The hardest part was getting a reliable script and a steady voice from services that sometimes misbehave. The LLM does not always answer in the same format (JSON inside code fences, extra `<think>` text, or plain `A: ...` lines). In my first real tests the hosts even said "I am Host A" aloud, and after I gave them real names, the model wrote the names in the `speaker` field, so one voice read every line. Now the prompt names the hosts and forbids saying A or B, and the parser accepts all these formats and makes the hosts take turns if it still cannot tell them apart. A single edge-tts voice can also be down (`zh-TW-YunJheNeural` failed in my tests and one Chinese episode waited about 100 seconds), so the app now tests the voices first and uses the first one that works.

## 4. Results

I ran one final test with the real LLM (School iAI `Furen-large`) and the real voices: 15 episodes on 10 different topics (5 in English, 5 in Chinese; the first 2 topics of each language were also made in the "medium" length) and 1 web link (the English Wikipedia page "Podcast"). It is a small test on one laptop and one home network, so treat the times as typical, not exact.

| Test | Episodes | Time to finish (median / longest) | Of which LLM script | Audio length (median) | Dialogue lines |
|---|---|---|---|---|---|
| English, short | 5 | 16.8 s / 17.7 s | 12.5 s | 76 s | 10 |
| English, medium | 2 | 20.5 s / 26.0 s | 12.2 s | 165 s | 22 and 28 |
| Chinese, short | 5 | 19.6 s / 23.5 s | 13.0 s | 65 s | 10 (one had 19) |
| Chinese, medium | 2 | 64.1 s / 73.6 s | 49.8 s | 145 s | 28 and 28 |
| English web link, short | 1 | 18.6 s (0.9 s to read the page) | 13.5 s | 90 s | 10 |

- **What works well**: all 15 episodes were made without an error. In all 15 the two hosts both spoke and nobody said "Host A" or "Host B" aloud. In 14 of 15 the hosts took turns on every line; in the other one (a Chinese short episode) one host spoke twice in a row, which still sounds natural. The script reader is also covered by 14 automatic tests (`pytest`). I also tested the speech-input button by hand with the real microphone of my laptop: it recorded my voice, turned it into the topic text, and the episode was then made as usual. The demo video does not show this part.
- **Speed**: a short episode takes about 11 to 24 seconds from pressing the button to the finished MP3, and most of that is the LLM writing the script (8 to 15 seconds); the voices need about 4 seconds in English and 5 to 14 seconds in Chinese. A Chinese medium episode is much slower (about one minute), because the school LLM took 41 to 59 seconds to write 28 lines.
- **What does not work yet, and why**:
  - The length setting is only a guide: a "short" episode should have 10 lines but one Chinese test got 19, and "medium" gave 22 to 28 lines (audio from 2 min 10 s to 3 min 20 s).
  - The voices are synthetic and have no pauses or laughter.
  - Web pages that need a login or are drawn by JavaScript cannot be read.
  - With only a topic, the LLM may state something wrong, so the prompt tells it to use well-known facts only. I did not check the facts in the 15 test episodes one by one.
  - The speech-input button was tried only by me, on one laptop microphone, with a few short sentences. I did not measure how accurate the speech recognition is.
- **What I would add next**: background music, a third guest voice, saving past episodes, PDF upload.

## 5. How to Run It

1. Install the packages: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and put your own keys in it. **Never upload `.env`.**
3. Run: `python app.py`, then open `http://127.0.0.1:7860`.

Notes:
- Tested on Windows 11 with Python 3.14, Gradio 6, and a normal laptop (no GPU). It needs an internet connection.
- Tick **"Use the sample script"** to try the voices without any API key (needs internet for edge-tts).
- The microphone button needs a browser that allows microphone access, and an ASR key.
- Run the tests with `pytest`.

## 6. AI Tools Used

- **Claude Code**: helped plan the structure, write and test the code, write this README, make the architecture diagram (an HTML page saved as an image), and edit the demo video (screen recording with Playwright, mixing and subtitles with ffmpeg). It also translated the English narration into the Chinese subtitles.
- **edge-tts**: the voices of the two podcast hosts and the narration of the demo video (all synthetic).

## 7. References and Credits

- **Documentation**: [Gradio](https://www.gradio.app/docs), [OpenAI Python library](https://github.com/openai/openai-python), [edge-tts](https://github.com/rany2/edge-tts), [trafilatura](https://trafilatura.readthedocs.io/), [OpenCC (Python port)](https://github.com/yichen0831/opencc-python)
- **Models and services**: School iAI (NKUST) `Furen-large` and `Asr`; Microsoft Edge online voices through edge-tts; optional Groq
- **Data**: none. The sample script was written for this project.
- **Voices**: all voices are **synthetic** (Microsoft Edge neural voices through edge-tts): the hosts (Chinese `zh-TW-HsiaoChenNeural` and `zh-TW-YunJheNeural` or its backup `zh-CN-YunxiNeural`; English `en-US-JennyNeural` and `en-US-GuyNeural`) and the video narrator (`en-GB-RyanNeural`). No real person's voice is recorded or cloned, and the demo video contains no real human voice.
- **Images and icons**: the screenshots are from my own app, and the architecture diagram and the closing slides of the video were made by me with Claude Code. I used no outside images or icons.
- **Code from others**: course lecture notebooks (TTS and Whisper ASR) and the teacher's project guide
