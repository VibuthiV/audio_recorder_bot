# Google Meet Recorder Bot

A Python bot that:
- Joins a Google Meet using your existing Chrome profile (no re-login needed)
- Records system audio via WASAPI loopback (Windows)
- Tracks **who is speaking** by polling the Meet DOM every 500 ms
- Transcribes everything offline with **OpenAI Whisper**
- Outputs a **timestamped transcript with speaker names** in JSON + TXT

---

## Requirements

| Requirement | Notes |
|---|---|
| Windows 10 / 11 | WASAPI loopback is Windows-only |
| Python 3.10+ | f-string union types (`str \| None`) |
| Google Chrome installed | The bot reuses your Chrome profile |
| ~2 GB disk (base model) | Whisper downloads model on first run |

---

## Setup (one-time)

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

> **PyTorch note** – if you have a GPU and want faster transcription, install
> the CUDA build of PyTorch first:
> ```powershell
> pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
> ```

### 3. Install Playwright's Chromium driver

```powershell
playwright install chromium
```

> The bot uses your **real Chrome** (`channel="chrome"`) with your existing
> Google login.  The Playwright install just puts the driver binaries in place.

### 4. (Optional) Verify your Chrome profile path

The bot auto-detects:
```
%LOCALAPPDATA%\Google\Chrome\User Data
```
If Chrome is in a non-standard location, open `meet_bot/meet_joiner.py` and
add your path to `CHROME_USER_DATA_CANDIDATES`.

---

## Usage

```powershell
python bot.py
```

You will be prompted for:
1. **Google Meet URL** – paste the full `https://meet.google.com/xxx-xxxx-xxx` link
2. **Whisper model** – `base` is recommended (downloads ~140 MB on first run)
3. **Language** – leave blank for auto-detect, or enter `en`, `hi`, `ta`, etc.

The bot will open Chrome, join the meeting, and start recording.  
Press **ENTER** in the terminal when you want to stop.

After stopping, Whisper transcribes the audio.  Results are saved in `recordings/`:

```
recordings/
  meeting_20260219_143000.wav               ← raw audio
  meeting_20260219_143000_transcript.json   ← structured JSON
  meeting_20260219_143000_transcript.txt    ← human-readable
```

---

## Output formats

### TXT (human-readable)
```
============================================================
MEETING TRANSCRIPT
============================================================

[00:00] Alice:
  Hey everyone, let's get started.

[00:08] Bob:
  Sure, I'll share my screen.

...

SPEAKER TIMELINE
============================================================
  00:00 → 00:07  |  Alice
  00:08 → 01:23  |  Bob
```

### JSON (machine-readable)
```json
{
  "speaker_timeline": [
    { "speaker": "Alice", "start": 0.0, "end": 7.4 },
    { "speaker": "Bob",   "start": 7.4, "end": 83.1 }
  ],
  "transcript": [
    { "start": 0.0, "end": 7.4, "speaker": "Alice",
      "text": "Hey everyone, let's get started." },
    ...
  ]
}
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| All speakers show "Unknown" | Google Meet updated its DOM. Open the browser console during a meeting and inspect which element gets a CSS class/attribute when someone speaks, then update `_DETECT_SPEAKER_JS` in `meet_bot/speaker_tracker.py`. |
| "Failed to open audio stream" | Make sure no other app is using exclusive WASAPI mode. Restart the audio service: `net stop audiosrv & net start audiosrv` |
| Bot joins but is stuck on lobby | If you're the host, admit the bot from the "People" panel. |
| Chrome asks for login | Your Chrome profile path may differ. Check the path in `meet_joiner.py`. |
| Whisper is slow | Use `tiny` or `small` model, or install CUDA PyTorch for GPU acceleration. |

---

## Project structure

```
bot.py                      ← entry point
meet_bot/
  __init__.py
  meet_joiner.py            ← Playwright browser automation
  audio.py                  ← WASAPI loopback audio recorder
  speaker_tracker.py        ← DOM-based speaker detection
  transcriber.py            ← Whisper transcription + alignment
recordings/                 ← auto-created; all output files land here
requirements.txt
README.md
```

---

## Privacy & ethics

- The bot records audio that **you** are a participant of.  
- Always inform all participants before recording. Many jurisdictions legally require consent.
- No audio or transcript data leaves your machine — everything runs locally.
