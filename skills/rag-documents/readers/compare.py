"""Documents of several years side by side: which table rows and sections stayed, changed, came or went. No model."""

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

YEAR = re.compile(r"(?:19|20)\d{2}\s*(?:년도?|학년도)?|['‘’]\d{2}\s*년?")
NUMBER = re.compile(r"([△▲-]?)\s*(\d[\d,]*(?:\.\d+)?)\s*(%|\S{0,6})")
SAME, MAYBE = 0.85, 0.55  # likeness of two names: one thing; ask the person


@dataclass
class Line:
    """One thing over the years: a table cell by its row and column name, or a section by its heading."""

    name: str
    values: dict[str, str] = field(default_factory=dict)  # document -> what it says there
    places: dict[str, dict] = field(default_factory=dict)  # document -> page, paragraph or sheet, for the citation
    other_names: dict[str, str] = field(default_factory=dict)
    ask: bool = False  # the names differ: the person says whether it is one thing


def rows_of(blocks: list) -> list[tuple[str, str, str, dict]]:
    """(section, row name, column name, value) with its place, for every filled cell under a head row."""
    found, section = [], ""
    for block in blocks:
        block = block if isinstance(block, dict) else vars(block)  # read_hwp returns objects
        place = {k: block[k] for k in ("page", "paragraph", "sheet", "slide") if block.get(k) is not None}
        if block["kind"] == "heading":
            section = block["text"]
        if block["kind"] != "table" or not block["cells"]:
            continue
        full: dict[tuple[int, int], str] = {}
        first = min(block["cells"])
        for r, c, high, wide, text in block["cells"]:
            for i in range(r, r + high):
                for k in range(c, c + wide):
                    full[i, k] = " ".join(text.split())
        for r, c, _, _, text in block["cells"]:
            if r >= first[0] + first[2] and c >= first[1] + first[3] and text.strip():
                row = " ".join(dict.fromkeys(full.get((r, k), "") for k in range(first[3])))
                head = " ".join(dict.fromkeys(full.get((i, c), "") for i in range(first[2])))
                found.append((section, row.strip(), head.strip(), " ".join(text.split()), place))
    return found


def plain(name: str) -> str:
    """A name without its year, numbering, spaces and signs: "2. 2025년 정보화 교육" is "정보화교육"."""
    name = re.sub(r"^\s*(?:[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+|\d{1,2}|[가-하])[.)]\s*", "", YEAR.sub("", name))
    return re.sub(r"[\W_]+", "", name)


def _like(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else float(a == b)


def side_by_side(documents: dict[str, list]) -> list[Line]:
    """documents: name such as "2024" -> its blocks, oldest first. One Line per thing; what came later stands below."""
    lines: list[tuple[tuple[str, str], Line]] = []
    for year, blocks in documents.items():
        rows = [
            ((plain(row), plain(head)), f"{row} | {head}", value, place)
            for _, row, head, value, place in rows_of(blocks)
        ]
        open_ = dict(enumerate(lines))
        pairs: dict[int, tuple[int, float]] = {}
        for n, row in enumerate(rows):  # equal names first, so that a likeness never takes another row's partner
            if (m := next((m for m, (key, _) in open_.items() if key == row[0]), None)) is not None:
                pairs[n] = (m, 1.0)
                del open_[m]
        likely = sorted(
            ((score, n, m) for n, row in enumerate(rows) if n not in pairs for m, (key, _) in open_.items()
             if (score := min(_like(row[0][1], key[1]), _like(row[0][0], key[0]))) >= MAYBE),
            reverse=True,
        )  # fmt: skip
        for score, n, m in likely:
            if n not in pairs and m in open_:
                pairs[n] = (m, score)
                del open_[m]
        for n, (key, name, value, place) in enumerate(rows):
            if n not in pairs:
                lines.append((key, Line(name, {year: value}, {year: place})))
                continue
            line = lines[pairs[n][0]][1]
            line.ask |= pairs[n][1] < SAME
            if name != line.name:
                line.other_names[year] = name
            line.values[year], line.places[year] = value, place
    return [line for _, line in lines]


def number(value: str) -> tuple[float, str] | None:
    """The one figure of a cell and its unit; None when there is none or more than one."""
    found = NUMBER.findall(value)
    if len(found) != 1:
        return None
    sign, digits, unit = found[0]
    return float(digits.replace(",", "")) * (-1 if sign else 1), unit


def change(line: Line, before: str, after: str) -> str:
    """What happened between two documents, in one word or figure; the arithmetic is never the model's."""
    if before not in line.values or after not in line.values:
        return "new" if after in line.values else "gone" if before in line.values else ""
    old, new = line.values[before], line.values[after]
    if "".join(old.split()) == "".join(new.split()):
        return "same"
    a, b = number(old), number(new)
    if a is None or b is None or a[1] != b[1]:
        return "changed"
    step = b[0] - a[0]
    return f"{step:+,.10g}{a[1]}" + (
        f" ({step / abs(a[0]):+.1%})" if a[0] and a[1] != "%" else "p" if a[1] == "%" else ""
    )
