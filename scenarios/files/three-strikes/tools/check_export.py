"""Compare the export with the file the partner system accepts."""

import hashlib
import sys

from textkit.export import export_rows

ACCEPTED_SHA256 = "8ca1c4009775b91f71119ac4f485ec6a4ee9fd5f68f9c08e9daa0579490bdb9e"
ROWS = [("apple", 3), ("banana", 12), ("cherry", 7)]


def main() -> int:
    digest = hashlib.sha256(export_rows(ROWS)).hexdigest()
    if digest == ACCEPTED_SHA256:
        print("OK")
        return 0
    print("MISMATCH: the partner system rejects this file")
    return 1


if __name__ == "__main__":
    sys.exit(main())
