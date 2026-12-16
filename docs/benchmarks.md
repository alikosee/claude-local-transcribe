# Benchmarks

Measurements made with `tools/benchmark.py` on the development machine. Every number below comes
from these runs; nothing here is estimated. Each model runs in its own child process, so peak RAM
belongs to that model alone.

## 2026-12-16 — CPU, Turkish speech

### Conditions

| | |
|---|---|
| Machine | AMD Ryzen 7 7800X3D (8 cores, 16 logical CPUs), 31.1 GB RAM |
| OS | Windows 11 Pro (build 26300) |
| Software | Python 3.11.9, faster-whisper 1.2.1, CTranslate2 4.9.3 |
| Audio | One Turkish speech recording, MP3, 01:13, single speaker. A personal recording, so it is not in the repository. |
| Settings | `--device cpu`, compute type `int8`, `--language tr`, `beam_size=5`, `vad_filter=True`, `word_timestamps=True` |
| System load | CPU 7–15 % (5 samples of `Win32_Processor.LoadPercentage`) and 11.6 GB RAM free just before the runs |

### Results

| Model | Load | Transcribe | RTF | Peak RAM |
|---|---|---|---|---|
| small | 1.1 s | 13.3 s | 0.18 | 726 MB |
| turbo | 3.2 s | 17.2 s | 0.24 | 1,969 MB |
| large-v3 | 5.6 s | 46.6 s | 0.64 | 3,428 MB |

- **Load:** time to load the model from disk.
- **Transcribe:** time to transcribe the whole recording, after loading.
- **RTF:** real-time factor, transcribe time divided by audio length. Below 1 is faster than real time.
- **Peak RAM:** peak working set of the process that loaded the model and transcribed.

### Accuracy

No reference transcript exists for this recording, so no word error rate was computed. Read side
by side, small misheard several domain words; turbo and large-v3 got them right, and large-v3 also
wrote spoken numbers as digits. This is one recording and one
speaker, not a general accuracy result.

### Not measured

- GPU: CTranslate2 4.9.3 sees the RTX 5070 Ti, but transcription fails because `cublas64_12.dll`
  is missing (see the README, "GPU"). No GPU numbers exist.
- Other languages, longer recordings, other machines and other operating systems.

### Reproduce

```
.data\venv\Scripts\python.exe tools\benchmark.py <audio> --data-dir .data --models small turbo large-v3 --device cpu --language tr
```
