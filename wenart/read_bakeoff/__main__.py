"""``python -m wenart.read_bakeoff build|run|summary|review|grade|export|import`` (see ``wenart.read_bakeoff.cli``)."""
from __future__ import annotations

import sys

from wenart.read_bakeoff.cli import main

if __name__ == "__main__":
    sys.exit(main())
