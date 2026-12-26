"""DOCX, XLSX and PPTX -> blocks in reading order, with merged cells, footnotes, text boxes and pictures."""

import datetime
import io
import re
from collections import Counter

import docx
import openpyxl
import pptx
from openpyxl.cell.cell import MergedCell
from pptx.enum.shapes import MSO_SHAPE_TYPE

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"


def _block(kind: str, text: str = "", **more) -> dict:
    return {"kind": kind, "text": text, "cells": [], **more}


# --- DOCX


def read_docx(data: bytes) -> tuple[list[dict], Counter[str]]:
    document = docx.Document(io.BytesIO(data))
    reader = _Word(document)
    blocks: list[dict] = []
    for number, element in enumerate(document.element.body, 1):
        blocks += [{**b, "paragraph": number} for b in reader.read(element)]
    seen = set()
    for section in document.sections:
        for kind, part in (("header", section.header), ("footer", section.footer)):
            text = " ".join(p.text for p in part.paragraphs if p.text.strip())
            if text and not part.is_linked_to_previous and text not in seen:
                seen.add(text)
                blocks.append(_block(kind, text))
    return blocks, reader.unread


class _Word:
    def __init__(self, document) -> None:
        self.document, self.unread = document, Counter()
        self.styles = {s.style_id: s for s in document.styles}
        self.notes: dict[tuple[str, str], str] = {}
        for rel in document.part.rels.values():
            for name in ("footnotes", "endnotes"):
                if rel.reltype.endswith("/" + name):
                    from lxml import etree

                    safe = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
                    for note in etree.fromstring(rel.target_part.blob, safe):
                        text = "".join(t.text or "" for t in note.iter(W + "t")).strip()
                        self.notes[name[:-1], note.get(W + "id")] = text

    def read(self, element) -> list[dict]:
        name = element.tag.removeprefix(W) if isinstance(element.tag, str) else ""
        if name == "p":
            return self.paragraph(element)
        if name == "tbl":
            return self.table(element)
        if name in ("sdt", "sdtContent", "customXml", "ins", "smartTag"):  # wrappers around the real content
            return [b for child in element for b in self.read(child)]
        return []

    def level(self, p) -> int | None:
        """The outline level: of the paragraph itself, or of its style or the styles that one is based on."""
        outline = p.find(f"{W}pPr/{W}outlineLvl")
        style = p.find(f"{W}pPr/{W}pStyle")
        style = self.styles.get(style.get(W + "val")) if style is not None else None
        while outline is None and style is not None:
            if style.name == "Title":
                return 1
            outline = style.element.find(f"{W}pPr/{W}outlineLvl")
            style = style.base_style
        value = int(outline.get(W + "val")) if outline is not None else 9
        return value + 1 if value < 9 else None

    def paragraph(self, p) -> list[dict]:
        text: list[str] = []
        after: list[dict] = []

        def walk(e) -> None:
            name = e.tag if isinstance(e.tag, str) else ""
            if name == W + "t":
                text.append(e.text or "")
            elif name in (W + "tab", W + "br", W + "cr"):
                text.append(" ")
            elif name in (W + "footnoteReference", W + "endnoteReference"):
                if note := self.notes.get((name.removeprefix(W)[:-9], e.get(W + "id"))):
                    after.append(_block("footnote", note))
            elif name == W14 + "checkbox":
                on = e.find(W14 + "checked")
                text.append("☑" if on is not None and on.get(W14 + "val") in ("1", "true") else "☐")
            elif name == W + "sdt" and next(e.iter(W14 + "checkbox"), None) is not None:
                walk(next(e.iter(W14 + "checkbox")))
            elif name == W + "txbxContent":
                after.extend(
                    b | {"kind": "text box" if b["kind"] == "paragraph" else b["kind"]}
                    for child in e
                    for b in self.read(child)
                )
            elif name.endswith("}Fallback") or name in (W + "del", W + "moveFrom", W + "pPr", W + "tabs"):
                pass  # the second copy of a text box, and text that was deleted
            elif name.endswith(("}blip", "}imagedata")):
                rid = next((v for k, v in e.attrib.items() if k.endswith(("}embed", "relationships}id"))), None)
                if rid in self.document.part.related_parts:
                    after.append(_block("picture", picture=self.document.part.related_parts[rid].blob))
                else:
                    self.unread["picture"] += 1
            elif name.endswith("}oMath"):
                after.append(_block("equation", "".join(t.text or "" for t in e.iter() if str(t.tag).endswith("}t"))))
            elif name.endswith("}chart") or name.endswith("}OLEObject"):
                self.unread[name.rsplit("}", 1)[-1]] += 1
            else:
                for child in e:
                    walk(child)

        for child in p:
            walk(child)
        joined = " ".join("".join(text).split())
        level = self.level(p)
        kind = "heading" if level else "list item" if p.find(f"{W}pPr/{W}numPr") is not None else "paragraph"
        first = [_block(kind, joined, **({"level": level} if level else {}))] if joined else []
        return first + after

    def table(self, tbl) -> list[dict]:
        cells: list[list] = []
        open_: dict[int, list] = {}  # column -> the cell that goes on downwards
        inside: list[dict] = []
        rows = [r for r in tbl.iter(W + "tr") if next(r.iterancestors(W + "tbl")) is tbl]
        for r, row in enumerate(rows):
            before = row.find(f"{W}trPr/{W}gridBefore")
            c = int(before.get(W + "val")) if before is not None else 0
            for tc in (x for x in row.iter(W + "tc") if next(x.iterancestors(W + "tr")) is row):
                span, merge = tc.find(f"{W}tcPr/{W}gridSpan"), tc.find(f"{W}tcPr/{W}vMerge")
                wide = int(span.get(W + "val")) if span is not None else 1
                if merge is not None and merge.get(W + "val") != "restart" and c in open_:
                    open_[c][2] += 1
                else:
                    found = [b for child in tc for b in self.read(child)]
                    lines = [b["text"] for b in found if b["kind"] in ("paragraph", "heading", "list item")]
                    inside += [b for b in found if b["kind"] not in ("paragraph", "heading", "list item")]
                    cells.append([r, c, 1, wide, "\n".join(lines)])
                    open_[c] = cells[-1]
                c += wide
        return [_block("table") | {"cells": [tuple(x) for x in cells]}, *inside]


# --- XLSX


def read_xlsx(data: bytes) -> tuple[list[dict], Counter[str]]:
    values = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    formulas = openpyxl.load_workbook(io.BytesIO(data))
    blocks: list[dict] = []
    unread: Counter[str] = Counter()
    for sheet in values.worksheets:
        kept: dict[tuple[int, int], tuple[int, int, int, int, str]] = {}
        spans = {
            (m.min_row, m.min_col): (m.max_row - m.min_row + 1, m.max_col - m.min_col + 1)
            for m in sheet.merged_cells.ranges
        }
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell, MergedCell):
                    continue
                if cell.value is None:
                    formula = formulas[sheet.title].cell(cell.row, cell.column).value
                    if isinstance(formula, str) and formula.startswith("="):
                        unread["formula without a saved result"] += 1
                    continue
                high, wide = spans.get((cell.row, cell.column), (1, 1))
                kept[cell.row, cell.column] = (cell.row, cell.column, high, wide, shown(cell))
                if cell.comment:
                    blocks.append(_block("comment", cell.comment.text, sheet=sheet.title, cell=cell.coordinate))
        blocks += [b | {"sheet": sheet.title, "hidden": sheet.sheet_state != "visible"} for b in _islands(kept)]
        unread["chart"] += len(sheet._charts)
        for picture in sheet._images:
            blocks.append(_block("picture", picture=picture._data(), sheet=sheet.title))
    return blocks, +unread


def shown(cell) -> str:
    """The value as the person sees it: dates, per cent and thousands."""
    value, form = cell.value, (cell.number_format or "").split(";")[0]
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d" if value.time() == datetime.time() else "%Y-%m-%d %H:%M")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        places = len(m[1]) if (m := re.search(r"\.(0+)", form)) else 0
        if "%" in form:
            return f"{value * 100:.{places}f}%"
        if "#,##0" in form:
            return f"{value:,.{places}f}"
        return f"{value:.{places}f}" if places else f"{value:.15g}"
    return str(value)


def _islands(kept: dict) -> list[dict]:
    """One sheet often holds several tables, set apart by an empty row. A row with one text alone is its title."""
    rows = sorted({r + n for (r, _), cell in kept.items() for n in range(cell[2])})
    parts: list[list[int]] = []
    for r in rows:
        if parts and r == parts[-1][-1] + 1:
            parts[-1].append(r)
        else:
            parts.append([r])
    blocks = []
    for part in parts:
        cells = sorted(c for (r, _), c in kept.items() if part[0] <= r <= part[-1])
        while cells and sum(c[0] == cells[0][0] for c in cells) == 1 and cells[0][2] == 1:
            r, c, _, _, text = cells.pop(0)
            blocks.append(_block("paragraph", text, row=r, column=c))
        if cells:
            top, left = cells[0][0], min(c[1] for c in cells)
            blocks.append(
                _block("table", row=top, column=left)
                | {"cells": [(r - top, c - left, high, wide, text) for r, c, high, wide, text in cells]}
            )
    return blocks


# --- PPTX


def read_pptx(data: bytes) -> tuple[list[dict], Counter[str]]:
    blocks: list[dict] = []
    unread: Counter[str] = Counter()

    def read(shapes, title) -> None:
        shapes = [s for s in shapes if title is None or s.shape_id != title.shape_id]
        for shape in sorted(shapes, key=lambda s: (round((s.top or 0) / 360000), s.left or 0)):  # 1 cm is one line
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                read(shape.shapes, title)
            elif getattr(shape, "has_table", False) and shape.has_table:
                cells = [
                    (
                        r,
                        c,
                        cell.span_height if cell.is_merge_origin else 1,
                        cell.span_width if cell.is_merge_origin else 1,
                        cell.text_frame.text,
                    )
                    for r, row in enumerate(shape.table.rows)
                    for c, cell in enumerate(row.cells)
                    if not cell.is_spanned
                ]
                blocks.append(_block("table") | {"cells": cells})
            elif getattr(shape, "has_chart", False) and shape.has_chart:
                plot = shape.chart.plots[0]
                names = [str(c) for c in plot.categories]
                cells = [(0, n, 1, 1, name) for n, name in enumerate(names, 1)]
                for r, series in enumerate(plot.series, 1):
                    cells += [
                        (r, 0, 1, 1, series.name),
                        *((r, n, 1, 1, f"{v:.15g}") for n, v in enumerate(series.values, 1) if v is not None),
                    ]
                blocks.append(_block("table") | {"cells": cells})
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                blocks.append(_block("picture", picture=shape.image.blob))
            elif shape.has_text_frame:
                blocks.extend(
                    _block("list item" if p.level else "paragraph", p.text.strip())
                    for p in shape.text_frame.paragraphs
                    if p.text.strip()
                )
            else:
                unread[str(shape.shape_type).split(" ")[0].lower()] += 1

    for number, slide in enumerate(pptx.Presentation(io.BytesIO(data)).slides, 1):
        start, title = len(blocks), slide.shapes.title
        if title is not None and title.text_frame.text.strip():
            blocks.append(_block("heading", " ".join(title.text_frame.text.split()), level=1))
        read(slide.shapes, title)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            blocks.append(_block("footnote", slide.notes_slide.notes_text_frame.text.strip()))
        for b in blocks[start:]:
            b["slide"] = number
    return blocks, unread
