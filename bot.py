"""
bot.py
------
Entry point for the Google Meet recorder bot.

Usage
-----
    python bot.py

You will be prompted for the Meet URL. The bot will:
  1. Open Chrome (using your existing Google login) and join the meeting.
  2. Start recording system audio via WASAPI loopback.
  3. Continuously poll the Meet page to detect who is speaking.
  4. When you press ENTER, it will stop, transcribe the audio with Whisper,
     align the transcript with the speaker timeline, and save both a JSON
     and a human-readable TXT file in the recordings/ folder.
"""

import asyncio
import sys
from colorama import init as colorama_init, Fore, Style

from meet_bot.meet_joiner import MeetJoiner
from meet_bot.audio import AudioRecorder

colorama_init(autoreset=True)


# ── helpers ─────────────────────────────────────────────────────────────────

def _banner(msg: str):
    print(Fore.CYAN + "\n" + "=" * 60)
    print(Fore.CYAN + f"  {msg}")
    print(Fore.CYAN + "=" * 60)


def _ok(msg: str):
    print(Fore.GREEN + f"[✓] {msg}")


def _info(msg: str):
    print(Fore.YELLOW + f"[i] {msg}")


def _err(msg: str):
    print(Fore.RED + f"[✗] {msg}")


def _wait_for_enter():
    """Block until the user presses ENTER. Used to signal 'stop recording'."""
    input()


# ── main coroutine ───────────────────────────────────────────────────────────

async def run_bot(meet_url: str):
    _banner("Google Meet Recorder Bot")

    # 1. Join the meeting ─────────────────────────────────────────────────────
    joiner = MeetJoiner(meet_url=meet_url)
    _info("Opening browser and joining the meeting …")
    await joiner.start()
    _ok("Joined the meeting.")

    # 2. Start audio recording ────────────────────────────────────────────────
    recorder = AudioRecorder(output_dir="recordings")
    recorder.start()
    _ok(f"Recording audio → {recorder.output_path}")

    # 3. Wait for user to press ENTER ─────────────────────────────────────────
    print()
    print(Fore.MAGENTA + "  ► Recording in progress.  Press  ENTER  to stop.")
    print()

    # Run the blocking input() in a thread so the async loop keeps running
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _wait_for_enter)

    # 4. Stop everything ──────────────────────────────────────────────────────
    _info("Stopping recording …")
    audio_path = recorder.stop()
    await joiner.stop()
    _ok("Recording stopped.")

    _banner("Done!")
    _ok(f"Audio: {audio_path}")


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    print()
    print(Fore.CYAN + "  Google Meet Recorder Bot")
    print(Fore.CYAN + "  ─────────────────────────────────────────────")
    print()

    meet_url = input("  Enter the Google Meet URL: ").strip()
    if not meet_url:
        _err("No URL provided. Exiting.")
        sys.exit(1)
    if not meet_url.startswith("http"):
        meet_url = "https://" + meet_url

    print()
    asyncio.run(run_bot(meet_url=meet_url))


if __name__ == "__main__":
    main()
