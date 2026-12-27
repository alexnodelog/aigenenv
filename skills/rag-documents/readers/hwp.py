from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

from hwpx import HwpxDocument

_AROUND = {
    "footNote": "footnote",
    "endNote": "footnote",
    "header": "header",
    "footer": "footer",
    "drawText": "text box",
    "hiddenComment": "comment",
    "caption": "caption",
}
_NOT_READ = {"ole", "chart", "video", "textart"}


@dataclass
class HwpBlock:
    kind: str  # paragraph, table, equation, picture, or a value of _AROUND
    paragraph: int  # number of the top-level paragraph, counted over the document
    text: str = ""
    cells: list[tuple[int, int, int, int, str]] = field(default_factory=list)  # row, column, spans, text
    picture: bytes = b""


def read_hwp(data: bytes) -> tuple[list[HwpBlock], Counter[str]]:
    """The blocks of an HWP 5 or HWPX file in reading order, and what could not be read."""
    document = HwpxDocument.open(data)
    unread: Counter[str] = Counter()
    if (report := document.conversion_report) is not None:
        for lost in (report.unconverted, report.dropped, report.damaged):
            unread.update(dict(lost))
    pictures = {
        name.rsplit("/", 1)[-1].rsplit(".", 1)[0]: name
        for name in document.package.part_names()
        if name.startswith("BinData/")
    }
    blocks: list[HwpBlock] = []
    number = 0
    for section in document.sections:
        for paragraph in section.element:
            if _name(paragraph) == "p":
                number += 1
                blocks += _paragraph(paragraph, "paragraph", number, document, pictures, unread)
    return blocks, unread


def _name(element) -> str:
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def _letters(element) -> str:
    """The text of one run: a tab, a line break or a fixed space stands in it as an element of its own."""
    return (element.text or "") + "".join(
        (" " if _name(e) in ("tab", "lineBreak", "nbSpace", "fwSpace") else "") + "".join(e.itertext()) + (e.tail or "")
        for e in element
    )


def _in_line(box) -> bool:
    place = next((e for e in box.getparent() if _name(e) == "pos"), None)
    return place is not None and place.get("treatAsChar") == "1" and sum(_name(e) == "p" for e in box.iter()) == 1


def _paragraph(paragraph, kind, number, document, pictures, unread) -> Iterator[HwpBlock]:
    text: list[str] = []
    inside: list[HwpBlock] = []

    def walk(element) -> None:
        name = _name(element)
        if name == "t":
            text.append(_letters(element))
        elif name == "compose":  # characters drawn over each other
            text.append(element.get("composeText", ""))
        elif name == "dutmal":  # a word with a small note above it
            words = [e.text for e in element if _name(e) in ("mainText", "subText") and e.text]
            text.append(words[0] + "".join(f"({word})" for word in words[1:]) if words else "")
        elif name in ("checkBtn", "radioBtn"):  # a form's answers are here, not in the text
            text.append(
                ("☑" if element.get("value") == "CHECKED" else "☐")
                + element.get("caption", "").replace("&&", "&")
                + " "
            )
        elif name == "comboBox":
            text.append(element.get("selectedValue", ""))
        elif name == "edit":
            text.append("".join(e.text or "" for e in element if _name(e) == "text"))
        elif name == "tbl":
            inside.extend(_table(element, number, document, pictures, unread))
        elif name == "equation":
            script = next((e.text or "" for e in element.iter() if _name(e) == "script"), "")
            inside.append(HwpBlock("equation", number, script))
        elif name == "pic":
            image = next((e for e in element.iter() if _name(e) == "img"), None)
            part = pictures.get(image.get("binaryItemIDRef", "")) if image is not None else None
            if part is None:
                unread["picture"] += 1
            else:
                inside.append(HwpBlock("picture", number, picture=document.package.read(part)))
            for child in element:
                if _name(child) == "caption":
                    walk(child)
        elif name == "drawText" and _in_line(element):  # a boxed word is part of its sentence
            text.extend(_letters(part) for part in element.iter() if _name(part) == "t")
        elif name in _AROUND:
            for part in element.iter():
                if _name(part) == "subList":
                    for child in part:
                        inside.extend(_paragraph(child, _AROUND[name], number, document, pictures, unread))
                    break
        else:
            if name in _NOT_READ:
                unread[name] += 1
            for child in element:
                walk(child)

    for run in paragraph:
        walk(run)
    if joined := "".join(text).strip():
        yield HwpBlock(kind, number, joined)
    yield from inside


def _table(table, number, document, pictures, unread) -> Iterator[HwpBlock]:
    block, nested, row_number = HwpBlock("table", number), [], -1
    for row in table:
        row_number += _name(row) == "tr"
        if _name(row) == "caption":
            for paragraph in row.iter():
                if _name(paragraph) == "p":
                    nested.extend(_paragraph(paragraph, "caption", number, document, pictures, unread))
        cells = [cell for cell in row if _name(cell) == "tc"] if _name(row) == "tr" else []
        for order, cell in enumerate(cells):
            part = {_name(child): child for child in cell}
            lines = []
            for paragraph in part.get("subList", ()):
                for found in _paragraph(paragraph, "paragraph", number, document, pictures, unread):
                    if found.kind == "paragraph":
                        lines.append(found.text)
                    else:
                        nested.append(found)
            place, span = part.get("cellAddr", {}), part.get("cellSpan", {})
            block.cells.append(
                (
                    int(place.get("rowAddr", row_number)),
                    int(place.get("colAddr", order)),
                    int(span.get("rowSpan", 1)),
                    int(span.get("colSpan", 1)),
                    "\n".join(lines),
                )
            )
    yield block
    yield from nested


def convert_old(data: bytes) -> bytes:
    """HWP 3 and distribution files as HWPX bytes, for read_hwp. Pictures may be lost."""
    import rhwp

    return rhwp.Document.from_bytes(data).to_hwpx_bytes()
