"""CI check: the installed runtime environment can decode audio. No model is needed.

Run it with the environment's own Python after `setup_env.py env`. Installing alone passed while
PyAV 19 broke decoding in faster-whisper 1.2.1 on Python 3.12 and 3.13 (docs/design.md §10,
2026-12-16).
"""

import math
import struct
import tempfile
import wave
from pathlib import Path

from faster_whisper import decode_audio

RATE = 16000


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "tone.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            samples = (int(8000 * math.sin(2 * math.pi * 440 * i / RATE)) for i in range(RATE))
            out.writeframes(b"".join(struct.pack("<h", s) for s in samples))
        audio = decode_audio(str(path), sampling_rate=RATE)
    assert abs(len(audio) - RATE) <= RATE // 100, len(audio)
    print(f"ok: decoded {len(audio)} samples")


if __name__ == "__main__":
    main()
