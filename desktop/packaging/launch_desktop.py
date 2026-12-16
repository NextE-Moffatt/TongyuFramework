import os
from pathlib import Path

from tongyu_desktop.app import main


if __name__ == "__main__":
    configured_origin = Path(__file__).with_name("brain-url.txt")
    if configured_origin.is_file() and not os.environ.get("TONGYU_BRAIN_URL", "").strip():
        os.environ["TONGYU_BRAIN_URL"] = configured_origin.read_text(encoding="utf-8").strip()
    raise SystemExit(main())
