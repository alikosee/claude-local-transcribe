"""Transcribe a local audio file offline: python transcribe.py AUDIO [options].

Run it with the Python of the environment that setup_env.py creates. Options and exit codes are
described in ../reference.md.
"""

import sys
from pathlib import Path

# Keep the plugin folder unchanged: no __pycache__ next to the scripts.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from local_transcribe.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
