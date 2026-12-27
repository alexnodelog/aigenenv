---
name: rag-documents
description: Put the ready-made document readers into a project under module-rag — PDF, scanned and photographed pages, HWP, HWPX, DOCX, XLSX and PPTX to headings, paragraphs, tables with merged cells, ticked boxes, footnotes and pictures, with their tests. Use when the first parser is written (S0) or the other formats and OCR are added (S1); when a file in adapters/parsers/ is made or changed; when a table comes out with missing or shifted columns, text twice, a broken paragraph, a lost heading, a lost "△" or an empty tick box; when a page photographed with a phone is read badly; when a parser library is upgraded; or when someone proposes a finished conversion tool because "the PDF tables are wrong".
---

# rag-documents

How documents are read under `rules/module-rag.md` §4.2. The readers stand beside this file in `readers/` and are used
as they are. Writing them again from the libraries' examples loses what is listed in §4.

## 1. Put them in

1. Dependencies: skill `rag-setup` §1. `pdf.py` needs pypdfium2, pdfplumber and the app's Kiwi; `scan.py` and `photo.py` need OpenCV and NumPy, which
   come with rapidocr.
2. Copy, do not retype. `<skill>` is this folder, `<app>` the package:

   `uv run python -c "import shutil; shutil.copytree(r'<skill>/readers', r'<app>/adapters/parsers', dirs_exist_ok=True)"`

   `uv run python -c "import shutil; shutil.copy(r'<skill>/test_readers.py', 'tests/test_readers.py')"`

   In the test, `readers` becomes `<app>.adapters.parsers`. In S0 leave out `scan.py`, `photo.py`, their tests, and
   the test's imports of `cv2`, `numpy`, `photo` and `scan`; S1 adds them in every app.
3. Run the tests before any other code uses the readers: `uv run pytest tests/test_readers.py`.

| File | Function | Stage |
|---|---|---|
| `pdf.py` | `read_pdf(data, kiwi, scan=None, few, whole)` | S0 |
| `office.py` | `read_docx(data)`, `read_xlsx(data)`, `read_pptx(data)` | S0 DOCX, S1 the others |
| `hwp.py` | `read_hwp(data)`, `convert_old(data)`; which file is old: skill `rag-setup` §5 | S1 |
| `scan.py` | `read_scan(page, engine, regions)` | S1 |
| `photo.py` | `is_photo(page)`, `flat_page(photo, sheet, engine)`, `upright(page, engine)` | S1 |

Each returns the blocks and a count of what could not be read, which goes to the index status. All of it runs in the parser child
(`rag-setup` §6). ODT, HTML, CSV and plain text are a few lines each with `zipfile`, lxml and `csv`.

## 2. What a block holds

`kind` (heading, paragraph, list item, table, picture, footnote, text box, equation, header, footer, comment, caption), `text`, and
where the file has it: `page` and `end` (first and last page), `line`, `level` (heading), `sheet`, `slide`, `paragraph`, `ocr` (the least confidence),
`picture` (bytes, to OCR or the vision model).

A table has `cells`: `(row, column, rows it spans, columns it spans, text)`. A table over several pages is one block; `pages` says from
which row on which page it stands, so a citation names the right page.

For chunks and prompts a table becomes text **by code**, each row with its headings: `교육 | 2025: 1,200,000 | 2026: 1,500,000`. A merged cell counts for
every row and column it spans. A unit written above the table ("(단위: 백만원)") goes with every chunk of it.

Header and footer blocks are kept out of the index; the header's text may serve as metadata.

## 3. Scanned and photographed pages (S1)

`read_pdf` calls `scan(page)` for a page with little text and much picture (rule §4.2). The adapter joins the parts:

```python
def scan(page) -> list[dict]:
    picture = page.render(scale=DPI / 72).to_pil().convert("RGB")
    bgr = np.asarray(picture)[:, :, ::-1].copy()
    return read_picture(bgr)


def read_picture(bgr) -> list[dict]:
    page = flat_page(bgr, sheet, engine) if is_photo(bgr) else upright(bgr, engine)
    return read_scan(page, engine, regions)
```

- Built into every app that reads documents. OCR and models take about 0.5 GB on the disk. They are loaded in the parser child at the first page
  that needs them, in 2 to 3 seconds and 0.4 GB of memory; an app that meets no such page never loads them.
- `engine` is `korean_ocr(...)` of skill `rag-setup` §2; `regions(bgr)` runs the layout model there and returns `(name, left, top, right, bottom)` in reading order.
- `sheet` is the ONNX session of the model that finds the sheet of paper (`rag-setup` §2).
- An image file (PNG, JPG) goes to `read_picture`. First turn it as its EXIF data says: `ImageOps.exif_transpose` of Pillow. A photo keeps its
  full size, `flat_page` makes it 1,654 pixels wide. A clean scan is brought to that width.
- **Photographs of pages** are usual: a sheet on a desk, curved, in shadow, taken aslant or on its side. `is_photo` tells them from
  scans by the light, so the person is not asked. `flat_page` finds the sheet and pulls it flat, turns it upright, takes the shadows away and
  straightens the lines that are still bent. Without it most tables of a phone photo are lost. It adds a few seconds a page.
- Still read badly, and shown with their low `ocr` value: crumpled paper in hard shadow, a table of nearly empty cells, a page that shows
  through thin paper, a finger over the text. The message says what helps: "Lay the page flat in even light and take it again from above, or scan it."
- **"△" before a number is a minus, and OCR leaves it out**: a loss then reads as a gain. `scan.py` looks for the triangle itself; 409 of 421
  were kept on test pages. Some are still lost, so a figure from a scanned table is always
  shown with "read from a picture, compare with the original" and the page beside it.
- **Handwriting** is read only in part: neat Korean notes came out with one letter in four wrong, quick ones with two in three. Such text is
  still indexed, marked with its low `ocr` value, and the picture stands beside every citation. A document-reading model (rule §4.2, by ADR) does
  somewhat better but takes minutes a page without a graphics card, so it is proposed when handwritten documents are a main source.
- **What to expect of a scanned table**: of 100 neighbouring cells about 85 come out letter for letter, 95 of 100 on clean print. What is left is
  mostly one wrong letter in narrow print (사 and 시), a lost comma or middle dot, circles read as O, a table inside a cell, and diagrams made of boxes.
- A stamp over text is read badly. Low `ocr` values are shown, never hidden.

## 4. What the readers do that a plain library call does not

| Case | Plain call | Here |
|---|---|---|
| Table without lines at its left and right edge, usual in Korean documents | First and last column lost | The ends of the horizontal lines are the edge |
| Merged cells | Empty cells | Spans |
| Dotted lines, no lines at all, a row holding two rows | Cells run together | Lines from dots; columns from the empty strips between texts |
| Table over a page break | Two tables, the second without heads | One table |
| Text of a table | Given twice, as text and as table | Once |
| Boxes to tick (PDF, HWP, DOCX) | Box or mark lost | `☑` and `☐` before the words |
| A line break inside a word | "검 토", "예산을확정" | Kiwi decides whether a space belongs there |
| Page numbers, running heads | In the middle of sentences | Header and footer |
| A boxed word in a sentence (HWP) | Missing from its sentence | In its place |
| Deleted text of tracked changes (DOCX) | Sometimes kept | Left out |
| Percent, thousands, dates (XLSX) | 0.25, 1200000 | 25.0%, 1,200,000, as on the screen |

Known limits: formulas in a PDF whose font gives wrong letters (common for formulas set in Hangul) come out as nonsense; the HWP file of the same document
has them right, so ask for it. Arrows and boxes of an organisation chart are texts without their connections: that is the vision model's job (rule §4.2). Two tables that touch
become one.

## 5. When a document is read wrongly

1. Look at the page and at the blocks side by side. Name the case in one sentence ("the third column is empty").
2. Build a small page with that case in `tests/test_readers.py`, with the helper `pdf(...)` there; made-up words only. See it fail.
3. Change the reader, not the document's text afterwards. A rule that holds for one file only (its name, its words, a fixed
   coordinate) is not a fix.
4. Run all of `test_readers.py`. With `Evaluation: yes`, run the parser part of skill `rag-eval` before and after.
5. If the same words exist as HWP, HWPX or DOCX, read that file instead of its PDF: it says where the cells are.

A finished conversion tool is not the answer to one wrong table: it brings mistakes of its own, which nobody here can repair, and
often several GB. It is not proposed (skill `rag-techniques` §8).
