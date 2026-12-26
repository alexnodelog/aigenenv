---
name: rag-documents
description: Put the ready-made document readers into a project under module-rag — PDF, scanned pages, HWP, HWPX, DOCX, XLSX and PPTX to headings, paragraphs, tables with merged cells, ticked boxes, footnotes and pictures, and the same tables of several years side by side, with their tests. Use when the first parser is written (S0, S1) or OCR is added (S10); when a file in adapters/parsers/ is made or changed; when a table comes out with missing or shifted columns, text twice, a broken paragraph, a lost heading, a lost "△" or an empty tick box; when a parser library is upgraded; when the app compares documents of several years or versions; or when someone proposes a finished conversion tool because "the PDF tables are wrong".
---

# rag-documents

How documents are read under `rules/module-rag.md` §4.2. The readers stand beside this file in `readers/` and are used
as they are. Writing them again from the libraries' examples loses what is listed in §4.

## 1. Put them in

1. Dependencies: skill `rag-setup` §1. `pdf.py` needs pypdfium2, pdfplumber and the app's Kiwi; `scan.py` needs OpenCV and NumPy, which
   come with rapidocr.
2. Copy, do not retype. `<skill>` is this folder, `<app>` the package:

   `uv run python -c "import shutil; shutil.copytree(r'<skill>/readers', r'<app>/adapters/parsers', dirs_exist_ok=True)"`

   `uv run python -c "import shutil; shutil.copy(r'<skill>/test_readers.py', 'tests/test_readers.py')"`

   In the test, `readers` becomes `<app>.adapters.parsers`. Before S10 leave out `scan.py` and its test.
3. Run the tests before any other code uses the readers: `uv run pytest tests/test_readers.py`.

| File | Function | Stage |
|---|---|---|
| `pdf.py` | `read_pdf(data, kiwi, scan=None, few, whole)` | S0 |
| `office.py` | `read_docx(data)`, `read_xlsx(data)`, `read_pptx(data)` | S0 DOCX, S1 |
| `hwp.py` | `read_hwp(data)`, `convert_old(data)`; which file is old: skill `rag-setup` §5 | S1 |
| `scan.py` | `read_scan(page, engine, regions)` | S10 |
| `compare.py` | `side_by_side(documents)`, `change(line, before, after)` | S8 |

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

## 3. Scanned pages (S10)

`read_pdf` calls `scan(page)` for a page with little text and much picture (rule §4.2). The adapter joins the parts:

```python
def scan(page) -> list[dict]:
    picture = page.render(scale=DPI / 72).to_pil().convert("RGB")
    bgr = np.asarray(picture)[:, :, ::-1].copy()
    return read_scan(bgr, engine, regions)
```

- `engine` is `korean_ocr(...)` of skill `rag-setup` §2; `regions(bgr)` runs the layout model there and returns `(name, left, top, right, bottom)` in reading order.
- An image file goes the same way, brought to about 200 dpi for an A4 page (1,650 pixels wide).
- **"△" before a number is a minus, and OCR leaves it out**: 106 of 119 were lost on test pages, so a loss reads as a
  gain. `scan.py` looks for the triangle itself; 109 were kept. Some are still lost, so a figure from a scanned table is always
  shown with "read from a picture, compare with the original" and the page beside it.
- A stamp over text, handwriting and a photographed, curved page are read badly. Low `ocr` values are shown, never hidden.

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

## 6. Documents of several years or versions

"What changed between the last three plans?" is not a search question: search brings a few passages, not every change. When the person picks the documents:

1. Tables: `side_by_side({"2024": blocks, "2025": blocks, "2026": blocks})` pairs equal rows by name (year and numbering
   ignored) and `change` gives the difference, "new", "gone" or "changed". All of it is code; about 10 seconds for three long documents.
2. A line with `ask` has names that only resemble each other ("정보화 교육", "직원 정보화 교육"). The person says whether it is one thing before
   anything is concluded from it.
3. Text: pair sections by heading with `plain`, then let the model describe one pair per call, each sentence with its source
   (rule §4.9). A section without a partner is new or gone.
4. Show the table first, the description below, each figure opening its place in its document.
