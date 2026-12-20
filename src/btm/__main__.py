"""Allow running the CLI via `python -m btm`."""

import sys

from btm.cli import main

if __name__ == "__main__":
    sys.exit(main())
