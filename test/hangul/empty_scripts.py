"""Prints the scripts Hangul puts into an empty document, with their SHA-256. Reads one file and changes nothing.

    uv run --no-project --python 3.13 test/hangul/empty_scripts.py <an empty document saved by Hangul as HWPX>
"""

import hashlib
import sys
import zipfile


def main(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        for name in (n for n in z.namelist() if n.startswith("Scripts/")):
            data = z.read(name)
            text = data.decode("utf-16-le" if b"\0" in data else "utf-8", errors="replace").lstrip("\ufeff")
            print(f"{name} {hashlib.sha256(data).hexdigest()}\n{text}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1]))
