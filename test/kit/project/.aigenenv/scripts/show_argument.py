"""Print the argument and the Python that runs this script. Test helper."""

import sys


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    argument = sys.argv[1] if len(sys.argv) > 1 else ""
    if not argument:
        print("ERROR: no argument")
        return 2
    version = ".".join(str(part) for part in sys.version_info[:3])
    print(f"OK {argument} python={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
