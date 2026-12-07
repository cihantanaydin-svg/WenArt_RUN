"""``python -m wenart.synthetic fuzz ...`` (the seeded fuzz of the reading, ``wenart.synthetic.fuzz``) and
``python -m wenart.synthetic generate ...`` (the committed projects, ``wenart.synthetic.generate``)."""
from __future__ import annotations

import sys


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "fuzz":
        from wenart.synthetic import fuzz
        return int(fuzz.main(args[1:]) or 0)
    if args and args[0] == "generate":
        from wenart.synthetic import generate
        return int(generate.main(args[1:]) or 0)
    print("usage: python -m wenart.synthetic fuzz|generate [options]  (fuzz --help)")
    return 2


if __name__ == "__main__":
    sys.exit(main())
