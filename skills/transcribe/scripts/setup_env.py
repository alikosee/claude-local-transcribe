"""Set up local-transcribe: python setup_env.py {env,model,check} --data-dir DIR [--yes].

Nothing is installed or downloaded without --yes. See ../reference.md.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from local_transcribe.install import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
