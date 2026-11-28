"""Optional local neural speech for the BOX-3 speaker."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


VOICE_DIR = Path(__file__).resolve().parents[1] / ".build" / "empath" / "voice"
VOICE_PYTHON = VOICE_DIR / "venv" / "bin" / "python"
MODEL = VOICE_DIR / "kokoro-v1.0.int8.onnx"
VOICES = VOICE_DIR / "voices-v1.0.bin"
SPEAKER_RATE = 16000
MAX_PCM_BYTES = 10 * SPEAKER_RATE * 2
DEFAULT_VOICE = "af_heart"
CONTINENTAL_VOICE = "ff_siwis"
VOICE_PRESETS = (DEFAULT_VOICE, "bf_emma", CONTINENTAL_VOICE)


def synthesize_natural_pcm(text: str, *, voice=None) -> bytes | None:
    """Return 16 kHz PCM, or let the caller use the system voice."""
    if not all(path.is_file() for path in (VOICE_PYTHON, MODEL, VOICES)):
        return None
    if not isinstance(text, str):
        return None
    words = " ".join(text.split())
    if not 0 < len(words) <= 500:
        return None
    try:
        settings = {**os.environ, "EMPATH_KOKORO_VOICE": voice} if voice else None
        result = subprocess.run(
            [str(VOICE_PYTHON), "-I", str(Path(__file__).resolve())], input=words.encode("utf-8"),
            env=settings,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    pcm = result.stdout
    return pcm if 0 < len(pcm) <= MAX_PCM_BYTES and len(pcm) % 2 == 0 else None


def _generate(text):
    import numpy as np
    from kokoro_onnx import Kokoro

    voice = os.getenv("EMPATH_KOKORO_VOICE", DEFAULT_VOICE)
    kokoro = Kokoro(str(MODEL), str(VOICES))
    if voice not in kokoro.get_voices() or (voice[:1] not in ("a", "b") and voice != CONTINENTAL_VOICE):
        voice = DEFAULT_VOICE
    language = "en-gb" if voice.startswith("b") or voice == CONTINENTAL_VOICE else "en-us"
    samples, rate = kokoro.create(text, voice=voice, speed=0.98, lang=language)
    if rate != 24000 or samples.ndim != 1 or not samples.size or not np.isfinite(samples).all():
        return b""

    # Convert 24 kHz to 16 kHz via 48 kHz, filtering before decimation so
    # the speaker doesn't reproduce frequencies aliased from above 8 kHz.
    upsampled = np.zeros(samples.size * 2, dtype=np.float32)
    upsampled[::2] = samples
    cutoff = 7400 / 48000
    taps = np.sinc(2 * cutoff * np.arange(-31, 32)) * np.hamming(63)
    filtered = np.convolve(upsampled, taps * (2 / taps.sum()), mode="same")[::3]
    peak = float(np.max(np.abs(filtered)))
    if peak < 1e-5:
        return b""
    filtered *= min(1, 0.75 / peak)
    pcm = np.rint(filtered * 32767).astype("<i2").tobytes()
    if len(pcm) >= MAX_PCM_BYTES - 2 * 1280:
        return b""
    # Allow the speaker amplifier to wake up before the first syllable.
    return bytes(1280) + pcm + bytes(1280)


if __name__ == "__main__":
    words = " ".join(sys.stdin.read(2001).split())
    if 0 < len(words) <= 500:
        sys.stdout.buffer.write(_generate(words))
