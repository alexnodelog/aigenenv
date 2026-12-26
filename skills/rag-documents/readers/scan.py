"""A picture of a page -> blocks: layout regions, OCR, and tables from the lines in the picture."""

import re

import cv2
import numpy as np

from .pdf import _filled, _grid, _groups, _open_grids, _place

DPI = 200
PT = 72 / DPI


def straight(page: np.ndarray) -> np.ndarray:
    """The page turned back by the angle of its long lines, or of its lines of text."""
    ink = cv2.threshold(cv2.cvtColor(page, cv2.COLOR_BGR2GRAY), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    joined = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 40), np.uint8))
    lines = cv2.HoughLinesP(joined, 1, np.pi / 1800, 300, minLineLength=page.shape[1] // 4, maxLineGap=20)
    if lines is None:
        return page
    angles = [np.degrees(np.arctan2(d - b, c - a)) for a, b, c, d in np.reshape(lines, (-1, 4))]
    flat = [a for a in angles if abs(a) < 5]
    angle = float(np.median(flat)) if flat else 0.0
    if abs(angle) < 0.1:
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
        for x, y, w, h, _ in cv2.connectedComponentsWithStats(lines)[2][1:]:
            thick, middle = (h, y + h / 2) if flat else (w, x + w / 2)
            a, b = (x, x + w) if flat else (y, y + h)
            if thick > 9:  # a letter or a shaded field
                continue
            above, below = ink[max(0, y - 5) : max(1, y - 3), x : x + w], ink[y + h + 3 : y + h + 5, x : x + w]
            if flat and (above.mean() > 45 or below.mean() > 45):
                continue  # the feet of a row of letters: a drawn line has empty paper above and below
            if not flat and not all(
                any(abs(m - end) < 9 and p - 9 < middle < q + 9 for m, p, q in found[0]) for end in (a, b)
            ):
                continue  # a stroke of a letter: a line between columns runs from one horizontal line to another
            found[-1].append((middle, a, b))
            kept[-1].append((x, y, w, h))
    whole = [sum(b - a for m, a, b in found[1] if abs(m - middle) < 6) > 60 for middle, _, _ in found[1]]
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


def _pieces(box, text: str, score: float, parts, gray: np.ndarray) -> list[list]:
    """One line of the OCR in points: [left, right, middle, height, text, score], cut at a gap between two cells."""
    high = 0.8 * np.ptp(box[:, 1])
    pieces: list[list] = []
    for word, _, place in parts:
        a, b = min(p[0] for p in place), max(p[0] for p in place)
        if pieces and a - pieces[-1][1] < 1.1 * high:
            pieces[-1][2] += (" " if a - pieces[-1][1] > 0.25 * high else "") + word
            pieces[-1][1] = b
        else:
            pieces.append([a, b, word])
    if len(pieces) < 2:
        pieces = [[box[:, 0].min(), box[:, 0].max(), text]]
    y0, y1 = int(max(0, box[:, 1].min())), int(box[:, 1].max()) + 1
    return [
        [a * PT, b * PT, box[:, 1].mean() * PT, high * PT, _minus(gray[y0:y1, int(max(0, a)) : int(b) + 1], t), score]
        for a, b, t in pieces
    ]


def _minus(piece: np.ndarray, text: str) -> str:
    """△ before a number is a minus in Korean tables, and OCR often leaves it out: look for the triangle itself."""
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
    found = engine(clean, use_det=True, use_cls=False, use_rec=True, return_word_box=True)
    gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
    words = (
        []
        if found.boxes is None
        else [
            w
            for box, text, score, parts in zip(
                np.asarray(found.boxes), found.txts, found.scores, found.word_results, strict=True
            )
            for w in _pieces(box, text, score, parts, gray)
        ]
    )
    for name, x0, y0, x1, y1 in areas:  # a table without lines
        box = (x0 * PT, y0 * PT, x1 * PT, y1 * PT)
        middle = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        if name == "table" and not any(
            g.box[0] < middle[0] < g.box[2] and g.box[1] < middle[1] < g.box[3] for g in grids
        ):
            inside = [w for w in words if box[0] <= (w[0] + w[1]) / 2 <= box[2] and box[1] <= w[2] <= box[3]]
            grids += _open_grids(inside, hs)
    scores: dict[int, float] = {}
    texts: dict[int, list] = {}
    for w in sorted(words, key=lambda w: (w[2], w[0])):
        place = _place(grids, (w[0] + w[1]) / 2, w[2])
        if place:
            n, cell = place
            grids[n].text.setdefault(cell, []).extend([*((c, w[2]) for c in w[4]), (" ", 0.0)])
            scores[-1 - n] = min(w[5], scores.get(-1 - n, 1))
            continue
        x, y = (w[0] + w[1]) / 2 / PT, w[2] / PT
        near = [max(a - x, 0, x - c) + max(b - y, 0, y - d) for _, a, b, c, d in areas]
        k = near.index(min(near)) if near else 0
        texts.setdefault(k, []).append(w)
        scores[k] = min(w[5], scores.get(k, 1))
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
        lines: list[list] = []
        for w in ws:
            if lines and abs(lines[-1][-1][2] - w[2]) < 0.5 * w[3]:
                lines[-1].append(w)
            else:
                lines.append([w])
        text = " ".join(w[4] for line in lines for w in sorted(line))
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
