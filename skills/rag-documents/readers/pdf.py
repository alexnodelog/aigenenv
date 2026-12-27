"""PDF -> blocks in reading order: headings, paragraphs, tables with merged cells, boxes to tick, headers, pictures.

The columns and rows of a table come from the lines drawn on the page, or from the empty strips between its texts.
"""

import io
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise

import pdfplumber
import pypdfium2 as pdfium
from pypdfium2 import raw

SNAP = 3.0  # points: lines this close are one line
TICK_MARKS = "✓✔√∨vVⅴ■●○xX"
GAP = 0.9  # of the letter height: a wider space separates two cells
TICK = (6.0, 16.0)  # points: the side of a box to tick


@dataclass
class Grid:
    box: tuple[float, float, float, float]  # left, top, right, bottom, from the top of the page
    cells: list[tuple[int, int, int, int, tuple[float, float, float, float]]]  # row, column, spans, box
    xs: list[float]
    text: dict[int, list[tuple[str, float]]] = field(default_factory=dict)  # characters and how far down they stand
    open: bool = False  # no lines between its columns
    size: dict[int, float] = field(default_factory=dict)  # the largest type in each cell


def _levels(values: list[float]) -> list[float]:
    """Positions closer than SNAP become one."""
    groups: list[list[float]] = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= SNAP:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def _near(levels: list[float], v: float) -> int:
    return min(range(len(levels)), key=lambda i: abs(levels[i] - v))


def _joined(parts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(parts):
        if out and a <= out[-1][1] + SNAP:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _covered(parts: list[tuple[float, float]], a: float, b: float) -> bool:
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in parts) >= 0.6 * (b - a)


def _drawn(shape: dict) -> bool:
    """False for a white background, which nobody sees."""
    colour = shape.get("non_stroking_color")
    colour = colour if isinstance(colour, (list, tuple)) else (colour,)
    white = all(isinstance(v, (int, float)) and v > 0.98 for v in colour) and len(colour) in (1, 3)
    return bool(shape.get("stroke")) or not white


def _tick_boxes(page) -> list[tuple[float, float, float, float, bool]]:
    """Small drawn squares, and whether something is drawn in them: a form's answers are here, not in the text."""
    squares: list[tuple[float, float, float, float]] = []
    for r in page.rects:
        box = (r["x0"], r["top"], r["x1"], r["bottom"])
        wide, high = box[2] - box[0], box[3] - box[1]
        small = r.get("stroke") and TICK[0] <= wide <= TICK[1] and abs(wide - high) <= 1.5
        if small and not any(abs(s[0] - box[0]) + abs(s[1] - box[1]) < SNAP for s in squares):
            squares.append(box)
    marks = [m for m in page.curves + page.lines if m["x1"] - m["x0"] < 2 * TICK[1]]
    return [
        (
            *s,
            any(
                s[0] < (m["x0"] + m["x1"]) / 2 < s[2]
                and s[1] < (m["top"] + m["bottom"]) / 2 < s[3]
                and m["x1"] - m["x0"] > 2
                for m in marks
            ),
        )
        for s in squares
    ]


def _segments(page, ticks: list) -> tuple[list, list]:
    """Horizontal (y, x0, x1) and vertical (x, y0, y1) lines, pieces of one line joined."""
    across: dict[int, list] = {}
    down: dict[int, list] = {}
    edges = [
        e
        for shape in page.rects + page.lines + page.curves
        if _drawn(shape)
        for e in pdfplumber.utils.obj_to_edges(shape)
        if e["x1"] - e["x0"] + e["bottom"] - e["top"] > 0.2
        and not any(
            a - 1 <= e["x0"] and e["x1"] <= c + 1 and b - 1 <= e["top"] and e["bottom"] <= d + 1
            for a, b, c, d, _ in ticks
        )
    ]
    ys = _levels([e["top"] for e in edges if e["orientation"] == "h"])
    xs = _levels([e["x0"] for e in edges if e["orientation"] == "v"])
    for e in edges:
        if e["orientation"] == "h":
            across.setdefault(_near(ys, e["top"]), []).append((e["x0"], e["x1"]))
        else:
            down.setdefault(_near(xs, e["x0"]), []).append((e["top"], e["bottom"]))
    return (
        [(ys[i], a, b) for i, p in across.items() for a, b in _joined(p) if b - a > 6],
        [(xs[i], a, b) for i, p in down.items() for a, b in _joined(p) if b - a > 6],
    )


def _groups(hs: list, vs: list) -> list[tuple[list, list]]:
    """Lines that touch each other belong to one table."""
    parent = list(range(len(hs) + len(vs)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (y, x0, x1) in enumerate(hs):
        for j, (x, y0, y1) in enumerate(vs):
            if x0 - SNAP <= x <= x1 + SNAP and y0 - SNAP <= y <= y1 + SNAP:
                parent[root(i)] = root(len(hs) + j)
    found: dict[int, tuple[list, list]] = {}
    for i, h in enumerate(hs):
        found.setdefault(root(i), ([], []))[0].append(h)
    for j, v in enumerate(vs):
        found.setdefault(root(len(hs) + j), ([], []))[1].append(v)
    return [g for g in found.values() if len(g[0]) >= 2 and g[1]]


def _grid(hs: list, vs: list) -> Grid | None:
    left = min([h[1] for h in hs] + [v[0] for v in vs])
    right = max([h[2] for h in hs] + [v[0] for v in vs])
    top = min([h[0] for h in hs] + [v[1] for v in vs])
    bottom = max([h[0] for h in hs] + [v[2] for v in vs])
    # Korean tables often have no line at their left and right edge: the ends of the horizontal lines are the edge
    xs = _levels([v[0] for v in vs] + [left, right])
    ys = _levels([h[0] for h in hs] + [top, bottom])
    rows, cols = len(ys) - 1, len(xs) - 1
    if rows < 1 or cols < 1:
        return None
    walls: dict[int, list] = {}
    floors: dict[int, list] = {}
    for x, a, b in vs:
        walls.setdefault(_near(xs, x), []).append((a, b))
    for y, a, b in hs:
        floors.setdefault(_near(ys, y), []).append((a, b))
    taken = [[False] * cols for _ in range(rows)]
    cells = []

    def beside(k: int, r: int) -> bool:
        return k in (0, cols) or _covered(walls.get(k, []), ys[r], ys[r + 1])

    for r in range(rows):
        for c in range(cols):
            if taken[r][c]:
                continue
            wide = 1
            while (
                c + wide < cols and not taken[r][c + wide] and not _covered(walls.get(c + wide, []), ys[r], ys[r + 1])
            ):
                wide += 1
            high = 1
            while (
                r + high < rows
                and beside(c, r + high) >= beside(c, r)  # a cell keeps its width: no line below its side, no cell below
                and beside(c + wide, r + high) >= beside(c + wide, r)
                and not any(
                    taken[r + high][k] or _covered(floors.get(r + high, []), xs[k], xs[k + 1])
                    for k in range(c, c + wide)
                )
                and not any(_covered(walls.get(k, []), ys[r + high], ys[r + high + 1]) for k in range(c + 1, c + wide))
            ):
                high += 1
            for i in range(r, r + high):
                for k in range(c, c + wide):
                    taken[i][k] = True
            cells.append((r, c, high, wide, (xs[c], ys[r], xs[c + wide], ys[r + high])))
    return Grid((xs[0], ys[0], xs[-1], ys[-1]), cells, xs)


def _two_columns(grid: Grid, page_high: float) -> bool:
    """The line between the two columns of a page is not a table."""
    wide = grid.box[2] - grid.box[0]
    return (
        len(grid.cells) <= 4
        and grid.box[3] - grid.box[1] > 0.5 * page_high
        and any(0.4 < (x - grid.box[0]) / wide < 0.6 for x in grid.xs)
    )


def find_grids(hs: list, vs: list, page_high: float) -> list[Grid]:
    grids = [
        g
        for g in (_grid(*group) for group in _groups(hs, vs))
        if g and len(g.cells) > 1 and not _two_columns(g, page_high)
    ]
    return sorted(grids, key=lambda g: (g.box[2] - g.box[0]) * (g.box[3] - g.box[1]))  # an inner table first


def _lines(chars: list[tuple[str, float]]) -> list[tuple[float, str]]:
    """The lines of one cell: how far down, and the text."""
    lines: list[list] = []
    for ch, down in chars:
        if ch.isspace():
            if lines:
                lines[-1][1] += " "
        elif lines and abs(lines[-1][0] - down) <= 2 * SNAP:
            lines[-1][1] += ch
        else:
            lines.append([down, ch])
    return [(down, " ".join(t.split())) for down, t in lines]


def _filled(grid: Grid) -> list[tuple[int, int, int, int, str]]:
    """Cells with their text. A row holding several rows without a line between them is cut into those rows."""
    lines = [_lines(grid.text.get(k, [])) for k in range(len(grid.cells))]
    cuts: dict[int, list[float]] = {}
    for r in {cell[0] for cell in grid.cells}:
        row = [k for k, cell in enumerate(grid.cells) if cell[0] == r and lines[k]]
        if len(row) < 3 or any(grid.cells[k][2] > 1 for k in row):
            continue
        levels = _levels([down for k in row for down, _ in lines[k]])
        full = [sum(any(abs(down - v) <= SNAP for down, _ in lines[k]) for k in row) for v in levels]
        if len(levels) > 1 and min(full) >= max(2, 0.7 * len(row)):
            cuts[r] = levels
    first, shift = {}, 0
    for r in range(max(c[0] + c[2] for c in grid.cells) + 1):
        first[r] = r + shift
        shift += len(cuts.get(r, [0])) - 1
    out = []
    for k, (r, c, high, wide, _) in enumerate(grid.cells):
        if r in cuts and high == 1:
            for n, _v in enumerate(cuts[r]):
                out.append((first[r] + n, c, 1, wide, " ".join(t for down, t in lines[k] if _near(cuts[r], down) == n)))
        else:
            out.append((first[r], c, first[r + high] - first[r], wide, " ".join(t for _, t in lines[k])))
    return out


def _place(grids: list[Grid], x: float, y: float) -> tuple[int, int] | None:
    for n, g in enumerate(grids):
        if g.box[0] <= x <= g.box[2] and g.box[1] <= y <= g.box[3]:
            for k, cell in enumerate(g.cells):
                a, b, c, d = cell[4]
                if a <= x <= c and b <= y <= d:
                    return n, k
    return None


@dataclass
class Char:
    text: str
    left: float
    right: float
    down: float  # middle, from the top of the page
    high: float
    bold: bool
    size: float  # of the type; the height above depends on the font too


def _chars(page) -> list[Char]:
    text = page.get_textpage()
    left0, _, _, top0 = page.get_mediabox()
    m = raw.FS_MATRIX()
    out = []
    for i in range(text.count_chars()):
        ch = text.get_text_range(i, 1)
        if ch.isspace() or not ch:
            out.append(Char("\n" if not ch or ch in "\r\n" else " ", 0, 0, 0, 0, False, 0))
        else:
            a, b, c, d = text.get_charbox(i, loose=True)
            raw.FPDFText_GetMatrix(text, i, m)
            out.append(
                Char(
                    ch.replace("\ufffe", "-"),
                    a - left0,
                    c - left0,
                    top0 - (b + d) / 2,
                    d - b,
                    raw.FPDFText_GetFontWeight(text, i) >= 600,
                    raw.FPDFText_GetFontSize(text, i) * math.hypot(m.c, m.d),
                )
            )
    return out


def _runs(chars: list[Char]) -> list[list]:
    """Pieces of text with a wide gap on both sides, by line: [left, right, down, height, text]."""
    runs: list[list] = []
    for c in sorted((c for c in chars if c.high), key=lambda c: (round(c.down / SNAP), c.left)):
        for run in reversed(runs[-3:]):
            if abs(run[2] - c.down) < 0.4 * c.high and -c.high < c.left - run[1] < GAP * c.high:
                run[1] = max(run[1], c.right)
                run[4] += c.text
                break
        else:
            runs.append([c.left, c.right, c.down, c.high, c.text])
    return runs


def _gutters(rows: list[list[list]]) -> list[float]:
    """The middles of the empty strips that at least 70 % of the rows with several pieces leave free."""
    several = [row for row in rows if len(row) > 1]
    edges = sorted({run[1] for row in several for run in row})
    found: list[tuple[float, float]] = []
    for a in edges:
        starts = [run[0] for row in several for run in row if run[0] > a]
        if not starts:
            continue
        b = min(starts)
        crossed = sum(any(run[0] < b and run[1] > a + 1 for run in row) for row in several)
        if b - a > 4 and crossed <= 0.3 * len(several):
            if found and a <= found[-1][1]:
                found[-1] = (max(a, found[-1][0]), min(b, found[-1][1]))
            else:
                found.append((a, b))
    return [(a + b) / 2 for a, b in found]


def _open_grids(runs: list[list], hs: list) -> list[Grid]:
    """Tables without vertical lines, or without any line: columns are the empty strips between the texts."""
    rows: list[list[list]] = []
    for run in sorted(runs, key=lambda r: r[2]):
        if rows and abs(rows[-1][0][2] - run[2]) < 0.4 * run[3]:
            rows[-1].append(run)
        else:
            rows.append([run])
    width = max((r[1] for row in rows for r in row), default=0) - min((r[0] for row in rows for r in row), default=0)
    parts: list[list[list[list]]] = [[]]
    for row in rows:
        last = parts[-1][-1] if parts[-1] else None
        if last and row[0][2] - last[0][2] > 3.5 * row[0][3]:
            parts.append([])
        if max(r[1] - r[0] for r in row) > 0.55 * width:  # a line of prose
            parts.append([])
        else:
            parts[-1].append(row)
    grids = []
    for part in parts:
        while part and len(part[0]) < 2:
            part = part[1:]
        while part and len(part[-1]) < 2:
            part = part[:-1]
        several = [row for row in part if len(row) > 1]
        if len(several) < 2 or len(several) < 0.5 * len(part) or len(several) == 2 and max(map(len, several)) < 3:
            continue
        lengths = sorted(len(run[4]) for row in several for run in row)
        if lengths[len(lengths) // 2] > 18 or any("····" in run[4] or "...." in run[4] for row in part for run in row):
            continue  # columns of prose, or a table of contents
        cuts = _gutters(part)
        if not cuts:
            continue
        left, right = min(r[0] for row in part for r in row), max(r[1] for row in part for r in row)
        rules = _levels([y for y, a, b in hs if part[0][0][2] < y < part[-1][0][2] and b - a > 0.8 * (right - left)])
        high, columns = part[0][0][3], len(cuts) + 1
        gaps = [b[0][2] - a[0][2] for a, b in pairwise(part)]
        close = min((g for g in gaps if g > 0.8 * high), default=0)
        full = [len(row) >= max(2, 0.6 * columns) for row in part]
        between = [gap for gap, a, b in zip(gaps, full, full[1:], strict=False) if a and b]
        wrapped = close if any(g > 1.4 * close for g in between) else 0  # rows whose every cell has two lines
        levels, merged = [], []  # merged: a label in the first column that goes on
        for n, gap in enumerate(gaps, 1):
            above, row = part[n - 1], part[n]
            labelled = min(r[0] for r in row) < cuts[0]
            after = gaps[n] if n < len(gaps) else 1e9
            if len(rules) >= max(2, len(part) // 5):
                new = any(above[0][2] < y < row[0][2] for y in rules)
            elif full[n]:
                new = gap > 0.8 * high and gap > 1.25 * wrapped
            else:
                new = (
                    labelled
                    and (gap > 1.25 * close or close > 1.8 * high)
                    or full[min(n + 1, len(part) - 1)]
                    and after < 0.8 * gap
                )
            if new:
                levels.append((above[0][2] + row[0][2]) / 2)
                if not labelled and full[n]:
                    merged.append(levels[-1])
        ys = [part[0][0][2] - part[0][0][3], *levels, part[-1][0][2] + part[-1][0][3]]
        across = [(y, cuts[0] if y in merged else left, right) for y in ys]
        down = [(left, ys[0], ys[-1]), (right, ys[0], ys[-1])]
        for x in cuts:
            for a, b in pairwise(ys):
                if not any(r[0] < x - 1 and r[1] > x + 1 for row in part if a < row[0][2] < b for r in row):
                    down.append((x, a, b))
        if grid := _grid(across, down):
            grid.open = True
            grids.append(grid)
    return grids


def _written(line: list[Char]) -> str:
    """The text of one line. Some programs write the signs of another font at its end: then the places decide."""
    seen = [c for c in line if c.high]
    if any(b.left < a.left - a.high and abs(a.down - b.down) < SNAP for a, b in pairwise(seen)):
        seen.sort(key=lambda c: c.left)
        text = seen[0].text
        for a, b in pairwise(seen):
            text += (" " if b.left - a.right > 0.18 * b.high else "") + b.text
        return text
    return " ".join("".join(c.text for c in line).split())


def _finish(lines: list[list[Char]]) -> list[dict]:
    """Lines of text outside tables -> blocks, one per line."""
    out = []
    for line in lines:
        seen = [c for c in line if c.high]
        if seen:
            sizes = sorted(c.size for c in seen)
            out.append(
                {
                    "kind": "paragraph",
                    "text": _written(line),
                    "cells": [],
                    "size": sizes[len(sizes) // 2],
                    "bold": sum(c.bold for c in seen) > 0.6 * len(seen),
                    "left": min(c.left for c in seen),
                    "right": max(c.right for c in seen),
                    "down": seen[0].down,
                }
            )
    return out


def read_page(page, sheet) -> list[dict]:
    """page: pypdfium2, sheet: pdfplumber, of the same page."""
    ticks = _tick_boxes(sheet)
    hs, vs = _segments(sheet, ticks)
    grids = find_grids(hs, vs, page.get_height())
    chars = _chars(page)
    free = [c for c in chars if c.high and not _place(grids, (c.left + c.right) / 2, c.down)]
    grids += _open_grids(_runs(free), hs)
    out: list[dict] = []
    line: list[Char] = []
    seen: set[int] = set()
    here = None  # the cell the last character stood in
    for c in chars:
        if not c.high:
            if here is not None:
                grids[here[0]].text.setdefault(here[1], []).append((c.text, 0.0))
            elif c.text == "\n":
                out += _finish([line])
                line = []
            else:
                line.append(c)
            continue
        spot = _place(grids, (c.left + c.right) / 2, c.down)
        for t in [t for t in ticks if t[0] - SNAP <= c.left and t[1] <= c.down <= t[3] and c.left - t[2] < 2 * TICK[1]]:
            ticks.remove(t)  # the box stands just left of this character
            c.text = ("☑" if t[4] or c.text in TICK_MARKS else "☐") + ("" if c.text in TICK_MARKS else c.text)
        if spot != here:
            out += _finish([line])
            line = []
            if spot and grids[spot[0]].text.get(spot[1]):
                grids[spot[0]].text[spot[1]].append((" ", 0.0))
            here = spot
        if here is None:
            line.append(c)
            continue
        if here[0] not in seen:
            seen.add(here[0])
            out.append({"kind": "table", "text": "", "cells": [], "grid": grids[here[0]]})
        grids[here[0]].text.setdefault(here[1], []).append((c.text, c.down))
        grids[here[0]].size[here[1]] = max(c.size, grids[here[0]].size.get(here[1], 0))
    out += _finish([line])
    for block in out:
        if grid := block.pop("grid", None):
            left, down, right, _ = grid.box
            block |= {
                "cells": _filled(grid),
                "xs": grid.xs,
                "open": grid.open,
                "left": left,
                "right": right,
                "down": down,
                "size": max((h for h in grid.size.values()), default=0),
                "bold": False,
            }
        block["place"] = block["down"] / page.get_height()
    return out


SIGNS = "□■○●◦ㅇ◇◆▶▷◈☐☑※*•·▪-–—"
NUMBERS = [  # the usual order of numbering in Korean official documents
    r"제\s?\d+\s?편|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\s?[.)]?\s",
    r"제\s?\d+\s?장|\d{1,2}[.]\s",
    r"제\s?\d+\s?절|[가-하][.]\s",
    r"제\s?\d+\s?조",
]
STARTS = re.compile("|".join(NUMBERS) + rf"|[{re.escape(SIGNS)}]\s?|\(?(\d{{1,2}}|[가-하])\)|[①-⑳㉠-㉻]|<|\[|【|「")


def _margins(blocks: list[dict]) -> None:
    """Lines that come back at the top or bottom of the pages, and page numbers, become header and footer."""

    def key(b: dict) -> str:
        return re.sub(r"\d+", "#", "".join(b["text"].split()))

    pages = len({b["page"] for b in blocks})
    edge = [b for b in blocks if b["kind"] == "paragraph" and "place" in b and not 0.13 < b["place"] < 0.88]
    often = Counter(k for _, k in {(b["page"], key(b)) for b in edge})
    for b in edge:
        number = re.fullmatch(r"[-–—\s]*\d{1,4}\s*(/\s*\d{1,4})?[-–—\s]*", b["text"])
        if number or often[key(b)] >= max(3, 0.2 * pages):
            b["kind"] = "header" if b["place"] < 0.5 else "footer"


def _paragraphs(blocks: list[dict], kiwi) -> list[dict]:
    """Lines of one paragraph joined, also over the end of a page. Kiwi says whether a word went on over the line."""
    wide: dict[int, list[tuple[float, float]]] = {}
    for b in blocks:
        if b["kind"] == "paragraph" and "size" in b:
            wide.setdefault(b["page"], []).append((b["left"], b["right"]))
    out: list[dict] = []
    last = None  # the paragraph that may go on
    for b in blocks:
        if b["kind"] in ("header", "footer"):
            out.append(b)
            continue
        if "size" not in b:  # from a scanned page, or a picture
            out.append(b)
            last = None if b["kind"] != "picture" else last
            continue
        if b["kind"] == "paragraph" and last and last["kind"] == "paragraph":
            edge = max(r for a, r in wide[last["end"]] if a < last["right"] and r > last["left"])
            gap = b["down"] - last["down"]
            near = b["page"] != last["end"] or gap < 2.6 * b["size"]  # above it: the next column
            if (
                last["right"] > edge - 2 * last["size"]
                and near
                and abs(b["size"] - last["size"]) < 0.15 * b["size"]
                and not STARTS.match(b["text"])
            ):
                last.setdefault("lines", [last["text"]]).append(b["text"])
                last |= {"right": b["right"], "down": b["down"], "left": min(last["left"], b["left"]), "end": b["page"]}
                continue
        b["end"] = b["page"]
        out.append(b)
        last = b
    for b in out:
        if lines := b.pop("lines", None):
            b["text"] = kiwi.glue(lines)
    return out


def _headings(blocks: list[dict]) -> None:
    letters: Counter[float] = Counter()
    for b in blocks:
        if b["kind"] == "paragraph" and "size" in b:
            letters[round(b["size"], 1)] += len(b["text"])
    body = letters.most_common(1)[0][0] if letters else 0
    found = []
    for b in blocks:
        text = b["text"]
        if "size" not in b:
            continue
        if b["kind"] == "table" and len(b["cells"]) <= 3 and max(c[0] + c[2] for c in b["cells"]) == 1:
            text = " ".join(c[4] for c in b["cells"] if c[4])  # a title set in a box
            if not (0 < len(text) <= 60 and b["size"] > 1.1 * body):
                continue
        elif b["kind"] != "paragraph" or not 2 <= len(text) <= 60 or text[-1] in ".,;:" or re.search(r"[.·…]{4}", text):
            continue
        if text[0] in SIGNS and (len(text) > 40 or b["size"] < 1.12 * body):
            continue
        level = next((n for n, p in enumerate(NUMBERS) if re.match(p, text)), None)
        if b["size"] > 1.12 * body or level is not None and (b["bold"] or b["size"] > 1.05 * body):
            found.append((b, text, level))
    sizes: list[float] = []
    for size in sorted({b["size"] for b, _, _ in found}, reverse=True):
        if not sizes or size < sizes[-1] - 0.6:
            sizes.append(size)
    for b, text, _ in found:
        b |= {"kind": "heading", "text": text, "cells": [], "level": 1 + min(5, _near(sizes, b["size"]))}


def _row(table: dict, r: int) -> list:
    return [(c[1], "".join(c[4].split())) for c in table["cells"] if c[0] == r]


def _same_columns(a: dict, b: dict) -> bool:
    room = 30 if a["open"] and b["open"] else 2 * SNAP
    return len(a["xs"]) == len(b["xs"]) and all(abs(p - q) < room for p, q in zip(a["xs"], b["xs"], strict=True))


def _tables(blocks: list[dict]) -> list[dict]:
    """A table that goes on after the end of a page is one table; repeated head rows are left out."""
    out: list[dict] = []
    last = None
    for b in blocks:
        if b["kind"] in ("header", "footer"):
            out.append(b)
            continue
        if "size" not in b:
            out.append(b)
            last = None
            continue
        if (
            b["kind"] == "table"
            and last
            and last["kind"] == "table"
            and b["page"] == last["end"] + 1
            and _same_columns(last, b)
        ):
            same = 0
            while _row(b, same) and _row(b, same) == _row(last, same):
                same += 1
            shift = max(c[0] + c[2] for c in last["cells"]) - same
            last["cells"] += [(r + shift, c, high, wide, text) for r, c, high, wide, text in b["cells"] if r >= same]
            last["end"] = b["page"]
            last["pages"].append((shift + same, b["page"]))  # from this row on: this page
            continue
        if b["kind"] == "table":
            b["pages"] = [(0, b["page"])]
        out.append(b)
        last = b
    return out


KEPT = ("kind", "text", "level", "cells", "page", "end", "line", "pages", "picture", "ocr")


def arranged(blocks: list[dict], kiwi) -> list[dict]:
    """`page` and `end` are the first and last page; `pages` of a table says from which row on which page it stands."""
    _margins(blocks)
    blocks = _tables(_paragraphs(blocks, kiwi))
    _headings(blocks)
    return [{k: b[k] for k in KEPT if k in b} for b in blocks]


def _pictures(page, whole: float) -> tuple[float, list[dict]]:
    """The share of the page that pictures cover, and the pictures that may hold text."""
    wide, high = page.get_size()
    _left0, _, _, top0 = page.get_mediabox()
    share, blocks = 0.0, []
    for thing in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = thing.get_bounds()
        part = max(0, min(right, wide) - max(left, 0)) * max(0, min(top, high) - max(bottom, 0)) / (wide * high)
        share += part
        if 0.01 < part <= whole:
            image = io.BytesIO()
            try:
                thing.get_bitmap(render=True).to_pil().convert("RGB").save(image, "PNG")
            except (pdfium.PdfiumError, ValueError, OSError):
                blocks.append({"kind": "picture", "picture": b"", "place": (top0 - top) / high})
                continue
            blocks.append({"kind": "picture", "picture": image.getvalue(), "place": (top0 - top) / high})
    return share, blocks


def read_pdf(data: bytes, kiwi, scan=None, few: int = 30, whole: float = 0.5) -> tuple[list[dict], Counter[str]]:
    """The blocks, and what could not be read. `scan` turns a rendered page (pypdfium2) into blocks: rule 4.2.

    A page is scanned when it holds fewer than `few` characters and pictures cover more than `whole` of it.
    """
    pages, sheets = pdfium.PdfDocument(data), pdfplumber.open(io.BytesIO(data))
    unread: Counter[str] = Counter()
    out: list[dict] = []
    for i in range(len(pages)):
        share, pictures = _pictures(pages[i], whole)
        letters = pages[i].get_textpage().get_text_range()
        if len("".join(letters.split())) < few and share > whole:
            blocks = scan(pages[i]) if scan else []
            unread["scanned page"] += not scan
        else:
            blocks = read_page(pages[i], sheets.pages[i])
            for picture in pictures:
                if not picture["picture"]:
                    unread["picture"] += 1
                    continue
                at = next((n for n, b in enumerate(blocks) if b["place"] > picture["place"]), len(blocks))
                blocks.insert(at, {"text": "", "cells": [], **picture})
        out += [{**block, "page": i + 1, "line": n} for n, block in enumerate(blocks, 1)]
        sheets.pages[i].close()
    return arranged(out, kiwi), unread
