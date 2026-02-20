"""
audio.py
--------
Records system audio on Windows using WASAPI loopback via pyaudiowpatch.
This captures everything playing through your speakers (i.e., the Meet audio).
"""

import threading
import wave
import time
from pathlib import Path
from datetime import datetime

try:
    import pyaudiowpatch as pyaudio
    WASAPI_AVAILABLE = True
except ImportError:
    import pyaudio
    WASAPI_AVAILABLE = False
    print("[AudioRecorder] WARNING: pyaudiowpatch not found, falling back to regular pyaudio "
          "(loopback recording may not work without a virtual audio cable).")


CHUNK = 1024
OUTPUT_DIR = Path("recordings")


class AudioRecorder:
    """
    Records system audio (WASAPI loopback on Windows) to a WAV file.
    Call start() to begin and stop() to end. The WAV path is available
    after stop() via self.output_path.
    """

    def __init__(self, output_dir: str = "recordings"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.output_path = self.output_dir / f"meeting_{timestamp}.wav"

        self._pa: pyaudio.PyAudio = None
        self._stream = None
        self._wav_file = None
        self._thread: threading.Thread = None
        self._stop_event = threading.Event()
        self._recording = False
        self._device_index = None
        self._channels = 2
        self._rate = 44100

    def _find_loopback_device(self) -> tuple[int, int, int]:
        """
        Find the WASAPI loopback device for the default speakers.
        pyaudiowpatch provides get_loopback_device_info_generator() which
        yields virtual input devices that capture system audio output.
        Returns (index, channels, rate).
        """
        if not WASAPI_AVAILABLE:
            return None, 2, 44100

        self._pa = pyaudio.PyAudio()
        try:
            wasapi_info = self._pa.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_out_idx = wasapi_info["defaultOutputDevice"]
            default_speakers = self._pa.get_device_info_by_index(default_out_idx)
            default_name = default_speakers["name"]

            # Use the loopback generator — these are the "[Loopback]" input devices
            for loopback in self._pa.get_loopback_device_info_generator():
                if default_name in loopback["name"]:
                    idx = loopback["index"]
                    channels = min(int(loopback["maxInputChannels"]), 2)
                    rate = int(loopback["defaultSampleRate"])
                    print(f"[AudioRecorder] Loopback device: {loopback['name']}")
                    return idx, channels, rate

            # Fallback: just take the first available loopback device
            for loopback in self._pa.get_loopback_device_info_generator():
                idx = loopback["index"]
                channels = min(int(loopback["maxInputChannels"]), 2)
                rate = int(loopback["defaultSampleRate"])
                print(f"[AudioRecorder] Using first available loopback: {loopback['name']}")
                return idx, channels, rate

        except Exception as e:
            print(f"[AudioRecorder] Could not find WASAPI loopback device: {e}")

        return None, 2, 44100

    def start(self):
        """Begin recording audio in a background thread."""
        if self._recording:
            return

        device_index, channels, rate = self._find_loopback_device()
        self._device_index = device_index
        self._channels = channels
        self._rate = rate

        if self._pa is None:
            self._pa = pyaudio.PyAudio()

        self._stop_event.clear()
        self._recording = True

        self._thread = threading.Thread(target=self._record_loop, daemon=True)
        self._thread.start()
        print(f"[AudioRecorder] Recording started → {self.output_path}")

    def _record_loop(self):
        stream_kwargs = dict(
            format=pyaudio.paInt16,
            channels=self._channels,
            rate=self._rate,
            frames_per_buffer=CHUNK,
            input=True,
        )

        if WASAPI_AVAILABLE and self._device_index is not None:
            stream_kwargs["input_device_index"] = self._device_index
            # NOTE: do NOT pass as_loopback=True — newer pyaudiowpatch removed
            # that kwarg. The loopback device from get_loopback_device_info_generator
            # is already a virtual input device; just open it normally.

        try:
            self._stream = self._pa.open(**stream_kwargs)
        except Exception as e:
            print(f"[AudioRecorder] Failed to open audio stream: {e}")
            self._recording = False
            return

        self._wav_file = wave.open(str(self.output_path), "wb")
        self._wav_file.setnchannels(self._channels)
        self._wav_file.setsampwidth(self._pa.get_sample_size(pyaudio.paInt16))
        self._wav_file.setframerate(self._rate)

        print("[AudioRecorder] Capture loop running…")
        while not self._stop_event.is_set():
            try:
                data = self._stream.read(CHUNK, exception_on_overflow=False)
                self._wav_file.writeframes(data)
            except Exception:
                break

        self._stream.stop_stream()
        self._stream.close()
        self._wav_file.close()
        self._pa.terminate()
        print(f"[AudioRecorder] Recording saved: {self.output_path}")

    def stop(self) -> Path:
        """Stop recording and return the path to the saved WAV file."""
        if not self._recording:
            return self.output_path
        self._stop_event.set()
        self._thread.join(timeout=5)
        self._recording = False
        return self.output_path

    @property
    def is_recording(self) -> bool:
        return self._recording
