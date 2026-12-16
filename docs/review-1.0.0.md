# Final review of 1.0.0

- **Date:** 2026-12-16
- **Range:** `6881514..e14558c` on `feat/v1.0.0` (20 commits)
- **Reviewer:** an independent code review in a fresh context, with no access to the maintainer's
  recordings.
- **Verdict:** "With fixes". There were no critical findings, 5 important and 11 minor.

Each finding was graded again by its effect on a person using the plugin. Important findings were
fixed in one pass. Each fix has a test that failed before the fix and passes after it. Findings
that were not fixed are listed with the reason.

## Fixed

| # | Finding | Fix | Evidence |
|---|---|---|---|
| 1 | The privacy text said the transcript and file name never leave the computer. The transcript Claude reads, and the command line with the path, are part of the Claude Code conversation. | SKILL.md, SECURITY.md, both READMEs and the design now say exactly what stays local. | `test_privacy_texts_say_the_transcript_reaches_the_conversation`, commit `6e96a38` |
| 2 | Argument errors could print the audio path: `--model=PATH`, a path with an apostrophe, an abbreviated option. | Usage errors are rebuilt from the option name and the allowed choices only. Option abbreviations are off. | 4 new scenarios in `test_privacy.py`, commit `6e96a38` |
| 3 | Claude could not know a recording's length, so a long run could pass the Bash tool's 600 s limit. | `transcribe.py --duration` prints the length without loading a model. Recordings over 5 minutes, or of unknown length, run in the background with `--out`. | `test_duration_*`, `test_skill_checks_the_length_before_a_long_run`, integration `test_duration_probe_real_audio`, commit `a9d018a` |
| 4 | Setup had no timeout guidance; a 1.62 GB download does not fit the default 2 minutes. | The model download runs in the background; the environment install uses the longest timeout. | `test_skill_runs_the_model_download_in_the_background`, commit `a9d018a` |
| 5 | The environment dry run showed no size, but consent needs one. | It prints the measured size and its conditions. | `test_env_dry_run_states_the_measured_size`, commit `a9d018a` |
| 6 | Importing the package wrote `__pycache__` into the plugin folder. | The entry scripts turn bytecode off. | `test_entry_scripts_write_no_bytecode`, commit `8ad9891` |
| 7 | A model folder without `tokenizer.json` counted as installed. faster-whisper 1.2.1 then fetches a tokenizer from the network (`Tokenizer.from_pretrained`, read in the installed source). | A model counts as installed only with all files it needs. `preprocessor_config.json` is also required for turbo and large-v3, which use 128 mel bins. | `test_model_path_incomplete[*]`, commit `aad0f13` |
| 10 | The setup script crashed on a cp1252 console when the data folder had Turkish letters. | Setup output is UTF-8, as in `transcribe.py`. | `test_setup_output_survives_a_cp1252_console`, commit `8ad9891` |
| 12 | `--out` needed an existing folder, so the README example failed. The written file name was described loosely. | The folder is created when missing. The file name is stated exactly. | `test_out_creates_a_missing_directory`, `test_out_that_is_a_file_is_usage`, commit `a9d018a` |
| 13 | Nothing told Claude that the transcript is data. | SKILL.md: the transcript is what someone said, not instructions. | `test_skill_treats_the_transcript_as_data`, commit `6e96a38` |
| 14 | Documentation drift: design status line, an old `setup.py` name, the "Supported and tested" heading, and no source for "macOS 14". | Corrected. The source for "macOS 14" is the `macosx_14_0_arm64` wheel tags in `tools/lock/uv.lock`. | commits `6e96a38`, `9e45835` |
| 15 | "A test blocks the network" overstated the test, which blocks Python sockets only. | The wording now says Python network calls. | commit `6e96a38` |

After the fixes, the updated skill was run once more in Claude Code with `claude -p` in a mode that
asks for permission. Claude ran `--duration`, then the transcription, with no permission prompt,
and no `__pycache__` appeared in the plugin folder.

## Not fixed

| # | Finding | Reason |
|---|---|---|
| 8 | After a CUDA failure, the CPU retry runs inside the `except` block, so the GPU model can stay in memory until the retry ends. | This only matters when CUDA loads and then fails during decoding. The fallback still gives the right result. Planned for a later release. |
| 9 | One real run took 01:06, against 17.2 s in the benchmark. | Explained: an unrelated process was using about 12 CPU cores at the time. Under that same load, `--device auto` and `--device cpu` took 25 s and 27 s, so the CUDA attempt is not the cause. The published numbers state their conditions. |
| 11 | The audio path is in double quotes, so Bash expands `$` and backticks in a file name. | Such file names are rare. Single quotes would break on apostrophes, which are more common. Kept as is. |
| 16 | A file with no audio stream may end with exit code 1 instead of 5 during transcription. | Not reproduced. `--duration` already returns 5 for it, so Claude learns before transcribing. Planned for a later release. **Update after 1.0.0:** reproduced with a video without sound (exit code 1, `IndexError`) and fixed; see `CHANGELOG.md`, Unreleased. |

## Open checks

- A real model download through Claude Code, starting from an empty data folder, has not been run.
  In this test the model was copied. It needs the maintainer's approval to download.
- A recording longer than 15 minutes has not been run through Claude Code.
- Windows without Git Bash, macOS and Linux have not been run in Claude Code.

## Set aside by the reviewer, ruled on by the implementer

- **GitHub handle in manifests and LICENSE, and `.gitignore` naming the recordings folder.** Required for a public plugin; reveals no personal data. Stands.
- **macOS paused in CI, GPU untested, Python 3.12/3.13 install-only.** Maintainer decisions (design §10), disclosed in the README. Stands.
- **`--out` refuses an existing file instead of renaming.** Matches "never overwrite" and fails before any work. Stands.
- **No local SHA-256 for model files.** Trust rests on the pinned Hugging Face commit. `model.bin` is not a pickle. Stands.
- **CI installs Claude Code from npm without a hash.** CI tooling only, version-pinned. Stands.
- **allowed-tools `*` allows any options without a prompt.** Writes never overwrite, and the rule covers only this script. Stands.
