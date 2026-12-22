import sys

from .cli import main
from .builder import main as builder_main


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in {"build", "install", "test", "clean"}:
        sys.exit(builder_main())
    sys.exit(main())
