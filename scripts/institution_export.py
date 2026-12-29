# /// script
# requires-python = ">=3.12"
# dependencies = ["python-docx==1.2.0", "python-hwpx==7.4.0", "openpyxl", "pillow"]
# ///
"""도입 폴더의 문서를 만든다. 표가 전부인 문서(file: excel)는 XLSX로, 나머지는 DOCX와 HWPX로. 기관 값과 그림을 넣는다.

    uv run .aigenenv/scripts/institution_export.py <도입 폴더> [--only 이름]
"""

import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path

os.environ["HWPX_NO_UPDATE_CHECK"] = "1"

from docx import Document  # noqa: E402
from docx.enum.section import WD_ORIENT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Mm, Pt, RGBColor  # noqa: E402
from hwpx import HwpxDocument  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

FONT = "맑은 고딕"
FONT_FILES = ("C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/truetype/nanum/NanumGothic.ttf")
HWP = 283.465  # HWPUNIT per mm


def blocks(text: str, given: dict) -> list[dict]:
    """양식이 쓰는 Markdown만 읽는다: 제목, 문단, 목록, 표, 그림, 코드."""
    text = re.sub(r"<!-- (?:채움: \w+ \w+|끝) -->", "", text)
    text = re.sub(r"<!-- 씀: .*? -->", "[아직 쓰지 않음]", text, flags=re.S)
    text = re.sub(r"\[기관: ([^\]]+)\]", lambda m: given.get(m[1]) or f"[기관 확인 필요: {m[1]}]", text).replace("[기관 기록]", "")
    found, code, rows = [], None, []
    for line in [*text.splitlines(), ""]:
        if line.startswith("```"):
            code = [] if code is None else found.append({"kind": "code", "text": "\n".join(code)})
            continue
        if code is not None:
            code.append(line)
            continue
        if line.startswith("|"):
            cells = [plain(c.replace("\\|", "|").strip()) for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                rows.append(cells)
            continue
        if rows:
            found.append({"kind": "table", "rows": rows})
            rows = []
        if m := re.match(r"(#+) (.*)", line):
            found.append({"kind": "heading", "level": len(m[1]), "text": plain(m[2])})
        elif m := re.match(r"!\[(.*?)\]\((.*?)\)", line):
            found.append({"kind": "picture", "path": m[2]})
        elif line.strip():
            found.append({"kind": "text", "text": plain(re.sub(r"^- ", "• ", line))})
    return found


def plain(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*|`([^`]+)`", lambda m: m[1] or m[2], text)


def units(text: str) -> int:
    return max((sum(2 if ord(ch) > 0x1100 else 1 for ch in line) for line in text.split("\n")), default=0)


def weights(rows: list[list[str]], total: float) -> list[float]:
    """칸 너비. 머리글이 한 줄에 들어갈 만큼은 주고, 나머지를 내용 길이대로 나눈다."""
    longest = []
    for c in range(len(rows[0])):
        values = [row[c] for row in rows]
        word = max(units(w) for v in values for w in v.split() or [""])
        short = max((units(v) for v in values if units(v) <= 12), default=0)
        longest.append(min(60, max(word + 2, short + 2, max(map(units, values)) * 0.7, 5)))
    return [total * n / sum(longest) for n in longest]


def levels(names: list[str], lines: list[list[str]]) -> dict[str, int]:
    """화살표가 늘 아래에서 위로(ERD) 또는 위에서 아래로(구성도) 가도록 줄을 정한다. 서로 가리키면 그 자리에서 멈춘다."""
    level = dict.fromkeys(names, 0)
    for _ in names:
        for a, b, _said in lines:
            if a != b and level[b] <= level[a] < len(names) - 1:
                level[b] = level[a] + 1
    return level


def crosses(start: tuple, end: tuple, box: tuple) -> bool:
    steps = 200
    return any(box[0] - 8 < start[0] + (end[0] - start[0]) * i / steps < box[2] + 8 and box[1] - 8 < start[1] + (end[1] - start[1]) * i / steps < box[3] + 8 for i in range(steps + 1))


def draw(source: Path) -> None:
    file = next((f for f in FONT_FILES if Path(f).exists()), None)
    if not file:
        sys.exit("한글 글꼴을 찾지 못해 그림을 그릴 수 없다")
    font = ImageFont.truetype(file, 26)
    data = json.loads(source.read_text(encoding="utf-8"))
    boxes, lines, erd = data["boxes"], data["lines"], source.stem.startswith("erd_")
    level = levels(list(boxes), lines)
    if erd:
        level = {name: max(level.values()) - n for name, n in level.items()}
    places, y, gap = {}, 60, 60
    for row in sorted(set(level.values())):
        x, tallest = 60, 0
        for name in (n for n in boxes if level[n] == row):
            wide = int(max(font.getlength(s) for s in [name, *boxes[name]])) + 48
            high = 60 + 38 * len(boxes[name]) + (14 if boxes[name] else 0)
            if x > 60 and x + wide > 2400:
                x, y, tallest = 60, y + tallest + gap, 0
            places[name] = (x, y, x + wide, y + high)
            x, tallest = x + wide + gap, max(tallest, high)
        y += tallest + 140
    edge = max(p[2] for p in places.values())
    outside = [line for line in lines if line[0] != line[1]]
    picture = Image.new("RGB", (edge + 60 + 40 * len(outside), y - 80), "white")
    pen = ImageDraw.Draw(picture)
    lane, leaving, arriving = edge + 40, dict.fromkeys(boxes, 0), dict.fromkeys(boxes, 0)
    for a, b, said in outside:
        p, q = places[a], places[b]
        leaving[a] += 1
        arriving[b] += 1
        x0 = p[0] + (p[2] - p[0]) * leaving[a] // (1 + sum(k[0] == a for k in outside))
        x1 = q[0] + (q[2] - q[0]) * arriving[b] // (1 + sum(k[1] == b for k in outside))
        path = [(x0, p[1] if p[1] > q[1] else p[3]), (x1, q[3] if p[1] > q[1] else q[1])]
        if p[1] == q[1] or any(crosses(*path, box) for name, box in places.items() if name not in (a, b)):
            path = [(p[2], p[1] + 28), (lane, p[1] + 28), (lane, q[1] + 28), (q[2], q[1] + 28)]
            lane += 40
        pen.line(path, fill="#333333", width=3)
        (sx, sy), (ex, ey) = path[-2:]
        size = max(1, ((ex - sx) ** 2 + (ey - sy) ** 2) ** 0.5)
        ux, uy = (ex - sx) / size, (ey - sy) / size
        pen.polygon([(ex, ey), (ex - 18 * ux + 9 * uy, ey - 18 * uy - 9 * ux), (ex - 18 * ux - 9 * uy, ey - 18 * uy + 9 * ux)], fill="#333333")
        if said:
            pen.text(((sx + ex) / 2 + 14, (sy + ey) / 2), said, font=font, fill="#333333", anchor="lm")
    for name, (x0, y0, x1, y1) in places.items():
        pen.rectangle((x0, y0, x1, y1), fill="white", outline="#1f3a5f", width=3)
        pen.rectangle((x0, y0, x1, y0 + 56), fill="#1f3a5f")
        pen.text((x0 + 24, y0 + 28), name, font=font, fill="white", anchor="lm")
        for i, line in enumerate(boxes[name]):
            pen.text((x0 + 24, y0 + 84 + 38 * i), line, font=font, fill="#111111", anchor="lm")
    picture.save(source.with_suffix(".png"))


def docx(path: Path, found: list[dict], wide: bool, home: Path) -> None:
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = (Mm(297), Mm(210)) if wide else (Mm(210), Mm(297))
    page.orientation = WD_ORIENT.LANDSCAPE if wide else WD_ORIENT.PORTRAIT
    page.left_margin = page.right_margin = Mm(15 if wide else 20)
    page.top_margin = page.bottom_margin = Mm(18)
    room = 267 if wide else 170
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3"):
        style = doc.styles[name]
        style.font.name = FONT
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for kind in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            fonts.attrib.pop(qn(kind), None)
        fonts.set(qn("w:eastAsia"), FONT)
        if name != "Normal":
            style.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    doc.styles["Normal"].font.size = Pt(10)
    doc.core_properties.author = ""
    for block in found:
        if block["kind"] == "heading":
            doc.add_heading(block["text"], level=min(block["level"] - 1, 3))
        elif block["kind"] == "text":
            doc.add_paragraph(block["text"])
        elif block["kind"] == "code":
            doc.add_paragraph().add_run(block["text"]).font.size = Pt(8)
        elif block["kind"] == "picture":
            place = home / block["path"]
            across, down = Image.open(place).size
            doc.add_picture(str(place), width=Mm(min(room, 140 * across / down, across / 8)))
        else:
            rows = block["rows"]
            table = doc.add_table(len(rows), len(rows[0]), style="Table Grid")
            table.autofit = False
            for column, width in zip(table.columns, weights(rows, room), strict=True):
                column.width = Mm(width)
            small = Pt(7 if len(rows[0]) > 10 else 9)
            for r, row in enumerate(rows):
                for c, (value, width) in enumerate(zip(row, weights(rows, room), strict=True)):
                    cell = table.cell(r, c)
                    cell.width = Mm(width)
                    run = cell.paragraphs[0].add_run(value)
                    run.font.size, run.bold = small, r == 0
                    if r == 0:
                        shade = OxmlElement("w:shd")
                        shade.set(qn("w:val"), "clear")
                        shade.set(qn("w:fill"), "E6ECF3")
                        cell._tc.get_or_add_tcPr().append(shade)
            repeat = OxmlElement("w:tblHeader")
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
            doc.add_paragraph()
    doc.save(str(path))


def hwpx(path: Path, found: list[dict], wide: bool, home: Path) -> None:
    doc = HwpxDocument.new()
    properties = doc.sections[0].properties
    if wide:
        properties.set_page_size(width=int(210 * HWP), height=int(297 * HWP), orientation="NARROWLY")
    side = 15 if wide else 20
    properties.set_page_margins(left=int(side * HWP), right=int(side * HWP), top=int(15 * HWP), bottom=int(15 * HWP), header=int(8 * HWP), footer=int(8 * HWP), gutter=0)
    room = 267 if wide else 170

    def line(text: str, size: int = 10, bold: bool = False, middle: bool = False) -> None:
        paragraph = doc.add_paragraph(text)
        paragraph.alignment = "CENTER" if middle else "LEFT"
        for run in paragraph.runs:  # 첫 문단은 빈 run이 앞에 있어 글자가 둘째 run에 들어간다
            run.size, run.bold = size, bold

    for block in found:
        if block["kind"] == "heading":
            line(block["text"], {1: 20, 2: 14}.get(block["level"], 12), True, block["level"] == 1)
        elif block["kind"] == "text":
            line(block["text"])
        elif block["kind"] == "code":
            for part in block["text"].split("\n"):
                line(part or " ", 8)
        elif block["kind"] == "picture":
            place = home / block["path"]
            across, down = Image.open(place).size
            doc.add_picture(place.read_bytes(), "png", width_mm=min(room, 140 * across / down, across / 8), keep_aspect=True)
        else:
            rows = block["rows"]
            size = 7 if len(rows[0]) > 10 else 9
            table = doc.add_table(len(rows), len(rows[0]), width=int(room * HWP))
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    cell = table.cell(r, c)
                    cell.text = value
                    for run in cell.paragraphs[0].runs:
                        run.size, run.bold = size, r == 0
                    cell.paragraphs[0].alignment = "LEFT"
            table.set_column_widths([max(1, round(w * 10)) for w in weights(rows, room)])
            high = size * 160
            fits = [max(1, (w - 1020) / (size * 50)) for w in table.column_widths]
            table.set_row_heights([max(sum(-(-units(p) // max(1, int(f))) or 1 for p in v.split("\n")) for v, f in zip(row, fits, strict=True)) * high + 300 for row in rows])
            table.set_header_rows(1, repeat=True)
            line(" ", 6)
    doc.tables.fix_page_overflow(scope="edited")
    doc.parts.clear_document_metadata(keep=())
    doc.parts.clear_preview()
    doc.save(str(path))


def xlsx(path: Path, found: list[dict]) -> None:
    """표 하나에 시트 하나. 거르기와 머리글 고정을 켜고, 인쇄하면 가로 한 장 너비에 맞는다."""
    book = Workbook()
    book.remove(book.active)
    title, heading, notes = found[0]["text"], "", []
    line = Side(style="thin", color="999999")

    def sheet(rows: list[list[str]]) -> None:
        name = re.sub(r"[\\/*?:\[\]]", " ", re.sub(r"^\d+\. ", "", heading) or title)[:28]
        used = sum(s.title == name or s.title.startswith(f"{name} ") for s in book.worksheets)
        page = book.create_sheet(f"{name} {used + 1}" if used else name)
        page["A1"] = title
        page["A1"].font = Font(name=FONT, size=16, bold=True)
        top = 2
        for note in notes:
            page.cell(top, 1, note).font = Font(name=FONT, size=10)
            top += 1
        notes.clear()
        if not rows:
            return
        top += 1
        for r, row in enumerate(rows):
            for c, value in enumerate(row, 1):
                cell = page.cell(top + r, c)
                cell.value = int(value) if r and re.fullmatch(r"0|[1-9]\d{0,14}", value) else value
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # "="로 시작하는 글도 수식이 되지 않게
                cell.font = Font(name=FONT, size=10, bold=r == 0)
                cell.alignment = Alignment(vertical="center" if r == 0 else "top", horizontal="center" if r == 0 else None, wrap_text=True)
                cell.border = Border(left=line, right=line, top=line, bottom=line)
                if r == 0:
                    cell.fill = PatternFill("solid", fgColor="E6ECF3")
        last = get_column_letter(len(rows[0]))
        for c in range(len(rows[0])):
            page.column_dimensions[get_column_letter(c + 1)].width = min(50, max(9, *(units(row[c]) + 4 for row in rows)))
        page.freeze_panes = f"A{top + 1}"
        page.auto_filter.ref = f"A{top}:{last}{top + len(rows) - 1}"
        page.print_title_rows = f"{top}:{top}"
        page.page_setup.orientation, page.page_setup.paperSize, page.page_setup.fitToHeight = "landscape", 9, 0
        page.sheet_properties.pageSetUpPr.fitToPage = True

    for block in found[1:]:
        if block["kind"] == "heading":
            if notes:
                sheet([])
            heading = block["text"]
        elif block["kind"] == "table":
            sheet(block["rows"])
        else:
            notes.append(block["text"])
    if notes:
        sheet([])
    book.properties.creator = ""
    book.save(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--only", default="")
    asked = parser.parse_args()
    given = tomllib.loads((asked.folder / "기관-입력.toml").read_text(encoding="utf-8"))
    for source in (asked.folder / "그림").glob("*.json"):
        draw(source)
    made = 0
    for path in sorted(asked.folder.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---\n") or asked.only not in path.name:
            continue
        _, front, body = text.split("---\n", 2)
        found, wide = blocks(body, given), "page: wide" in front
        if "file: excel" in front:
            xlsx(path.with_suffix(".xlsx"), found)
            made += 1
            continue
        docx(path.with_suffix(".docx"), found, wide, path.parent)
        hwpx(path.with_suffix(".hwpx"), found, wide, path.parent)
        made += 1
    print(f"문서 {made}개를 만들었다")
    return 0 if made else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
