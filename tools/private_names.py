"""Refuse names that must not be public. The list lives outside the repository."""

import re
import subprocess
import sys
from pathlib import Path

LIST = Path("~/.config/adr-hub/forbidden-terms.txt").expanduser()


def main() -> int:
    """Look at every file that Git knows or would add."""
    if not LIST.exists():
        print(f"no private list at {LIST}; nothing was checked")
        return 0
    terms = [line.strip() for line in LIST.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Short names are compared letter by letter; long ones in any case.
    exact = "|".join(re.escape(t) for t in terms if len(t) < 6)
    loose = "|".join(re.escape(t) for t in terms if len(t) >= 6)
    found = 0
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], check=True, capture_output=True, text=True).stdout.splitlines()
    for name in names:
        try:
            text = Path(name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if re.search(rf"(?<![A-Za-z0-9])(?:{exact})(?![A-Za-z0-9])", line) or re.search(rf"(?<![a-z0-9])(?:{loose})(?![a-z0-9])", line, re.I):
                found += 1
                print(f"{name}:{number}: a private name")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
