# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | Yes |
| Earlier | No |

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub: open the repository's **Security** tab and
choose **Report a vulnerability**. Do not open a public issue for a security problem.

Never attach a real recording or transcript to a report. If an example is needed, use a
synthesized or public-domain clip.

## What this project promises

These are the properties a report would show to be broken:

1. **Audio stays local.** The audio is transcribed on your computer and is never uploaded; the
   transcription code makes no network calls. The transcript that Claude reads, and the command
   line with the file's path, become part of the Claude Code conversation like any other content
   Claude reads.
2. **Offline after setup.** Models load from a local folder; `HF_HUB_OFFLINE=1` and
   `HF_HUB_DISABLE_TELEMETRY=1` are set before faster-whisper is imported.
3. **No file names or paths in output.** Neither normal output nor error messages contain the
   audio file's path or name.
4. **Pinned supply chain.** The runtime environment is installed only from `requirements.lock`
   with `pip --require-hashes`, wheels only. Models are downloaded from fixed Hugging Face commits.
5. **Nothing without consent.** The setup script installs or downloads nothing without `--yes`,
   and the skill runs only when the user invokes it.

## Out of scope

- Vulnerabilities in faster-whisper, CTranslate2, PyAV, onnxruntime, huggingface_hub or other
  dependencies: please report them to those projects. A report that this project pins an affected
  version is welcome.
- The accuracy of a transcript.
