"""Exit codes and the one exception type the command line turns into an exit code.

Messages never contain the audio file's path or name: callers pass fixed text only.
"""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0
    INTERNAL = 1
    USAGE = 2
    NO_ENV = 3
    NO_MODEL = 4
    BAD_AUDIO = 5
    NO_DEVICE = 6


class TranscribeError(Exception):
    """A failure with a fixed, path-free message and the exit code it maps to."""

    def __init__(self, code: ExitCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
