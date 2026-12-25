# /// script
# requires-python = ">=3.12"
# ///
"""Finds what must not be in the repository: personal data, settings that run by themselves, unrecorded libraries.

    uv run .aigenenv/scripts/check_repo.py

Reads every file git tracks or would add. Offline. A value it finds is never printed.
Test values that cannot be real pass: a resident number with month 00 (990000-1234567), a mobile number that starts
010-0000, a card number whose last digit is wrong. Other synthetic data is allowed one file at a time in .aigenenv/allowed-data.txt: <path>, a tab, the reason.
"""

import datetime
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

DATA_FILES = (".csv", ".tsv", ".txt", ".log", ".xlsx")
ALLOWED = ".aigenenv/allowed-data.txt"
LARGEST_SHEET = 100_000_000  # bytes, unpacked

RESIDENT = re.compile(r"(?<![\d-])(\d{6})([- ]?)([1-8]\d{6})(?![\d-])")
CARD = re.compile(r"(?<![\d.-])(?:[3-69]\d{3}([- ]?)\d{4}\1\d{4}\1\d{4}|3[47]\d{2}([- ]?)\d{6}\2\d{5})(?![\d-])")
MOBILE = re.compile(r"(?<![\d.-])01[016789]([- .]?)\d{3,4}\1\d{4}(?![\d-])")
FAKE_MOBILE = re.compile(r"010[- .]?0000")

RUNNERS = {"npx": (), "uvx": (), "bunx": (), "pnpx": (), "pnpm": ("dlx", "exec"), "npm": ("exec", "x"), "uv": ("tool", "run")}
EXACT_VERSION = re.compile(r".+(@|==)\d+\.\d+(\.\d+)?[\w.+-]*$")


class CheckError(Exception):
    """The check could not be made."""


def is_resident_number(birth: str, separator: str, rest: str) -> bool:
    """A Korean resident or foreigner registration number.

    Numbers given out since October 2020 have no check digit, so one written with a hyphen counts without it.
    """
    century = {"1": 1900, "2": 1900, "5": 1900, "6": 1900}.get(rest[0], 2000)
    try:
        datetime.date(century + int(birth[:2]), int(birth[2:4]), int(birth[4:]))
    except ValueError:
        return False
    if separator == "-":
        return True
    digits = [int(digit) for digit in birth + rest]
    total = sum(digit * weight for digit, weight in zip(digits, (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5), strict=False))
    check = (11 - total % 11) % 10
    return digits[12] == check or (rest[0] in "5678" and digits[12] == (check + 2) % 10)


def is_card_number(text: str) -> bool:
    digits = [int(digit) for digit in text if digit.isdigit()]
    if len(set(digits)) == 1:
        return False
    doubled = [sum(divmod(digit * 2, 10)) for digit in digits[-2::-2]]
    return (sum(digits[-1::-2]) + sum(doubled)) % 10 == 0


def personal_data(text: str) -> set[str]:
    found = set()
    if any(is_resident_number(*match.groups()) for match in RESIDENT.finditer(text)):
        found.add("resident registration number")
    if any(is_card_number(match.group()) for match in CARD.finditer(text)):
        found.add("card number")
    if any(not FAKE_MOBILE.match(match.group()) for match in MOBILE.finditer(text)):
        found.add("mobile phone number")
    return found


def as_text(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16", errors="replace")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp949", errors="replace")


def lines_of(file: Path) -> Iterator[tuple[str, str]]:
    """Where, and what is there. An .xlsx is a zip of XML; the shared texts and each sheet are read."""
    if file.suffix.lower() != ".xlsx":
        for number, line in enumerate(as_text(file.read_bytes()).splitlines(), 1):
            yield f"line {number}", line
        return
    try:
        with zipfile.ZipFile(file) as book:
            for part in book.infolist():
                if part.filename == "xl/sharedStrings.xml" or re.match(r"xl/(worksheets|comments).*\.xml$", part.filename):
                    if part.file_size > LARGEST_SHEET:
                        raise CheckError(f"{file}: too large to read, {part.filename}")
                    values = re.findall(r"<(?:\w+:)?(?:si|v|is|text)\b[^>]*>(.*?)</(?:\w+:)?(?:si|v|is|text)>", as_text(book.read(part)), re.DOTALL)
                    for value in values:
                        yield part.filename.removeprefix("xl/").removesuffix(".xml"), re.sub(r"<[^>]+>", "", value)
    except zipfile.BadZipFile as error:
        raise CheckError(f"{file}: not a readable .xlsx") from error


def data_problems(repo: Path, names: list[str], allowed: set[str]) -> Iterator[str]:
    for name in names:
        if not name.lower().endswith(DATA_FILES) or name in allowed or name == ALLOWED:
            continue
        found: dict[str, list[str]] = {}
        for place, text in lines_of(repo / name):
            for kind in personal_data(text):
                if place not in found.setdefault(kind, []):
                    found[kind].append(place)
        for kind, places in sorted(found.items()):
            more = f" and {len(places) - 3} more" if len(places) > 3 else ""
            yield f"{name}: {kind}, {', '.join(places[:3])}{more}"


def servers(value: object) -> Iterator[list[str]]:
    """Every command line in a settings file that starts another program."""
    if isinstance(value, dict):
        command = value.get("command")
        if isinstance(command, str):
            arguments = value.get("args")
            yield [*command.split(), *(str(argument) for argument in arguments if isinstance(arguments, list))] if arguments else command.split()
        elif isinstance(command, list):
            yield [str(part) for part in command]
        for inner in value.values():
            yield from servers(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from servers(inner)


def unpinned_package(words: list[str]) -> str:
    """The package a command line would download at whatever version is newest, or nothing."""
    if words and re.search(r"(^|[\\/])cmd(\.exe)?$", words[0], re.IGNORECASE):
        words = [word for word in words[1:] if not word.startswith("/")]
    if not words:
        return ""
    runner = re.split(r"[\\/]", words[0])[-1].lower().removesuffix(".cmd").removesuffix(".exe")
    if runner not in RUNNERS:
        return ""
    rest = words[1:]
    if RUNNERS[runner]:
        if not rest or rest[0] not in RUNNERS[runner]:
            return ""
        rest = rest[2:] if rest[:2] == ["tool", "run"] else rest[1:]
        if runner == "uv" and words[1] == "run":
            return ""  # the project's own environment, locked by uv.lock
    for position, word in enumerate(rest):
        if word in ("--from", "--package", "-p") and position + 1 < len(rest):
            rest = rest[position + 1:]
            break
    package = next((word for word in rest if not word.startswith("-")), "")
    return "" if not package or package.startswith(".") or EXACT_VERSION.match(package) else package


def without_comments(text: str) -> str:
    """JSON with comments and trailing commas, as VS Code writes it, turned into JSON."""
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda match: match.group(1) or "", text, flags=re.DOTALL)
    return re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda match: match.group(1) or "", text)


def self_running_problems(repo: Path, names: list[str]) -> Iterator[str]:
    for name in names:
        file = repo / name
        base = file.name.lower()
        if base.endswith(".pth") or base in ("sitecustomize.py", "usercustomize.py"):
            yield f"{name}: Python runs this file at every start"
        elif name.endswith(".vscode/tasks.json"):
            if re.search(r'"runOn"\s*:\s*"folderOpen"', as_text(file.read_bytes())):
                yield f"{name}: a task runs as soon as the folder is opened"
        elif base in (".mcp.json", "mcp.json", "opencode.json"):
            try:
                settings = json.loads(without_comments(as_text(file.read_bytes())))
            except ValueError as error:
                raise CheckError(f"{name}: not readable as JSON ({error})") from error
            for words in servers(settings):
                package = unpinned_package(words)
                if package:
                    yield f"{name}: {package} is started without an exact version"


def library_problems(repo: Path, names: list[str]) -> Iterator[str]:
    """A library copied into a vendor folder is recorded in DECISIONS.md with its version and SHA-256."""
    record = repo / "DECISIONS.md"
    recorded = as_text(record.read_bytes()).lower() if record.is_file() else ""
    for name in names:
        folders = name.lower().split("/")[:-1]
        if "vendor" not in folders or not name.lower().endswith((".js", ".mjs", ".cjs", ".css", ".wasm", ".py")):
            continue
        if hashlib.sha256((repo / name).read_bytes()).hexdigest() not in recorded:
            yield f"{name}: its SHA-256 is not in DECISIONS.md, or the file was changed"


def allowed_files(repo: Path) -> set[str]:
    file = repo / ALLOWED
    if not file.is_file():
        return set()
    allowed = set()
    for number, line in enumerate(as_text(file.read_bytes()).splitlines(), 1):
        if line.strip() and not line.startswith("#"):
            name, _, reason = line.partition("\t")
            if not reason.strip() or not (repo / name).is_file():
                raise CheckError(f"{ALLOWED} line {number}: needs the path of one existing file, a tab and the reason")
            allowed.add(name)
    return allowed


def main() -> int:
    repo = Path(__file__).resolve().parents[2]
    try:
        listing = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            capture_output=True, check=False,
        )
        if listing.returncode != 0:
            raise CheckError(listing.stderr.decode(errors="replace").strip())
        names = [name for name in sorted(set(listing.stdout.decode().split("\0"))) if name and (repo / name).is_file()]
        problems = [
            *data_problems(repo, names, allowed_files(repo)),
            *self_running_problems(repo, names),
            *library_problems(repo, names),
        ]
    except (CheckError, OSError) as error:
        print(f"ERROR: {error}")
        return 2
    for problem in problems:
        print(f"DIFF: {problem}")
    if not problems:
        print("OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main())
