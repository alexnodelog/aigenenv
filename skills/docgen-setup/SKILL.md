---
name: docgen-setup
description: Add document writing to a project under module-docgen — install and pin python-hwpx and python-docx with the update check off, prepare and check an organization's HWPX template with slots and sample paragraphs, write the HWPX writer adapter, dates, money and particles in Korean form, safe saving, the preview, and the PyInstaller build and --self-check lines. Use when a project that writes documents starts (stage G0), before its plan, to ask about evaluation and extra jobs and to copy the starting values; when the planner returns BLOCKED for a missing "Evaluation:" or "Advanced documents:" line; when a template or form is added or changed; when python-hwpx, python-docx or rhwp-python is added or upgraded; when editing adapters/hwpx_writer.py, template_intake.py, preview_rhwp.py or docgen/forms.py; or when Hangul says a produced file is damaged, a table runs off the page, a slot stays unfilled, or the preview shows blanks instead of Korean.
---

# docgen-setup

Procedures for `rules/module-docgen.md` §2, §4.2, §4.6, §4.9, §4.13 and §5. The rules stay there; this file says
how. Pin every version exactly in the project; this file names none.

The code below was run on Linux with python-hwpx 7.4.0. No result was opened in Hangul there: §8 is what shows
that it works for this project.

## 1. Start of the project (G0)

Steps 1 and 2 come before the plan is written, because the answers decide its tasks; the orchestrator asks. Step
3 comes before the first line of code.

1. Unless `DECISIONS.md` has an `Evaluation:` line: ask whether writing quality is to be measured, with the
   explanation in skill `docgen-eval` §6, and write `Evaluation: yes` or `Evaluation: none`.
2. Ask what the app gets beyond the basics, in the human's language, each line as "term: plain words", and write
   `Advanced documents: all` or the chosen names. `all` means every line of the first list. **When the project
   has `module-rag`**, material from search is not a question: move that line up to "Always built" and write it
   into `Advanced documents:` whatever is chosen. What the app leaves out of it, and why, is told in one line
   and recorded.

   ```
   Always built: one kind of document written from your notes, in your organization's form, with every figure checked.
   Which of these shall be added? They are built afterwards, one after another.

   - Material from files or search (RAG): facts are taken from your files or from document search, not only typed notes
   - Style examples (few-shot): new documents follow the wording of earlier ones you accepted, and learn your corrections
   - Outline by the model: for a long document the AI proposes the table of contents, and you change it
   - Self-review and rewrite: the AI reads its draft again and repairs weak parts (takes about three times as long)
   - Best of several (best-of-N): a part is written several times and the best is kept (takes several times as long)
   - Two models: a larger model plans and reviews, a small one writes
   - Form filling: the blanks of a given form are filled in; a scanned form can be read
   - Revising: chosen parts of an existing document are changed, the rest stays as it was
   - From earlier years: this year's plan drafted from last year's, or from the last three; a report of what changed over the years
   - More kinds of document (multi-template): report, official letter, minutes, ...; one made from another
   - Mail merge (batch): one document per row of a list, for example 200 notices
   - Export to Word, Markdown, ODT: the same text as another kind of file
   - Charts and picture descriptions: a chart drawn from your table; a caption proposed for a picture

   Only when you name them, because each has a cost of its own:
   - Preview inside the app (rhwp-python): shows the pages without Hangul; adds a large part, not the exact pages
   - PDF by the app: quick, but line and page breaks can differ from Hangul's own PDF
   - Old `.hwp` output (experimental): some of the layout can be lost; you open each kind in Hangul first
   - Spelling check by a website: the text leaves your PC, so not for internal documents

   A. All of the first list that fit this app (recommended). Building takes longer. On a PC without a graphics card some are slow, so
      the app shows the expected time first, and each can be switched off.
   B. Only these: ...
   C. The basics first. Any of them can be added later.
   ```

   "Material from files or search" and "From earlier years" read files, so they need `module-rag`. When it is missing, add
   `rag` to the project's modules (skill `project-setup` §3) before the plan is written.
3. Copy this table into `DECISIONS.md`, whatever the answers were, and write `config.py` from it. Fill in "The
   project's" before code uses it.

| Setting | Start |
|---|---|
| Repeats after a failed manuscript | 2 |
| Look at the meaning of each sentence | On, one call per part |
| Rounds of the second look; versions per part | 1; 1 |
| Facts in one call; sentences asked for in one call | 8; 5 |
| Share of the model's context for one call; longest wait to read it; first budget | Half; 60 seconds; 2,000 tokens |
| Randomness (temperature) | 0.3 |
| Length from which a model proposes an outline | 5 pages |
| Style examples per part | 3 |
| Runs per material | 3 |
| "Nearly the same" sentences; identical run reported as copied | 0.9; 40 characters |
| Pages, longest title, item, table per kind | The kind's |
| Template and form size; time and memory of the child | The project's |
| Drafts kept | `PRD.md` |
| Date, money, unit forms; item marks; word list's place | The organization's |
| Condition for a new default; pass marks | The project's, before the run |

Without evaluation the start value stays. `PRD.md` or the human can set any of them at any time.

## 2. Add the dependencies

Adding a dependency is approved by the human first (`GLOBAL_RULES.md` §4). Only what the current stage needs:

| Stage | Command |
|---|---|
| G0 | `uv add "python-hwpx==<version>"` |
| G1, preview | `uv add "rhwp-python==<version>"` |
| G6 | `uv add "python-docx==<version>"` |

- The import name is `hwpx`. The package named `hwpx` on PyPI is another one.
- Read the licence of the added version: `uv run python -c "import importlib.metadata as m;
  print(m.metadata('python-hwpx').get('License-Expression'))"` prints `Apache-2.0`.
- Before writing code against it, read the two documents it ships: `api-index` (every public name) and
  `known-traps`, with `hwpx.capabilities.contract_document("<name>")`. Names from memory are often from before
  version 7.
- In tests and in the app, `warnings` from the library are errors to look at, not noise.

## 3. Prepare a template

With the human, in Hangul:

1. Open a finished document of the organization that looks right. Save a copy as HWPX.
2. Delete the content. Keep the page setup, header and footer.
3. Type a slot where a single value goes: `{{title}}`, `{{date}}`, `{{dept}}`. A slot may stand inside a line, a table
   cell, a header or a footer.
4. Type `{{body}}`, aligned like body text, alone on a line where the content starts. Below it, one line per
   kind of paragraph, each formatted as that kind should look: `{{h1}}`, `{{item1}}`, `{{item2}}`,
   `{{caption}}`.
5. Add one table of two rows and two columns with the organization's borders: `{{th}}` in both cells of the first
   row, `{{td}}` in both of the second.
6. Type each slot in one go, without changing the font in the middle: the first letter's format is used for the
   whole value.
7. Save. Only when the check below names a script: save one empty new document as HWPX too, and put the SHA-256 values
   of its files under `Scripts/` into `DECISIONS.md` as `empty_scripts`.

Hangul writes the account name of whoever saved a file into it. Clear it, with the two `clear_` calls of `make()`
below, before a template or an empty document goes into Git.

A template the agent makes instead follows the same names and is opened by the human before it is used. The library's
own empty document is marked as Hangul 2024, so Hangul 2020 says "made in a newer version" and opens it correctly:
that is normal and needs no work. Only when the human wants the notice gone, pass an empty HWPX saved in their Hangul
as `empty`:

```python
import os

os.environ["HWPX_NO_UPDATE_CHECK"] = "1"

from hwpx import HwpxDocument  # noqa: E402

LINES = [("{{title}}", "CENTER", 18, True), ("{{date}}  {{dept}}", "RIGHT", 10, False), ("{{body}}", "JUSTIFY", 11, False),
         ("{{h1}}", "LEFT", 14, True), ("{{item1}}", "JUSTIFY", 11, False), ("{{caption}}", "CENTER", 10, False)]


def make(path: str, empty: str | None = None) -> None:
    doc = HwpxDocument.open(empty) if empty else HwpxDocument.new()  # new(): marked as Hangul 2024
    for text, alignment, size, bold in LINES:
        paragraph = doc.add_paragraph(text)
        paragraph.alignment = alignment  # each one: a new paragraph takes over what the one before it has
        run = paragraph.runs[0]          # the first run: its format is the one a filled-in value gets
        run.size, run.bold = size, bold
    table = doc.add_table(2, 2)
    for r, text in enumerate(("{{th}}", "{{td}}")):
        for c in (0, 1):
            table.cell(r, c).text = text
    doc.parts.clear_document_metadata(keep=())  # the name of whoever saved the empty document
    doc.parts.clear_preview()
    doc.save(path)
```

Set alignment, size and weight on every line. With one line right-aligned and the rest left alone, the whole
document came out right-aligned, and an empty first run lost the title's size; every check of the rule passed.
So the agent draws one finished page (§7) and looks at it before the human does.

`adapters/template_intake.py`, called in a child process with the limits of the rule:

```python
import hashlib
import zipfile

from hwpx import HwpxDocument

from .hwpx_writer import slots

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def problems(path: str, required: set[str], allowed: set[str], empty_scripts: set[str], largest: int) -> list[str]:
    """What keeps this file from being a template."""
    with zipfile.ZipFile(path) as z:
        if sum(part.file_size for part in z.infolist()) > largest:
            return ["too large once unpacked"]
        names = z.namelist()
        if "META-INF/manifest.xml" in names and b"encryption-data" in z.read("META-INF/manifest.xml"):
            return ["encrypted or distribution-protected"]
        found = [f"embedded object: {n}" for n in names if n.startswith("BinData/") and z.read(n)[:8] == OLE]
        for n in names:
            if n.startswith("Scripts/"):
                script = z.read(n)
                if script.strip(b"\x00\xff\xfe\r\n\t ") and hashlib.sha256(script).hexdigest() not in empty_scripts:
                    found.append(f"script: {n}")
    doc = HwpxDocument.open(path)
    for what, there in (("memos", doc.notes.memos), ("tracked changes", doc.tracking.changes), ("history", doc.parts.histories)):
        if there:
            found.append(what)
    here = slots(doc)
    found += [f"slot missing: {n}" for n in sorted(required - set(here))]
    found += [f"unknown slot: {n}" for n in sorted(set(here) - allowed)]
    return found


def too_wide(doc) -> list[int]:
    """Numbers of the body tables wider than the text area. The library does not look at this."""
    found = []
    number = 0
    for section in doc.sections:
        size, margins = section.properties.page_size, section.properties.page_margins
        paper = size.height if size.orientation == "NARROWLY" else size.width
        room = paper - margins.left - margins.right - margins.gutter
        for paragraph in section.paragraphs:
            for table in paragraph.tables:
                number += 1
                if table.width > room:
                    found.append(number)
    return found
```

`required` and `allowed` come from the kind's definition. Two samples of one name are refused by the writer below.

## 4. The writer

`adapters/hwpx_writer.py`:

```python
import os
import re
from datetime import UTC, datetime

os.environ["HWPX_NO_UPDATE_CHECK"] = "1"  # before the import: importing asks pypi.org otherwise

from hwpx import HwpxDocument  # noqa: E402

SLOT = re.compile(r"\{\{([^{}]*)\}\}")


class TemplateProblem(Exception):
    pass


def _text_places(doc) -> list:
    """Every paragraph: body, table cells, text boxes, headers, footers, notes, master pages."""
    return [place.paragraph for place in doc.text.iter_paragraphs()]


def slots(doc) -> list[str]:
    return [name for p in _text_places(doc) for name in SLOT.findall(p.text)]


def build(template: str, single: dict[str, str], blocks: list[dict], properties: dict) -> bytes:
    """blocks: {"kind": <sample's name>, "text": ...} or {"kind": "table", "rows": [[...], ...]}."""
    doc = HwpxDocument.open(template)
    kinds = ["body", *dict.fromkeys(b["kind"] for b in blocks if b["kind"] != "table")]
    samples = {}
    for p in doc.paragraphs:
        name = SLOT.fullmatch(p.text.strip())
        if name and name[1] not in single:
            if name[1] in samples:
                raise TemplateProblem(f"two samples named {name[1]}")
            samples[name[1]] = p
    if missing := [kind for kind in kinds if kind not in samples]:
        raise TemplateProblem(f"no sample for {missing}")
    tables = [t for t in doc.tables if t.cell(0, 0).text.strip() == "{{th}}"]
    if len(tables) != 1 and any(b["kind"] == "table" for b in blocks):
        raise TemplateProblem("the template needs one sample table")

    # Single values first: text that goes in later is never searched for a slot.
    for p in _text_places(doc):
        if any(name in single for name in SLOT.findall(p.text)):
            p.text = SLOT.sub(lambda m: single.get(m[1], m[0]), p.text)

    last = samples["body"]
    for block in blocks:
        if block["kind"] == "table":
            last = _add_table(tables[0], last, block["rows"])
        else:
            last = samples[block["kind"]].copy_to(last)
            last.text = block["text"]
    for sample in samples.values():
        sample.remove()
    for table in tables:
        table.paragraph.remove()

    doc.tables.fix_page_overflow(scope="edited")
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc.parts.clear_document_metadata(keep=())  # the template's author, title, dates
    doc.parts.set_document_metadata(created_date=now, modified_date=now, **properties)
    doc.parts.clear_preview()                   # the template's text and first page
    doc.media.remove_unused_images()
    doc.shapes.remove_unused_charts()
    return doc.to_bytes()


def _add_table(sample, after, rows):
    """The sample has two columns: a header row of {{th}} and a body row of {{td}}."""
    table = sample.copy_after(after)
    width = table.width
    if len(rows[0]) > 2:
        table.insert_columns(1, len(rows[0]) - 2, copy_content=True)
    if len(rows) > 2:
        table.insert_rows(1, len(rows) - 2, copy_content=True)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    table.set_width(width)  # inserted columns widen the table, off the page
    longest = [max(4, *(_units(row[c]) for row in rows)) for c in range(len(rows[0]))]
    table.set_column_widths([min(n, 40) for n in longest])
    table.set_row_heights([_height(row, table.column_widths) for row in rows])
    table.set_header_rows(1, repeat=True)
    return table.paragraph


def _units(text: str) -> int:
    """Rough width of the longest line: a Korean character counts two."""
    return max(sum(2 if ord(ch) > 0x1100 else 1 for ch in line) for line in text.split("\n"))


def _height(row: list[str], widths) -> int:
    """Lowest height of a row. Inserted rows keep the sample's, and Hangul lays a table out by the sum."""
    margins, line, half = 1020, 1600, 550  # HWPUNIT, for text of 10 to 11 points
    lines = [sum(1 + _units(part) * half // max(half, width - margins) for part in text.split("\n"))
             for text, width in zip(row, widths, strict=True)]
    return max(lines) * line + 282
```

- The numbers and marks (`Ⅰ.`, `가.`, `〈표 1〉`) are already in `text`: §5 makes them.
- A slot split over several runs is found, because `paragraph.text` joins them. Replacing text in the XML misses it.
- The table keeps the sample's width. For a table with one long column, weights beyond 40 change nothing.
- Inserted rows change the row count and not the table's stored height. Without `set_row_heights` a table of six
  rows kept the height of two: it was drawn flat, and the page estimate was one page short. `line` and `half`
  fit text of 10 to 11 points; a template with larger cells gets its own numbers.
- To fill a given form (rule §4.10): `doc.fields.fill(value, name=...)`, `doc.fields.fill_cell(value, name=...)` or
  `doc.tables[n].cell(r, c).text`, then `doc.save(path, mode="patch", fallback="error")`, which refuses to rewrite the
  parts nothing changed in. `doc.tables.map()` counts tables inside cells too; pick by `doc.tables.with_nested`.
- Page estimate: `hwpx.experimental.estimate_pages(doc)`. Read `unsupported` and `warnings` with it. Its names may
  change in any version, so only `LayoutEstimator`'s adapter uses it.
- A Hangul chart: `doc.shapes.add_chart(chart_xml)` takes the chart part in the office standard's XML
  (`c:chartSpace`).

## 5. Korean forms

`docgen/forms.py`:

```python
import datetime
import re

_DIGITS = "영일이삼사오육칠팔구"
_FINAL = {"0": "ㅇ", "1": "ㄹ", "2": "", "3": "ㅁ", "4": "", "5": "", "6": "ㄱ", "7": "ㄹ", "8": "ㄹ", "9": ""}
_PAIRS = {"은": "는", "이": "가", "을": "를", "과": "와", "으로": "로"}  # after a final consonant, after none


def with_particle(value: str, particle: str) -> str:
    """particle is the form after a final consonant: 은, 이, 을, 과, 으로."""
    word = re.sub(r"\([^)]*\)$", "", value.strip())  # "29일(화)" is read as "29일"
    last = word.rstrip("」』\"'.")[-1:]
    if "가" <= last <= "힣":
        code = (ord(last) - ord("가")) % 28
        final = {0: "", 8: "ㄹ"}.get(code, "x")
    elif last in _FINAL and last:
        final = _FINAL[last]
    elif last == "%":
        final = ""
    else:  # a Latin letter or a sign: how it is read is not known
        return f"{value}{particle}({_PAIRS[particle]})"
    if particle == "으로" and final == "ㄹ":
        final = ""
    return value + (particle if final else _PAIRS[particle])


def in_hangul(number: int) -> str:
    """113560 -> 일십일만삼천오백육십"""
    if number == 0:
        return "영"
    groups, result = ["", "만", "억", "조"], ""
    for unit in groups:
        number, part = divmod(number, 10_000)
        text = ""
        for small in ("", "십", "백", "천"):
            part, digit = divmod(part, 10)
            if digit:
                text = _DIGITS[digit] + small + text
        if text:
            result = text + unit + result
    if number:
        raise ValueError("too large")
    return result


def money(won: int) -> str:
    return f"금{won:,}원(금{in_hangul(won)}원)"


def date(day: datetime.date) -> str:
    return f"{day.year}. {day.month}. {day.day}.({'월화수목금토일'[day.weekday()]})"


def wrong_weekdays(text: str) -> list[str]:
    found = []
    for m in re.finditer(r"(\d{4})\. ?(\d{1,2})\. ?(\d{1,2})\. ?\(([월화수목금토일])\)", text):
        try:
            if date(datetime.date(int(m[1]), int(m[2]), int(m[3])))[-2] != m[4]:
                found.append(m[0])
        except ValueError:
            found.append(m[0])
    return found
```

After a word in Latin letters the reading is not known, so both particles appear: `AI은(는)`. The kind's word list can
give the reading.

## 6. Saving

`adapters/files.py`:

```python
import os
import tempfile
from pathlib import Path


def create_new(path: Path, data: bytes) -> None:
    """Fails with FileExistsError if the name exists by now."""
    with open(path, "xb") as f:
        f.write(data)


def replace(path: Path, confirmed: tuple[int, int], data: bytes) -> None:
    """confirmed is (size, st_mtime_ns) when the person said yes."""
    now = path.stat()
    if (now.st_size, now.st_mtime_ns) != confirmed:
        raise RuntimeError("changed since it was confirmed")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # PermissionError on Windows while Hangul has it open
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
```

`PermissionError` in `replace` means that another program holds the file. The draft is kept and another name offered.

## 7. Preview

`rhwp.Document.from_bytes(data)`, then `page_count` and `render_png(page)`, in a child process (`module-rag.md`
§4.2 if copied; else a `spawn` child with a time and memory limit): it is native code.

- It draws with the fonts of this PC. When a font of the document is missing, Korean can come out blank with no
  error. Compare the fonts the document names with the installed ones first and show the missing ones; when the
  self-check's page has no ink where its Korean line stands, the preview is switched off with the reason.
- The Linux wheel of version 0.8.1 does not load without the system's freetype loaded first
  (`undefined symbol: FT_Palette_Data_Get`). Without it the app runs with no preview.

## 8. Build, self-check, opening in Hangul

- PyInstaller: `python-hwpx` brings its own hook; no line is needed.
- The entry script sets `HWPX_NO_UPDATE_CHECK` before any other import, children included. A network guard, where the
  project has one, is installed first.
- `--self-check` additions: for each shipped template `problems()` is empty; `build()` with a table of 100 rows
  and 5 columns; the bytes opened again hold every value, no slot, `too_wide()` is empty; the template's author
  is not in the unpacked bytes.
- Then the human opens one result per template in Hangul. AIGenEnv's own three samples show only that the method
  works; this shows that the project's template does. Ask in their language:

  ```
  이 파일을 한글에서 열어 봐 주세요: <path>
  1. 경고 없이 열리나요?  2. 표가 종이 밖으로 나가거나 납작하지 않나요?  3. 글꼴과 간격이 기관 문서와 같나요?
  4. 몇 쪽인가요? (앱의 추정: <n>쪽)
  ```

  "Made in a newer version" is not damage: it is the version mark (§3).

  Record in `DECISIONS.md`: template, library version, Hangul version, date, answer.

## 9. Tests

- Import the adapter in a fresh process with name lookup replaced by a function that records and raises, with `CI` and
  `HWPX_NO_UPDATE_CHECK` removed from its environment: nothing is recorded. With `CI` set the check switches itself
  off, and the test would prove nothing.
- Tables of 2 and 12 columns by 1 and 200 rows; a value holding `{{title}}`, `<b>` and `&`.
- Particles: 20명은, 35%가, 8로, 서울로, 29일(화)과. Money: 113,560 and 100,010,000. A weekday that is wrong and a
  30 February.
- Two slots alone on one line, `{{date}}  {{dept}}`: both filled, the line still there.
- After `build()`, title, date, department and every other single value stand in the file read again, not only
  the blocks.
- Templates with a memo, a script, an embedded object, a missing slot: each named.

## 10. When Hangul says "damaged"

1. Did code edit XML itself? Stale line positions are the usual cause: `paragraph.clear_layout_cache()` for each
   paragraph it touched.
2. Does the untouched template open? If not, the template is the cause.
3. Halve the blocks until the one that breaks is found. Make a test from it, then look in the library's known traps
   and issues.
