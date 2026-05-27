import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    bundled = Path(sys._MEIPASS) / "ms-playwright"
    if bundled.exists():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(bundled))

from screenshot_webpage.main import main

if __name__ == "__main__":
    sys.exit(main())
