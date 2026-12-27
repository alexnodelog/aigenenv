"""The readers on documents made here. `readers` stands for the project's package `adapters/parsers/`."""

import io
from types import SimpleNamespace

import cv2
import docx
import numpy as np
import openpyxl
import pptx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from hwpx import HwpxDocument
from kiwipiepy import Kiwi
from lxml import etree
from pptx.util import Cm
from readers.hwp import read_hwp
from readers.office import read_docx, read_pptx, read_xlsx
from readers.pdf import read_pdf
from readers.photo import WIDE, _level, _sheet, is_photo, upright
from readers.scan import _again, _minus, _parted, _rows, _sign, _stacked, _ticks, drawn_lines, straight


def pdf(*pages: list) -> bytes:
    """Each page is a list of ("text", x, y, words), ("line", x0, y0, x1, y1) and ("box", x, y, side), from the top."""
    parts = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for page in pages:
        draw = []
        for kind, x, y, *rest in page:
            if kind == "text":
                size = rest[1] if len(rest) > 1 else 10
                draw.append(f"BT /F1 {size} Tf {x} {800 - y} Td ({rest[0]}) Tj ET")
            elif kind == "line":
                draw.append(f"{x} {800 - y} m {rest[0]} {800 - rest[1]} l S")
            else:
                draw.append(f"{x} {800 - y - rest[0]} {rest[0]} {rest[0]} re S")
        body = "\n".join(draw).encode()
        parts.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(body), body))
        parts.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Contents %d 0 R "
            b"/Resources << /Font << /F1 3 0 R >> >> >>" % len(parts)
        )
        kids.append(b"%d 0 R" % len(parts))
    parts[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(kids))
    out, places = b"%PDF-1.4\n", []
    for n, part in enumerate(parts, 1):
        places.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, part)
    table = b"".join(b"%010d 00000 n \n" % p for p in places)
    return out + b"xref\n0 %d\n0000000000 65535 f \n%strailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (
        len(parts) + 1, table, len(parts) + 1, len(out))  # fmt: skip


def grid(top: int, words: list[list[str]]) -> list:
    """Three columns with lines between them and none at the left and right edge, as Korean tables often are."""
    bottom = top + 20 * len(words)
    lines = [("line", 100, top + 20 * n, 400, top + 20 * n) for n in range(len(words) + 1)]
    lines += [("line", x, top, x, bottom) for x in (200, 300)]
    return lines + [
        ("text", 110 + 100 * c, top + 14 + 20 * r, w) for r, row in enumerate(words) for c, w in enumerate(row) if w
    ]


@pytest.fixture(scope="module")
def kiwi() -> Kiwi:
    return Kiwi()


def tables(blocks: list[dict]) -> list[list[tuple]]:
    return [b["cells"] for b in blocks if b["kind"] == "table"]


def test_a_table_without_outer_lines_keeps_every_column(kiwi):
    blocks, _ = read_pdf(pdf(grid(100, [["Item", "2025", "2026"], ["Budget", "10", "12"]])), kiwi)
    assert tables(blocks) == [[
        (0, 0, 1, 1, "Item"), (0, 1, 1, 1, "2025"), (0, 2, 1, 1, "2026"),
        (1, 0, 1, 1, "Budget"), (1, 1, 1, 1, "10"), (1, 2, 1, 1, "12"),
    ]]  # fmt: skip
    assert not [b for b in blocks if b["kind"] == "paragraph"]  # the table's text is not there a second time


def test_a_missing_wall_is_a_merged_cell(kiwi):
    page = [("line", 100, y, 400, y) for y in (100, 120, 140)]
    page += [("line", x, 100, x, 140) for x in (100, 200, 400)] + [("line", 300, 120, 300, 140)]
    page += [("text", 110, 114, "Item"), ("text", 250, 114, "Year"), ("text", 210, 134, "A"), ("text", 310, 134, "B")]
    [cells] = tables(read_pdf(pdf(page), kiwi)[0])
    assert (0, 1, 1, 2, "Year") in cells


def test_a_cell_ends_where_its_side_walls_end(kiwi):
    lines = [("line", 100, y, 400, y) for y in (100, 120, 160)] + [("line", 200, 140, 400, 140)]
    lines += [("line", x, 100, x, 160) for x in (100, 200, 400)] + [("line", 300, 100, 300, 120)]
    words = [("text", 110, 114, "Name"), ("text", 210, 114, "One"), ("text", 310, 114, "Two")]
    words += [("text", 110, 144, "Sum"), ("text", 210, 134, "Wide"), ("text", 210, 154, "Below")]
    (cells,) = tables(read_pdf(pdf(lines + words), kiwi)[0])
    assert [c[4] for c in cells] == ["Name", "One", "Two", "Sum", "Wide", "Below"]


def test_a_table_without_any_line(kiwi):
    rows = [["Item", "2025", "2026"], ["Budget", "10", "12"], ["Staff", "3", "4"]]
    page = [("text", 100 + 120 * c, 100 + 20 * r, w) for r, row in enumerate(rows) for c, w in enumerate(row)]
    page.append(
        ("text", 100, 300, "This sentence stands alone below the table and is wide enough to be read as prose.")
    )
    blocks, _ = read_pdf(pdf(page), kiwi)
    assert [(r, c, t) for r, c, _, _, t in tables(blocks)[0]] == [
        (r, c, w) for r, row in enumerate(rows) for c, w in enumerate(row)
    ]
    assert blocks[-1]["kind"] == "paragraph"


def test_a_table_over_two_pages_is_one_and_its_head_stands_once(kiwi):
    head = ["Item", "2025", "2026"]
    first = [*grid(700, [head, ["A", "1", "2"]]), ("text", 290, 780, "- 1 -")]
    second = [*grid(60, [head, ["B", "3", "4"]]), ("text", 290, 780, "- 2 -")]
    blocks, _ = read_pdf(pdf(first, second), kiwi)
    [table] = [b for b in blocks if b["kind"] == "table"]
    assert [c[4] for c in table["cells"]] == [*head, "A", "1", "2", "B", "3", "4"]
    assert table["pages"] == [(0, 1), (2, 2)]
    assert [b["text"] for b in blocks if b["kind"] == "footer"] == ["- 1 -", "- 2 -"]


def test_boxes_to_tick_show_which_one_is_ticked(kiwi):
    page = [("box", 100, 100, 10), ("text", 114, 109, "Yes"), ("box", 200, 100, 10), ("text", 214, 109, "No")]
    page += [("line", 102, 105, 105, 108), ("line", 104, 108, 109, 102)]
    text = " ".join(b["text"] for b in read_pdf(pdf(page), kiwi)[0])
    assert "☑Yes" in text
    assert "☐No" in text


def test_headings_have_levels_and_lines_become_paragraphs(kiwi):
    wide = "This line is written up to the right edge of the text on this page, so it"
    page = [("text", 60, 60, "1. Plan", 18), ("text", 60, 100, "1.1 Steps", 14), ("text", 60, 130, wide)]
    page += [
        ("text", 60, 145, "goes on here."),
        ("text", 60, 190, "Another paragraph."),
        ("text", 60, 205, "- an item"),
    ]
    blocks, _ = read_pdf(pdf(page), kiwi)
    assert [(b["level"], b["text"]) for b in blocks if b["kind"] == "heading"] == [(1, "1. Plan"), (2, "1.1 Steps")]
    assert [b["text"] for b in blocks if b["kind"] == "paragraph"] == [
        wide + " goes on here.", "Another paragraph.", "- an item"]  # fmt: skip


def test_docx_merged_cells_ticks_and_changes():
    document = docx.Document()
    document.add_heading("Plan", 1)
    p = document.add_paragraph("Agreed ")
    w = nsdecls("w")
    p._p.append(parse_xml(f"<w:del {w} w:id='1' w:author='a'><w:r><w:delText>gone</w:delText></w:r></w:del>"))
    p._p.append(parse_xml(f"<w:ins {w} w:id='2' w:author='a'><w:r><w:t>new</w:t></w:r></w:ins>"))
    table = document.add_table(2, 3)
    table.cell(0, 0).merge(table.cell(1, 0)).text = "Item"
    table.cell(0, 1).merge(table.cell(0, 2)).text = "Year"
    table.cell(1, 1).text, table.cell(1, 2).text = "2025", "2026"
    file = io.BytesIO()
    document.save(file)
    blocks, _ = read_docx(file.getvalue())
    assert [(b["kind"], b["text"]) for b in blocks[:2]] == [("heading", "Plan"), ("paragraph", "Agreed new")]
    assert blocks[2]["cells"] == [
        (0, 0, 2, 1, "Item"), (0, 1, 1, 2, "Year"), (1, 1, 1, 1, "2025"), (1, 2, 1, 1, "2026")]  # fmt: skip


def test_xlsx_shows_values_as_the_person_sees_them():
    book = openpyxl.Workbook()
    sheet = book.active
    for row in (["Budget"], ["Item", "Won", "Share"], ["A", 1200000, 0.25], [], ["Name", "Room"], ["Kim", "=1+1"]):
        sheet.append(row)
    sheet["B3"].number_format, sheet["C3"].number_format = "#,##0", "0.0%"
    file = io.BytesIO()
    book.save(file)
    blocks, unread = read_xlsx(file.getvalue())
    assert blocks[0]["text"] == "Budget"
    assert [c[4] for c in blocks[1]["cells"]] == ["Item", "Won", "Share", "A", "1,200,000", "25.0%"]
    assert len(tables(blocks)) == 2
    assert unread == {"formula without a saved result": 1}


def test_pptx_reads_a_row_from_left_to_right():
    show = pptx.Presentation()
    slide = show.slides.add_slide(show.slide_layouts[5])
    slide.shapes.title.text = "Results"
    for x, words in ((13, "right"), (1, "left")):
        slide.shapes.add_textbox(Cm(x), Cm(6), Cm(8), Cm(1)).text_frame.text = words
    file = io.BytesIO()
    show.save(file)
    assert [b["text"] for b in read_pptx(file.getvalue())[0]] == ["Results", "left", "right"]


def test_hwpx_form_answers_are_text():
    document = HwpxDocument.new()
    paragraph = document.add_paragraph("Meal: ").element
    run = next(e for e in paragraph.iter() if str(e.tag).endswith("}t")).getparent()
    space = run.tag.rsplit("}", 1)[0] + "}"
    for caption, value in (("Yes", "CHECKED"), ("No", "UNCHECKED")):
        etree.SubElement(run, space + "checkBtn", caption=caption, value=value)
    assert "Meal: ☑Yes ☐No" in [b.text for b in read_hwp(document.to_bytes())[0]]


@pytest.mark.parametrize("sign", [True, False])
def test_the_minus_triangle_of_a_scanned_number(sign):
    picture = np.full((46, 160), 255, np.uint8)
    cv2.putText(picture, "(", (2, 34), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2)
    if sign:
        cv2.polylines(picture, [np.array([[18, 34], [31, 12], [44, 34]])], True, 0, 2)
    cv2.putText(picture, "25.1)", (50 if sign else 18, 34), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2)
    assert _minus(picture, "(25.1)") == ("(△25.1)" if sign else "(25.1)")


def ruled_page() -> np.ndarray:
    page = np.full((1000, 800, 3), 255, np.uint8)
    for n in range(8):
        cv2.line(page, (100, 200 + 80 * n), (700, 200 + 80 * n), (0, 0, 0), 2)
    for n in range(4):
        cv2.line(page, (100 + 200 * n, 200), (100 + 200 * n, 760), (0, 0, 0), 2)
    return page


def test_a_bent_table_is_made_straight():
    x, y = np.meshgrid(np.arange(800, dtype=np.float32), np.arange(1000, dtype=np.float32))
    bent = cv2.remap(
        ruled_page(), x, y + 14 * np.sin(x / 800 * np.pi), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )
    assert len(drawn_lines(bent)[1]) < 4  # columns end in the air
    across, down, _ = drawn_lines(_level(bent))
    assert len(across) == 8 and len(down) == 4


def test_a_row_of_letters_is_not_a_drawn_line():
    page = ruled_page()
    for x in range(120, 420, 15):  # letters with feet, close together
        cv2.line(page, (x + 5, 90), (x + 5, 110), (0, 0, 0), 2)
        cv2.line(page, (x, 110), (x + 10, 110), (0, 0, 0), 2)
    across, _, clean = drawn_lines(page)
    assert len(across) == 8
    assert (clean[80:115] == page[80:115]).all()


@pytest.mark.parametrize("angle", [0, 2.5, -1.2])
def test_a_shaded_table_does_not_tilt_the_page(angle):
    page = np.full((1400, 1000, 3), 255, np.uint8)
    cv2.fillPoly(page, [np.array([[100, 300], [900, 300], [900, 420], [100, 360]])], (200, 200, 200))  # shading, uneven
    for y in range(300, 1201, 60):
        cv2.line(page, (100, y), (900, y), (90, 90, 90), 2)
    turned = cv2.warpAffine(
        page, cv2.getRotationMatrix2D((500, 700), angle, 1), (1000, 1400), borderValue=(255, 255, 255)
    )
    rows = straight(turned)[:, 480:520].mean((1, 2)) < 200
    left = straight(turned)[:, 180:220].mean((1, 2)) < 200
    assert abs(np.nonzero(rows)[0][-1] - np.nonzero(left)[0][-1]) <= 1  # the last line is level


def test_thin_grey_lines_are_found():
    page = np.full((900, 900, 3), 250, np.uint8)
    for n in range(6):
        cv2.line(page, (100, 200 + 60 * n), (800, 200 + 60 * n), (225, 225, 225), 1)
        cv2.line(page, (100 + 140 * n, 200), (100 + 140 * n, 500), (225, 225, 225), 1)
    page = np.clip(page + np.random.default_rng(1).normal(0, 5, page.shape), 0, 255).astype(np.uint8)
    across, down, _ = drawn_lines(page)
    assert len({round(y / 5) for y, _, _ in across}) == 6 and len({round(x / 5) for x, _, _ in down}) == 6


def test_words_are_not_drawn_lines():
    page = np.full((400, 1400, 3), 255, np.uint8)
    for n, scale in enumerate((0.7, 0.8, 0.9, 1.0)):
        words = "Which instruments remain common in modern communities now"
        cv2.putText(page, words, (30, 80 + 80 * n), cv2.FONT_HERSHEY_TRIPLEX, scale, (0, 0, 0), 1)
    across, down, clean = drawn_lines(page)
    assert not across and not down and (clean == page).all()


def test_boxes_to_tick_on_a_scan():
    page = np.full((200, 400, 3), 255, np.uint8)
    for x in (50, 200):
        cv2.rectangle(page, (x, 80), (x + 26, 106), (0, 0, 0), 2)
    cv2.polylines(page, [np.array([[204, 92], [211, 101], [223, 84]])], False, (0, 0, 0), 3)
    assert [w[4] for w in sorted(_ticks(page))] == ["☐", "☑"]
    assert page.min() > 200  # rubbed out, so that OCR does not take them for letters


@pytest.mark.parametrize(
    ("sign", "corners"), [("◆", [[20, 2], [38, 20], [20, 38], [2, 20]]), ("■", [[2, 2], [38, 2], [38, 38], [2, 38]])]
)
def test_bullets_by_their_shape(sign, corners):
    part = cv2.fillPoly(np.zeros((41, 41), np.uint8), [np.array(corners)], 255)
    y, x = np.nonzero(part)
    assert _sign(part[y.min() : y.max() + 1, x.min() : x.max() + 1].copy()) == sign


def word(left, right, middle, text, score=0.9, places=()) -> list:
    return [left, right, middle, 10, text, score, list(places)]


def test_letters_set_apart_are_read_from_left_to_right():
    rows = _rows([word(60, 70, 99.6, "B"), word(20, 30, 100.4, "A"), word(20, 30, 115, "C")])
    assert ["".join(w[4] for w in row) for row in rows] == ["AB", "C"]


def test_close_columns_without_lines_are_parted():
    scale = 200 / 72  # places of letters are in the picture
    places = [(a * scale, (a + 8) * scale, c) for a, c in ((10, "1"), (19, "2"), (33, "3"), (42, "4"))]
    rows = [word(10, 50, 20, "1234", places=places)]  # the OCR took two cells for one
    for n in range(1, 6):
        rows += [word(10, 27, 20 + 15 * n, "12"), word(33, 50, 20 + 15 * n, "34")]
    assert {w[4] for w in _parted(rows)} == {"12", "34"}


def reads(text, score=0.95):
    return lambda *_, **__: SimpleNamespace(txts=[text], scores=[score])


@pytest.mark.parametrize(
    ("first", "score", "second", "kept"),
    [("1,23.4", 0.95, "1,234", "1,234"), ("1,234", 0.95, "9,999", "1,234"), ("사엄비", 0.6, "사업비", "사업비")],
)
def test_only_a_doubtful_piece_is_read_again(first, score, second, kept):
    piece = word(20, 80, 30, first, score)
    _again(piece, np.full((200, 300, 3), 255, np.uint8), reads(second))
    assert piece[4] == kept


def test_a_word_written_downwards_is_read_as_one():
    page = np.full((300, 200, 3), 255, np.uint8)
    letters = [word(20, 30, 20 + 14 * n, c, 0.6) for n, c in enumerate("기술문류")]
    assert [w[4] for w in _stacked(letters, page, reads("기술분류"))] == ["기술분류"]
    numbers = [word(20, 30, 20 + 14 * n, c, 0.6) for n, c in enumerate("1234")]
    assert _stacked(numbers, page, reads("9999")) is numbers  # a column of numbers stays


def test_a_shadow_tells_a_photo_from_a_scan():
    page = ruled_page()
    shadow = np.linspace(0.6, 1, 800)[None, :, None]
    assert not is_photo(page)
    assert is_photo((page * shadow).astype(np.uint8))


@pytest.mark.parametrize("turns", [0, 1, 2, 3])
def test_a_page_on_its_side_or_upside_down_is_turned(turns):
    page = np.full((400, 300, 3), 255, np.uint8)
    page[:40] = 0  # the top

    def engine(
        picture, **_
    ):  # reads a line only when its top is up, and turns a tall box to the left first, as OCR does
        dark = [picture[: len(picture) // 10].mean() < 99, picture[:, -picture.shape[1] // 10 :].mean() < 99]
        tall = picture.shape[1] > picture.shape[0]
        box = [[0, 0], [20, 0], [20, 200], [0, 200]] if tall else [[0, 0], [200, 0], [200, 20], [0, 20]]
        return SimpleNamespace(
            boxes=np.array([box]), txts=["a line of text, long enough"], scores=[0.95 if dark[tall] else 0.4]
        )

    assert (upright(np.rot90(page, turns).copy(), engine) == page).all()


def test_the_sheet_is_taken_from_the_whole_photo():
    photo = np.full((1200, 900, 3), 90, np.uint8)
    photo[200:1000, 200:700] = 255
    x, y = np.meshgrid(np.linspace(200, 699, 31) / 899 * 2 - 1, np.linspace(200, 999, 45) / 1199 * 2 - 1)
    session = SimpleNamespace(
        get_inputs=lambda: [SimpleNamespace(name="image")], run=lambda *_: [np.stack([x, y])[None].astype(np.float32)]
    )
    page = _sheet(photo, session)
    assert page.shape[1] == WIDE and abs(page.shape[0] / WIDE - 1.57) < 0.01
    assert page[100:-100, 100:-100].min() >= 250  # white; processors round differently
