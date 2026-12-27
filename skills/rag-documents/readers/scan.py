"""A picture of a page -> blocks: layout regions, OCR, and tables from the lines in the picture."""

import re
from itertools import pairwise

import cv2
import numpy as np

from .pdf import _filled, _grid, _groups, _gutters, _open_grids, _place

DPI = 200
PT = 72 / DPI


def straight(page: np.ndarray) -> np.ndarray:
    """The page turned back: at the right angle its rows of ink part most sharply from the empty ones."""
    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 15)
    y, x = np.nonzero(cv2.medianBlur(ink, 3))
    if len(x) < 500:
        return page
    some = slice(None, None, max(1, len(x) // 60000))
    y, x = y[some], x[some] - page.shape[1] / 2

    def sharp(angle: float) -> float:
        rows = np.bincount((y - x * np.tan(np.radians(angle)) + page.shape[1]).astype(int))
        return float(np.sum(np.diff(rows.astype(float)) ** 2))

    angle = max(np.arange(-5, 5.01, 0.1), key=sharp)
    angle = float(max(np.arange(angle - 0.1, angle + 0.11, 0.02), key=sharp))
    if abs(angle) < 0.05:
        return page
    high, wide = page.shape[:2]
    turn = cv2.getRotationMatrix2D((wide / 2, high / 2), angle, 1)
    return cv2.warpAffine(page, turn, (wide, high), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def drawn_lines(page: np.ndarray) -> tuple[list, list, np.ndarray]:
    """Horizontal and vertical lines in points, and the page without them."""
    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    found: list[list] = []
    kept: list[list] = []
    for flat in (True, False):
        size, bridge = ((90, 1), (1, 7)) if flat else ((1, 34), (7, 1))
        bridged = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones(bridge, np.uint8))  # dotted lines
        lines = cv2.morphologyEx(bridged, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, size))
        found.append([])
        kept.append([])
        for x, y, w, h, _ in np.vstack([cv2.connectedComponentsWithStats(lines)[2][1:], _faint(gray, flat)]):
            thick, middle = (h, y + h / 2) if flat else (w, x + w / 2)
            a, b = (x, x + w) if flat else (y, y + h)
            if thick > 9:  # a letter or a shaded field
                continue
            if any(abs(m - middle) < 4 and p - 9 <= a and b <= q + 9 for m, p, q in found[-1]):
                continue  # a clear line is found both ways
            if not _runs_on(gray, x, y, w, h, flat):
                continue  # a "1", a stroke of a letter, the feet of a row of letters
            if not flat and not all(
                any(abs(m - end) < 9 and p - 9 < middle < q + 9 for m, p, q in found[0]) for end in (a, b)
            ):
                continue  # a stroke of a letter: a line between columns runs from one horizontal line to another
            found[-1].append((middle, a, b))
            kept[-1].append((x, y, w, h))
    whole = [sum(b - a for m, a, b in found[1] if abs(m - v[0]) < 6) > 60 for v in found[1]]
    found[1], kept[1] = ([v for v, good in zip(part, whole, strict=True) if good] for part in (found[1], kept[1]))
    clean = page.copy()
    ends = [m for m, _, _ in found[1]]
    for (_, a, b), (x, y, w, h) in zip(found[0], kept[0], strict=True):
        if any(a - 9 < m < b + 9 for m in ends) or b - a > 0.3 * page.shape[1]:
            clean[max(0, y - 1) : y + h + 1, x : x + w] = 255
    for x, y, w, h in kept[1]:
        clean[y : y + h, max(0, x - 1) : x + w + 1] = 255
    hs, vs = ([(m * PT, a * PT, b * PT) for m, a, b in part] for part in found)
    return list(hs), list(vs), clean


def _pieces(box, text: str, score: float, parts, gray: np.ndarray, vs: list) -> list[list]:
    """One line of the OCR in points: [left, right, middle, height, text, score, places of the
    letters], cut at a line or a gap between two cells."""
    high = 0.8 * np.ptp(box[:, 1])
    down = box[:, 1].mean() * PT
    walls = [m / PT for m, a, b in vs if a < down < b]
    pieces: list[list] = []
    spaces = {len(t.replace(" ", "")) for t in (text[:n] for n, c in enumerate(text) if c == " ")}
    count = 0
    for word, _, place in parts:
        a, b = min(p[0] for p in place), max(p[0] for p in place)
        before = pieces[-1][3][-1] if pieces else None
        cut = before and any(sum(before[:2]) / 2 < m < (a + b) / 2 for m in walls)
        if pieces and not cut and a - pieces[-1][1] < 1.1 * high:
            wide = a - pieces[-1][1] > 0.25 * high and re.search("[가-힣]", pieces[-1][2][-1] + word)
            pieces[-1][2] += (" " if wide or count in spaces else "") + word
            pieces[-1][1] = b
            pieces[-1][3].append((a, b, word))
        else:
            pieces.append([a, b, word, [(a, b, word)]])
        count += len(word)
    if len(pieces) < 2:
        pieces = [[box[:, 0].min(), box[:, 0].max(), pieces[0][2] if pieces else text, pieces[0][3] if pieces else []]]
    y0, y1 = int(max(0, box[:, 1].min())), int(box[:, 1].max()) + 1
    for piece in pieces:  # the places OCR gives are rough: up to the ink
        a, b = int(max(0, piece[0])), int(piece[1]) + 1
        part = gray[y0 + 3 : y1 - 3, a:b]
        dark = np.nonzero((part < np.median(part) - 50).any(0))[0] if part.size else []
        if len(dark):
            piece[0], piece[1] = a + int(dark[0]), a + int(dark[-1]) + 1
    return [
        [a * PT, b * PT, down, high * PT, _minus(gray[y0:y1, int(max(0, a)) : int(b) + 1], t), score, places]
        for a, b, t, places in pieces
    ]


def _parted(words: list[list]) -> list[list]:
    """In a table without lines the columns may stand close together: a piece is cut where most rows are empty."""

    def cut(w: list, at) -> list[list]:
        parts, start = [], 0
        for n, (a, b) in enumerate(pairwise(w[6]), 1):
            if (b[0] - a[1]) * PT > 0.3 * w[3] and at(a[1] * PT, b[0] * PT):
                parts.append(w[6][start:n])
                start = n
        if not parts:
            return [w]
        return [
            [p[0][0] * PT, p[-1][1] * PT, w[2], w[3], "".join(c[2] for c in p), w[5], p] for p in [*parts, w[6][start:]]
        ]

    cuts = _gutters(_rows(words))
    return [p for w in words for p in cut(w, lambda a, b: any(a - 2 < x < b + 2 for x in cuts))]


NUMBER = re.compile(r"\(?[△-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?%?\)?%?")


def _again(w: list, clean: np.ndarray, engine) -> None:
    """A doubtful piece is read once more, larger: a low score, or a number written as no number is."""
    odd = re.fullmatch(r"[\d.,()△%-]{3,}", w[4]) and not NUMBER.fullmatch(w[4])
    if w[5] > 0.85 and not odd:
        return
    y, half = w[2] / PT, 0.75 * w[3] / PT
    piece = clean[int(max(0, y - half)) : int(y + half) + 1, int(max(0, w[0] / PT - 4)) : int(w[1] / PT + 5)]
    if not piece.size:
        return
    read = engine(cv2.resize(piece, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), use_det=False, use_cls=False)
    if read.txts and read.txts[0].strip():
        text = _minus(cv2.cvtColor(piece, cv2.COLOR_BGR2GRAY), read.txts[0])
        if NUMBER.fullmatch(text) if odd else read.scores[0] > w[5] + 0.03:
            w[4], w[5] = text, max(w[5], read.scores[0])


def _stacked(ws: list[list], clean: np.ndarray, engine) -> list[list]:
    """A word written letter under letter in a narrow cell is read again as one line: alone, letters are mistaken."""
    rows = _rows(ws)
    if (
        len(rows) < 3
        or max(sum(len(w[4]) for w in row) for row in rows) > 2
        or not all(re.fullmatch("[가-힣 ]+", w[4]) for w in ws)
    ):
        return ws
    high = int(1.3 * max(w[3] for w in ws) / PT)
    parts = []
    for row in rows:
        y = int(np.mean([w[2] for w in row]) / PT) - high // 2
        part = clean[max(0, y) : y + high, int(max(0, row[0][0] / PT - 2)) : int(row[-1][1] / PT + 3)]
        parts.append(cv2.copyMakeBorder(part, 0, high - len(part), 0, 0, cv2.BORDER_REPLICATE))
    read = engine(np.hstack(parts), use_det=False, use_cls=False)
    text = read.txts[0].replace(" ", "") if read.txts else ""
    if len(text) != sum(len(w[4].replace(" ", "")) for w in ws) or read.scores[0] < 0.8:
        return ws
    return [[*rows[0][0][:4], text, max(read.scores[0], min(w[5] for w in ws)), []]]


def _ticks(clean: np.ndarray) -> list[list]:
    """Boxes to tick, as pieces of text, and rubbed out: OCR takes them for letters."""
    gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    sides = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 13), np.uint8))
    sides |= cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((13, 1), np.uint8))
    out = []
    for x, y, w, h, _ in cv2.connectedComponentsWithStats(sides)[2][1:]:
        if not (17 <= w <= 44 and 17 <= h <= 44 and abs(w - h) <= 5):
            continue
        part = ink[y : y + h, x : x + w] > 0
        edges = (part[:4].any(0), part[-4:].any(0), part[:, :4].any(1), part[:, -4:].any(1))
        ring = np.concatenate(
            [part[4:6, 4:-4].ravel(), part[-6:-4, 4:-4].ravel(), part[4:-4, 4:6].ravel(), part[4:-4, -6:-4].ravel()]
        )
        if min(e.mean() for e in edges) < 0.93 or ring.mean() > 0.35:
            continue
        around = ink[max(0, y - 4) : y + h + 4, max(0, x - 5) : max(1, x - 2)]
        inner = part[5:-5, 5:-5]
        if around.mean() > 40 or inner.mean() > 0.6:
            continue
        mark = "☑" if inner.mean() > 0.1 else "☐"
        out.append([x * PT, (x + w) * PT, (y + h / 2) * PT, h * PT, mark, 1.0, [(x, x + w, mark)]])
        clean[max(0, y - 9) : y + h + 1, x - 1 : x + w + 5] = (
            np.median(clean[y : y + h, max(0, x - 4) : x - 1], axis=(0, 1)) if x > 4 else 255
        )
    return out


def _sign(part: np.ndarray) -> str:
    """A bullet by its shape: OCR knows few of them."""
    h, w = part.shape
    if not 0.8 < w / h < 1.25 or h < 8:
        return ""
    outline = max(cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    hull = cv2.contourArea(cv2.convexHull(outline)) / ((w - 1) * (h - 1))
    if np.count_nonzero(part) / (w * h) > 0.9 * hull:
        return "◆" if hull < 0.62 else "●" if 0.7 < hull < 0.86 else "■" if hull > 0.93 else ""
    return ""


def _missed(words: list[list], grids: list, clean: np.ndarray, engine) -> list[list]:
    """Ink in a table that the detector passed over: "-", "1", a single letter far from the others."""
    ink = cv2.adaptiveThreshold(
        cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY), 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 20
    )
    for w in words:
        y, half = w[2] / PT, 0.7 * w[3] / PT + 2
        ink[int(max(0, y - half)) : int(y + half) + 1, int(max(0, w[0] / PT - 3)) : int(w[1] / PT + 4)] = 0
    out = []
    usual = float(np.median([w[3] for w in words])) / PT if words else 20.0
    for g in grids:
        for *_, (x0, y0, x1, y1) in g.cells:
            a, b, c, d = int(x0 / PT) + 6, int(y0 / PT) + 6, int(x1 / PT) - 5, int(y1 / PT) - 5
            if c - a < 8 or d - b < 8:
                continue
            joined = cv2.morphologyEx(ink[b:d, a:c], cv2.MORPH_CLOSE, np.ones((5, int(usual / 2)), np.uint8))
            for x, y, w, h, _ in cv2.connectedComponentsWithStats(joined)[2][1:]:
                amount = np.count_nonzero(ink[b + y : b + y + h, a + x : a + x + w])
                if amount < 12 or h > 2.2 * usual or x == 0 or y == 0 or x + w == c - a or y + h == d - b:
                    continue
                if h <= 0.3 * usual and 0.25 * usual < w < 1.2 * usual:
                    text, score = "-", 0.9
                elif (sign := _sign(ink[b + y : b + y + h, a + x : a + x + w].copy())) and not any(
                    abs(v[2] / PT - b - y - h / 2) < usual / 2 and 0 <= a + x - v[1] / PT + 4 < usual / 2 for v in words
                ):  # at the end of a word it is a letter
                    text, score = sign, 0.9
                elif h < 0.45 * usual:
                    continue
                else:
                    piece = clean[max(0, b + y - 4) : b + y + h + 4, max(0, a + x - 4) : a + x + w + 4]
                    read = engine(piece, use_det=False, use_cls=False)
                    if not read.txts or not read.txts[0].strip() or read.scores[0] < 0.6:
                        continue
                    text, score = read.txts[0], read.scores[0]
                out.append([(a + x) * PT, (a + x + w) * PT, (b + y + h / 2) * PT, usual * PT, text, score, []])
    return out


def _runs_on(gray: np.ndarray, x: int, y: int, w: int, h: int, flat: bool) -> bool:
    """A drawn line, also a dotted one, is dark all along, with paper beside it. A row of letters is not."""
    if not flat:
        gray, x, y, w, h = gray.T, y, x, h, w
    top = min(y, 7)
    strip = np.ascontiguousarray(gray[y - top : y + h + 7, max(0, x) : x + w])
    soft = cv2.blur(strip, (9, 1)).astype(int)
    line, sides = soft[top : top + h].min(0), [soft[: max(1, top - 2)], soft[top + h + 2 :]]
    sides = [v for v in sides if len(v)]
    dark = np.max([v.max(0) for v in sides], axis=0) - line
    written = []
    for v in sides:
        paper = cv2.morphologyEx(v.max(0).astype(np.uint8)[None], cv2.MORPH_CLOSE, np.ones((1, 41), np.uint8))[0]
        paper = paper.astype(int)  # without the letters, but with the shading of a cell
        written.append(np.mean(paper - v.min(0) > 30))
    fine = cv2.blur(strip, (3, 1)).astype(int)[top : top + h].min(0)
    gaps = np.mean(line + dark - fine < 0.5 * np.median(dark))  # between letters, or dots
    even, few, many = (0.3, 0.5, 0.9) if w > 500 and gaps < 0.08 else (0.3, 0.3, 0.6) if not flat else (0.5, 0.2, 0.4)
    if flat and w <= 500 and gaps > 0.05:
        many = 0.15  # a word, unless it stands clear of all writing
    return bool(np.percentile(dark, 8) > max(5, even * np.median(dark)) and min(written) < few and max(written) < many)


def _faint(gray: np.ndarray, flat: bool) -> np.ndarray:
    """Thin grey lines, which a threshold for letters misses: averaged along their length the noise is gone."""
    size, long = ((31, 1), (100, 1)) if flat else ((1, 25), (1, 60))
    soft = cv2.blur(gray, size)
    around = cv2.morphologyEx(soft, cv2.MORPH_CLOSE, np.ones((9, 1) if flat else (1, 9), np.uint8))
    line = (cv2.subtract(around, soft) > 7).astype(np.uint8)
    line = cv2.morphologyEx(line, cv2.MORPH_OPEN, np.ones(long[::-1], np.uint8))
    found = cv2.connectedComponentsWithStats(line)[2][1:]
    k = 0 if flat else 1
    found[:, k] += 10  # the average reaches past the ends
    found[:, k + 2] -= 20
    return found


def _rows(words: list[list]) -> list[list[list]]:
    """Pieces of text as lines, from left to right: letters set far apart never stand at the same height."""
    rows: list[list[list]] = []
    for w in sorted(words, key=lambda w: w[2]):
        near = [r for r in rows[-3:] if abs(np.mean([v[2] for v in r]) - w[2]) < 0.5 * min(w[3], r[-1][3])]
        if near:
            near[-1].append(w)
        else:
            rows.append([w])
    return [sorted(r) for r in rows]


def _minus(piece: np.ndarray, text: str) -> str:
    """△ before a number is a minus in Korean tables, and OCR often leaves it out: look for the triangle itself."""
    text = re.sub(r"[∆Δ△]\(?(?=\d)", "△", text)
    if re.fullmatch(r"△?[\d.,]+%?\)", text):
        text = "(" + text  # a number that only closes its bracket
    if not re.fullmatch(r"\(?[\d.,]+%?\)?%?", text) or not piece.size:
        return text
    ink = cv2.threshold(piece, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    start = np.argwhere(ink.any(0)).min(initial=0)
    for c in cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0]:  # holes too: "(" may touch the triangle
        x, y = c[:, 0, 0], c[:, 0, 1]
        wide, high = np.ptp(x) + 1, np.ptp(y) + 1
        if high < 0.25 * len(piece) or (x.min() + x.max()) / 2 > start + 1.1 * len(piece):
            continue
        base, top = x[y >= y.max() - 1], x[y <= y.min() + 1]
        full = cv2.contourArea(cv2.convexHull(c)) / (wide * high / 2)
        if (
            0.75 < wide / high < 1.7
            and np.ptp(base) > 0.7 * wide
            and 0.7 < full < 1.3
            and abs(top.mean() - (x.min() + x.max()) / 2) < 0.15 * wide
        ):
            return "(△" + text[1:] if text[0] == "(" else "△" + text
    return text


def read_scan(page: np.ndarray, engine, regions) -> list[dict]:
    """page: BGR at DPI. engine: RapidOCR. regions(page) gives (name, left, top, right, bottom) in reading order."""
    page = straight(page)
    hs, vs, clean = drawn_lines(page)
    grids = [g for g in (_grid(*group) for group in _groups(hs, vs)) if g and len(g.cells) > 1]
    grids.sort(key=lambda g: (g.box[2] - g.box[0]) * (g.box[3] - g.box[1]))
    areas = regions(page)
    ticks = _ticks(clean)
    found = engine(clean, use_det=True, use_cls=False, use_rec=True, return_single_char_box=True, return_word_box=True)
    gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
    words = (
        []
        if found.boxes is None
        else [
            w
            for box, text, score, parts in zip(
                np.asarray(found.boxes), found.txts, found.scores, found.word_results, strict=True
            )
            for w in _pieces(box, text, score, parts, gray, vs)
        ]
    )
    for w in words:
        _again(w, clean, engine)
    for name, x0, y0, x1, y1 in areas:  # a table without lines
        box = (x0 * PT, y0 * PT, x1 * PT, y1 * PT)
        middle = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        if name == "table" and not any(
            g.box[0] < middle[0] < g.box[2] and g.box[1] < middle[1] < g.box[3] for g in grids
        ):
            inside = [w for w in words if box[0] <= (w[0] + w[1]) / 2 <= box[2] and box[1] <= w[2] <= box[3]]
            parted = _parted(inside)
            words = [w for w in words if w not in inside] + parted
            grids += _open_grids([w[:6] for w in parted], hs)
    words += _missed(words, grids, clean, engine) + ticks
    for w in words:
        w[4] = re.sub(r"[∆Δ△]\(?(?=\d)", "△", w[4])
    scores: dict[int, float] = {}
    texts: dict[int, list] = {}
    held: dict[tuple[int, int], list] = {}
    for w in sorted(words, key=lambda w: (w[2], w[0])):
        place = _place(grids, (w[0] + w[1]) / 2, w[2])
        if place:
            n, cell = place
            held.setdefault((n, cell), []).append(w)
            scores[-1 - n] = min(w[5], scores.get(-1 - n, 1))
            continue
        if w[4] == "☐":
            w[4] = "□"  # outside a table it is a bullet
        x, y = (w[0] + w[1]) / 2 / PT, w[2] / PT
        near = [max(a - x, 0, x - c) + max(b - y, 0, y - d) for _, a, b, c, d in areas]
        k = near.index(min(near)) if near else 0
        texts.setdefault(k, []).append(w)
        scores[k] = min(w[5], scores.get(k, 1))
    for (n, cell), ws in held.items():
        ws = _stacked(ws, clean, engine)
        grids[n].text[cell] = [(c, row[0][2]) for row in _rows(ws) for w in row for c in w[4] + " "]
    for n, g in enumerate(grids):  # the detector passes over single letters set far apart, "-" and "1"
        for k, cell in enumerate(g.cells):
            a, b, c, d = (int(v / PT) for v in cell[4])
            inner = gray[b + 5 : d - 4, a + 5 : c - 4]
            if k in g.text or not inner.size or d - b > 90:
                continue
            ink = np.argwhere(inner < min(140, np.median(inner) - 60))
            if len(ink) < 12:
                continue
            (y0, x0), (y1, x1) = ink.min(0), ink.max(0)
            piece = clean[max(0, b + y0 - 3) : b + y1 + 14, max(0, a + x0 - 3) : a + x1 + 14]
            read = engine(piece, use_det=False, use_cls=False)
            if read.txts and read.txts[0].strip() and read.scores[0] > 0.5:
                g.text[k] = [(ch, (b + d) / 2 * PT) for ch in read.txts[0]]
                scores[-1 - n] = min(read.scores[0], scores.get(-1 - n, 1))
    out: list[tuple[float, dict]] = []
    for k, ws in texts.items():
        kind = "heading" if areas and "title" in areas[k][0] else "paragraph"
        extra = {"level": 2} if kind == "heading" else {}
        text = " ".join(w[4] for row in _rows(ws) for w in row)
        out.append((k, {"kind": kind, "text": text, "cells": [], "ocr": scores[k], **extra}))
    for n, g in enumerate(grids):
        if g.text:
            y = (g.box[1] + g.box[3]) / 2 / PT
            x = (g.box[0] + g.box[2]) / 2 / PT
            near = [max(a - x, 0, x - c) + max(b - y, 0, y - d) for _, a, b, c, d in areas]
            out.append(
                (
                    (near.index(min(near)) if near else 0) + 0.5,
                    {"kind": "table", "text": "", "cells": _filled(g), "ocr": scores[-1 - n]},
                )
            )
    for k, (name, x0, y0, x1, y1) in enumerate(areas):
        if name in ("image", "chart", "seal"):  # to the vision model, rule 4.2
            cut = cv2.imencode(".png", page[y0:y1, x0:x1])[1].tobytes()
            out.append((k + 0.2, {"kind": "picture", "text": name, "cells": [], "picture": cut}))
    return [b for _, b in sorted(out, key=lambda o: o[0])]
