import sys
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY))

from bureaucrat.builder import main


if __name__ == "__main__":
    raise SystemExit(main())
