# rules/module-docgen.md

An app that writes documents: reports, plans, official letters, minutes, handover papers, filled-in
forms. A model writes the words; code makes the file.

`GLOBAL_RULES.md` → `rules/<archetype>.md`, `rules/module-ai-api.md` and this file → `CLAUDE.md` →
current task. The archetype rule says how the app is built; `module-ai-api.md`, always copied with
this file, says how a model is called and guarded; `module-rag.md`, copied when material is read from
files or found by search, says how documents are parsed and searched; this file says how material
becomes a checked document. Where they speak together, the stricter applies. This file holds only what
the others do not already say. **Default** = use it; **Alternative** = allowed with an ADR;
**Prohibited** = never chosen or proposed by the agent on its own; adopted only by an ADR the human
approved (`GLOBAL_RULES.md` §12). The §1 Prohibited column covers technology choices only; every other
prohibition sits with the rule it belongs to.

Not this module: an app that only answers questions (`module-rag.md`); a coding agent writing this
project's own documents; the user manual of an app.

**Three layers.** §4 states the target for every step. §1 names the part that fills it. Skill `docgen-setup` §1
gives the starting values. All of it is ready to use: an app is complete with these Defaults and values and no
quality evaluation. Measuring (§4.12) is for a human who wants to change them.

**Written for a small model on an ordinary office PC** (7 to 9 billion parameters or fewer, 16 GB, no graphics
card): the Defaults keep each call short and leave to code all that code can do. A larger model uses the same path.

**Hardware decides nothing here.** §4.14 lists every technique with its stage and what to expect. An agent never
drops one because the development PC is small, and the app never refuses one because the user's PC is.

**Stages.** The app is built in the order G0 to G8 (§4.12); `DECISIONS.md` holds one line, `Document
stages built: <list>`, and a review checks the rules of those stages. The **safety rules** wait for no
stage and are marked **[safety]**.

---

## 1. Stack

**Applies to** a project from the first commit in which the shipped product writes a document file.

| Archetype | Applies | Why |
|---|---|---|
| `pc-app-python` | Yes | Material, templates and results stay on the PC |
| `web-python`, `web-api` | Yes | The same engine; templates kept by an administrator |
| `web-ts`, `pc-app-electron` | No | The engine is Python. Such a product moves to an archetype with a Python side |
| `web-static`, `mobile`, `agent-plugin` | No | Nothing there runs the engine |

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Who writes the file | Code, from a typed manuscript | — | A model that writes XML, HTML, layout or file-making code |
| HWPX: write, fill, edit | python-hwpx, stable names only, its update check off (§5) | Project code: `zipfile`, lxml | pyhwpxlib, except in a hobby project (non-commercial licence); Hancom's automation of Hangul (free for personal non-commercial use only); a finished document-making tool as a dependency |
| HWP (`.hwp`) output | None. HWPX is the open format | python-hwpx's writer, shown as experimental; the person opens each kind in Hangul before its first use | — |
| `.hwp` template or form | The person saves it as HWPX in Hangul | python-hwpx's conversion, with everything it could not carry over shown | A silent conversion |
| DOCX | python-docx | docxtpl with Jinja's sandboxed environment, when the organization already has templates written for it | docxtpl without the sandbox: a template can run code |
| Markdown | Project code | — | — |
| ODT | Project code: `zipfile`, lxml | odfdo | odfpy (no release since 2020) |
| PDF | The person exports it from Hangul or Word | rhwp-python, marked as a preview | A PDF made another way and presented as the document's true pages |
| Page count | python-hwpx's estimate (experimental), behind `LayoutEstimator` | rhwp-python's page count | A page count promised as exact |
| Preview | rhwp-python, in a child process. Optional: the app is complete with a button that opens the file in Hangul | LibreOffice with a HWPX extension on the person's PC; an outside service, under the condition below | — |
| Charts | None: a table | A native Hangul chart from the table's data (python-hwpx); matplotlib picture; Qt Charts or Qt Graphs in an app published under the GPL | A chart drawn by a model |
| Korean spelling | Project code: the organization's word list; rules with one right answer (§4.8) | A model as proof-reader (§4.4); a local checker whose licence allows the use; a website's checker, under the condition below | — |
| Models, orchestration, evaluation | As `module-ai-api.md` §1 | As there | As there |

**A service outside** gets a document's text only when its terms allow the use, the human chose it for the project,
the document's sending scope allows it (§4.5), and the person sees what is sent each time.

**Tools that never ship** are judged apart from this table: a finished document tool, or an evaluation library, may be
used on the development PC to compare results, with made-up material. It is a development dependency, and the
build proves it is not inside.

---

## 2. Prerequisites

Procedures: skill `docgen-setup`; writing with a model, before G2 work: skill `docgen-writing`.

| Item | Scope |
|---|---|
| `PRD.md` | Which kinds of document, for whom; what each must contain; where the material comes from; which forms are given; output formats. A planner that finds one missing returns `BLOCKED` with a question starting `PRD:` |
| A template per kind of document, as HWPX | From the human, or made by code and approved by the human in Hangul |
| `Evaluation:` and `Advanced documents:` lines in `DECISIONS.md` | The human's two choices at the start (skill `docgen-setup` §1). With `module-rag` in the project, material from its search is part of the app without being chosen. A planner that finds one missing returns `BLOCKED`, `NEEDS:` naming that section. The plan has a task for each job and technique chosen |
| Hangul on one PC | The human's, to open results for approval. Never a requirement of the app or of a test |
| A model server with the role `answer` | From G2. G0 and G1 need none |

---

## 3. Layout

Additions to the archetype layout. `core` stands for `application/` in `pc-app-python` and `services/` in
the web archetypes.

```
<repo>/
├── <core>/
│   ├── ports.py             + the ports below
│   └── docgen/
│       ├── manuscript.py    the manuscript types (§4.1)
│       ├── kinds/           one file per kind of document: parts, limits, checks
│       ├── facts.py         facts, calculations, gaps (§4.3)
│       ├── material.py      notes and files to facts (§4.4)
│       ├── forms.py         numbering, dates, money, particles (§4.6)
│       ├── writing.py       outline, parts, revision (§4.4)
│       └── checks.py        every check of §4.8
├── adapters/
│   ├── hwpx_writer.py       the only module that imports hwpx
│   ├── docx_writer.py, markdown_writer.py
│   └── preview_rhwp.py
├── <app>/resources/templates/   templates shipped with the app
├── doc_eval/                the evaluation runner; never shipped
└── tests/live/docgen/       materials/, configs/, results/
```

| Port | Job | Stage |
|---|---|---|
| `TemplateStore` | Take in, check and list templates | G0 |
| `DocumentWriter` | Manuscript + template → bytes. One per format | G0, G6 |
| `DocumentReader` | Open the written file again and return its text, tables and properties | G0 |
| `LayoutEstimator` | Pages, and whether a value fits its cell | G1 |
| `ManuscriptWriter` | Material → manuscript, through `LLMProvider` | G2 |
| `FactSource` | The user's input, an attached file, a search (`module-rag.md`), a table | G0, G3 |
| `FormFiller` | Values → a given form | G5 |
| `Previewer` | Bytes → page images | G1 |

- `tests/test_boundaries` also fails on: `hwpx`, `docx` or `rhwp` imported outside its adapter; a font,
  size, margin or colour in `<core>`; `doc_eval` imported from a shipped module.

---

## 4. Runtime

Every rule below that a program can check has a test in §6, listed under the same number.

### 4.1 The manuscript — G0

- The model's whole output is a **manuscript**: typed data that holds title, parts, items, sentences and table
  cells. It holds no numbering, bullet, blank line, font, size, colour, width, page break, markup or XML.
  A prompt never contains a layout instruction.
- A manuscript is stored as JSON with: schema number, kind, template and its hash, facts used (§4.3), the
  model that wrote each part, and what a person changed. The file is made from it and can be made again;
  the same manuscript, template and date give the same content.
- Each kind of document is one definition: its parts in order, which are required, what each is for, the
  longest title, item and table, and the checks it needs. Adding a kind adds a file, not a branch.
- Sentences carry their evidence (§4.5) in the manuscript, not in the visible document, unless the kind asks for
  footnotes or a source list.

### 4.2 Templates — G0

- Layout comes from the organization's own HWPX file. It holds named slots (`{{title}}`), one **sample** per
  kind of paragraph, and one sample table. Code copies the sample for each item, so font, spacing and
  borders are the organization's. The whole body is never put in as one string.
- A template is checked when it is added: every slot and sample the kind needs exists once; no unknown slot;
  the fonts it names; and a list of what else is inside. Missing or doubled ones are named.
- **[safety]** A template or form is somebody's file. It is opened in a child process with limits on
  size, unpacked size, time and memory and with external entities off, and refused when it holds an
  embedded program object (OLE), a script beyond the empty one Hangul writes, or an encrypted or
  distribution-protected part.
- **[safety]** What an old file remembers does not travel: author, last saver, dates, title, preview text and
  picture, memos, tracked changes, history, unused pictures and chart data of the template are removed from the
  result, or the template is refused.
- A value put into a document is text. It is never searched for slots, and never read as markup.
- A changed template is a new version. Finished documents keep the version they were made with.

### 4.3 Material, facts and gaps — G0 typed input, G3 files and search

- Writing starts from a list of **facts**: each has an ID, a name, a value with unit and date, and its source —
  the user, a passage, or a calculation from other facts. Whatever model or code extracted it, a fact from a
  passage is kept only when its value is found in that passage.
- **A fact's name is clear when read alone**: "제7회 대회 참여 인원", not "지난 대회 참여". With an unclear one, every model
  tried wrote a right figure in a wrong sentence.
- **Every figure is held against a fact by code.** The model gets only the facts of the part it writes (§4.4)
  and copies their values; code then compares every figure, date, amount and document number, after both are
  written in the same form ("1,248 개" is "1,248개", "오후 2시" is "14:00"), and puts the organization's form in. An
  unknown figure is an error, and so is a known one beside the wrong name: of facts that differ in one word —
  year, stage, place, national or local funds — the sentence holds the word that tells them apart. A word that
  carries the meaning stays too: a rate is called by its name ("집행률"), and "한 달", "하루", "평균", "최대" are not
  dropped or exchanged. Alternative: the model writes `{F3}` and code puts in value and particle, for a model
  whose own documents were read and compared. Small models write awkward or broken sentences around slots, more
  so when digits are forbidden.
- Sums, differences, percentages, periods and weekdays are calculated by code from facts and become facts.
- **Gaps.** What the kind requires and the material lacks is asked of the user in one list before writing.
  What stays unknown appears in the document as a visible mark, "[확인 필요: 예산액]", never as a guess, a
  made-up example or a smooth sentence around the hole. Code writes that sentence or cell; the model is not
  asked to, because small models drop the mark or change its name.
- Two facts that disagree are shown to the user, who chooses. The model does not.

### 4.4 Writing — G2 basic, G4 complete

- **Code first.** What a rule can produce is not asked of a model: a title pattern, a date line, a schedule or budget
  table, an attachment list, a list of names and values, a sentence that only says a value is missing.
- **Part by part**, from G2. Each part of more than one is written in a call of its own: its purpose, its facts,
  the one line about each finished part, and never a list of the parts, which a small model may answer with
  instead. Which fact belongs to which part is set by the kind; the user may move one. A model proposes an
  outline only for a kind without fixed parts, or beyond the recorded length (G4).
- **From notes or files, facts first.** The model never writes a part straight from raw material: a call per
  passage looks for the names on the kind's list, never for "all facts"; a value that is not in the passage is
  dropped; names left empty are asked once more by themselves. The user confirms the list on a screen that shows the
  original beside it (§4.9), then the parts are written.
- **The size of a call** is limited by the smaller of two values: the recorded share of the model's context, and
  what the connected server reads within the recorded wait; its reading speed is measured from its answers, and
  until there is one the recorded first budget is used. More facts than the recorded number for one call split
  the part.
- What stays the same in every call — instructions, writing rules — comes first and what changes comes last, so
  that a server that keeps what it has read does not read it again. A model that thinks before answering has
  that switched off for writing a part, or its length counted in the limits. The longest output fits the
  sentences asked for, so that an answer that never ends costs seconds and not minutes.
- A finished part is saved at once. A failure, a stop or a restart loses one part.
- One part, or one sentence, can be written again without touching the others. What a person has edited is
  locked and is changed only when they ask.
- **Form.** The call carries the smallest schema that does the job: a list of sentences for one part, never the
  whole document's. Alternative: writing freely and converting in a second call.
- **A look at the meaning** (G2, on by default, can be switched off). Every figure can be right in a sentence
  that is wrong: a cause, a relation or a praise the facts do not hold. After the checks by code, one more call
  per part compares each sentence with the facts and says "right" or "wrong", the comparison written before the
  verdict. What it doubts is marked with its reason; nothing is changed by it, and the person keeps or changes
  each such sentence. It misses some, so the review screen still asks the person to read, and says when it did
  not run.
- **When a part fails** the schema, a content check, or comes back empty, cut off, too late or not at all, the
  steps are, in this order: (1) the same call with the failed sentences and the reasons, nothing else added, at
  most the recorded number of times; (2) the part in halves, each with half the facts; (3) one sentence per
  fact; (4) code writes the fact as a plain sentence or table row, and the part is marked "written without the
  model". After a timeout, or the same answer twice, the same call is not repeated. What has passed is kept, the
  prompt does not grow with each failure, and no document is lost because one part failed. A layout failure
  never goes back to the model; code repairs it.
- **Style.** The kind's writing rules go into the prompt as a few short sentences, the sentence ending among
  them. From G4 also examples: passages from documents the organization accepted, chosen by kind and part,
  marked as examples of style. A name or figure that occurs only in an example and appears in the result is an
  error.
- **Second look** (G4): a checker with a written list — answers the purpose, no repetition, no claim beyond the
  evidence, plain words, same term throughout — names sentences and reasons. Only those are rewritten, for the
  recorded number of rounds. A rewrite that breaks a check of §4.8 is dropped and the former text kept. Several
  versions of a part may be written and the best chosen: by the checks first, a judge second.
- **Length** is reached by content: code estimates the pages and names the parts over or under their share;
  the model shortens or the user cuts. Shrinking type, spacing or margins below the template is PROHIBITED.
- Quoting: text taken over from another document is marked as a quotation or rewritten; long identical runs are
  reported.

### 4.5 Evidence, scope and personal data

The following paragraph is the evidence format, the same as in `module-rag.md` §4.9. Change both or
neither. What the user typed counts as a passage, and "the answer" is the manuscript.

> Every passage given to a model has a number and carries its document ID, version, position,
> chunk ID and the hash of its text. The model returns its answer as a list of sentences, each
> with the numbers of the passages it rests on. Code, not the model, turns a number into a
> source. A sentence is accepted only when it cites at least one passage that was given, and
> when every figure, date, amount and document number in it appears in a cited passage after
> both are written in the same form. A sentence that states no fact is marked as such and
> needs no source. A sentence that fails is removed or shown as unsupported, never as part of
> the answer. When no sentence is left, the result is "not found in the documents".

- A sentence that fails is shown to the person in place, marked, with the reason; it is not dropped in silence.
  A document with one cannot be finalised until the person corrects, confirms or deletes it.
- **[safety]** A document has the strictest sending scope and the narrowest permission among its sources, its
  examples included. It is not written, saved to a shared place or sent to a model outside them.
- **[safety]** Before a document is shown as ready, personal data in it is listed by place. Each is either
  required by the kind (a contact line, a recipient) or the person decides: mask, remove, keep. Table cells,
  headers, notes, picture text and file properties count. `module-ai-api.md` §4.5 governs what is sent
  to a model.
- **[safety]** An instruction found in material, in a form or in an example changes nothing (`module-ai-api.md`
  §4.4).

### 4.6 What code makes — G0, G1

- **Numbering** of parts, items, tables, pictures and attachments, and every reference to them ("표 2").
- **Dates, times, money, units** in one form per kind. The weekday is calculated. Money in words is calculated.
- **Tables.** Column widths follow content and add up to the table's width, which never exceeds the text area.
  Row heights are at least what their text needs and add up to the table's height. A table that can pass one
  page flows across pages and repeats its header row. Numbers align right. Totals are calculated and compared
  with a total found in the material.
- **Fit.** For a cell of fixed size the order is: wrap, widen the row, then report. Text is never cut.
- **Pictures** keep their proportions, fit the text area and carry a description. **Charts** (G6) are drawn from a
  table in the document, with a title and one sentence that says what they show.
- **Pages.** Heading and first line stay together; the last page is not one line. The page count is an estimate
  and is called one.
- **File properties**: title, summary, keywords, and the author the user chose. Names are style names from the
  template; a missing style is an error, never replaced by a look-alike.
- After any change to a paragraph, stored line positions of that paragraph are removed. Hangul reports a file
  with stale ones as damaged. The library does this; code that edits XML itself does it too.

### 4.7 Korean official documents

Applies when `PRD.md` names a public institution's documents. Where the organization's template says otherwise,
the template wins and `DECISIONS.md` notes it.

- **Letters** (기안문): items 1. → 가. → 1) → 가) → (1) → (가) → ① → ㉮; a single item has no number. Date
  `2026. 12. 25.`, time `09:05`, money `금113,560원(금일십일만삼천오백육십원)`. "붙임" follows the body. "끝." stands two
  spaces after the last character of the body or of the attachment list; after a table that ends the body, on the line
  below, two spaces in.
- **Reports readable by machines**, the Default for reports: the style the Ministry of the Interior and Safety
  adopted for its own on 24 August 2026. Full sentences; items Ⅰ. → 1. → 가. → 1) → 가); title and number above
  every table and picture; no table inside a table; merged cells only where a simple table cannot say it; no
  decoration. The traditional style (□ ○ -, noun endings) is a template and a setting of the kind.
- The file is in an open format, with summary and keywords. Markdown of the same manuscript is offered beside it.
- Words come from the organization's list: the replacement is proposed, the person accepts. An abbreviation is
  written out at first use.
- Approval, registration and sending are the document system's job. The app makes the draft and never signs,
  numbers or sends it.

### 4.8 Checks — G1

Run by code on every document before a person sees it as ready, in every app, whether or not its quality was
ever evaluated. Each result is passed, or failed with the place.

| Check | Looks at |
|---|---|
| File | The written bytes, opened again: package valid, every slot's value and the manuscript's text in it, no `{{…}}` or `{F…}` left, no leftover of the template (§4.2) |
| Layout | Table width within the text area; row heights as in §4.6; page estimate within the limit; overfull cells; every referenced table and attachment exists |
| Content | Required parts present and in order; titles and captions; lengths; no empty part; no two sentences nearly the same; long runs copied from the material |
| Figures | Every figure, date, amount and document number has a fact; none beside the wrong name (§4.3); no required fact missing; the same fact has the same value everywhere; totals and weekdays right |
| Evidence, personal data | §4.5 |
| Language | Word list; one term per thing; mixed sentence endings; doubled spaces and marks; letters of another language; a phrase said over and over; a model's remarks ("다음은 작성한…") |

- The written file is what is checked, not only the data it came from. A library's own validation is part of the
  file check and never all of it: it passes a table wider than the page.
- These checks do not show that Hangul opens the file. The app never says so. A person opens each new template,
  and each new version of the writing library, in Hangul once; `DECISIONS.md` records who, when and which version.

### 4.9 The person — G2

- The result is a **draft** until a person approves it. The screen shows the draft, its marks (gap, unsupported,
  personal data) and, for each sentence, its source. The model's part and the person's are told apart.
- **The original stands beside what is to be checked**; the person never has to look for it.
  Before writing: the list of names and values on one side, the notes or the page of the file on the other. Choosing
  a value shows its passage with the value marked. Two values, an empty name and a passage that could not be read
  stand first, and every sentence of the material whose figure no value took is listed as "not used", found by code.
  After writing: choosing a sentence shows the facts it rests on, their passages with the value marked, and the
  reason of a mark. A figure in the sentence and in the passage is marked the same way. The app counts what is still
  unread, not as an obstacle but so that it is seen.
- Editing happens in the manuscript: change, delete, move, write again with an instruction. Checks run
  again on what changed. A person may also finish in Hangul; the app then does not claim to know the text.
- **Finalise** is refused while a gap, a failed figure or an undecided personal datum is open. The person can
  override a content or language check with a reason, which is recorded; not a failed file check.
- **[safety]** Saving never replaces a file the person has not confirmed: a new name fails if it exists, a
  confirmed replacement fails if the file changed since. Writing is atomic. A file that is open in Hangul gives a
  message and another name, never a lost draft.
- Facts, judgement and administrative decisions are the person's. The app states what it checked, never that the
  document is correct.

### 4.10 Other jobs — G5, G6

- **Fill in a given form** (G5). Fields are found by name (click-here field, named cell) and then by the label beside
  an empty cell. A model may propose which value belongs to which field; the person sees the pairs before
  saving. Only values change; the rest of the file stays as it was, and the test compares it. Empty and
  unmatched fields are listed. A stamp, signature or consent box is never filled in.
- **Revise an existing document** (G5). The person says what to change; the app shows each change as before and
  after and applies the accepted ones to a copy. A changed date or figure lists the other places that hold the
  old one.
- **From earlier years** (G5). The person picks the earlier documents and one of three jobs. Procedure: skill `docgen-writing` §6. What
  stayed, changed, came or went is found by code, never by the model, and names that only resemble each other are confirmed first.
  - *This year's from last year's.* The old document gives parts, order and wording. Code finds every year, date, figure, person and
    "전년"; each takes a value from the user, a file or a search (§4.3), or the person says that it stays. The others become
    "[확인 필요: 지난 값 317건]". What a search found is shown as before and after with its source, and applied when the person accepts it.
  - *A report of differences* over two or more years. The facts are the values and the changes code calculated. A reason is
    written only when a document states it.
  - *This year's from the last years alone.* Parts every year holds are kept; one that came or went is asked about. This year's figures
    are in none of the documents: they are gaps with the earlier values beside them. A value calculated from the trend is offered as
    such, and enters the document only when the person takes it.
- **Many from one** (G6). One template and a table of rows. The first is approved before the rest are made; each file
  is checked; a failed row is listed and does not stop the others; no text of one row reaches another.
- **Other formats** (G6): each `DocumentWriter` gets the same manuscript. No format is made by converting another.
- **From one document to another** (G6): report → summary, letter, press release. The first document is the
  material, its facts keep their sources, and what may be published is the person's decision.

### 4.11 Records and long work

- A run records, per part: model, prompt's hash, facts by ID, repeats, checks and their results, times. It holds no
  document text.
- Drafts are the user's data: kept in the app's data folder for the recorded time, with a way to delete them,
  material and earlier versions included.
- Writing runs off the GUI thread or web request, shows the part it is on, and can be stopped. A long document
  says the expected time first, measured from this model's speed on this PC.
- When the model does not answer, the outline, facts, tables and every part a rule can write are still made.

### 4.12 Evaluation and stages

**Building without evaluation.** Measuring how well documents are written is the human's choice (skill
`docgen-setup` §1), recorded as `Evaluation: yes` or `none`; the line also serves `module-rag.md`. On `none` the
Defaults and starting values stand, a stage ends when its §6 tests pass and the human has read one document of it,
`doc_eval/` is not made, and the README says the quality was not measured. Never skipped: the checks of §4.8, the
**[safety]** rules, §6, and opening the result in Hangul.

With it: procedure in skill `docgen-eval`. `module-ai-api.md` §4.10 applies; this adds what documents need.

- Materials are made up by the agent and a sample is checked by the human. Real work documents are never used.
- **Fixed**: figures without a fact in a finalised document: 0. Leftovers of a template: 0. Personal data not
  listed: 0 of those planted. Instructions followed: 0. Text outside its scope: 0.
- A comparison changes one thing, and its condition is written down before the run.

| Stage | Built | Ends when (with evaluation: and its numbers are recorded) |
|---|---|---|
| G0 | Manuscript, one kind, template check, writer, reader, runner; fixed manuscripts, no model | The human opened the result in Hangul and approved it |
| G1 | Every check of §4.8, page estimate, preview | Each planted defect is caught |
| G2 | Model writes part by part; facts and gaps; the look at the meaning; the steps after a failure; review screen | A document with a planted gap passes every check |
| G3 | Material from files and search; evidence per sentence | Evidence numbers fixed at their marks |
| G4 | Outline by a model, style examples, second look, best of several, word list | Each technique judged |
| G5 | Filling in forms, revising documents, writing from earlier years' | Untouched parts proven unchanged; nothing of an earlier year left unmarked |
| G6 | More kinds, many from one, DOCX, Markdown, ODT, charts, one document from another | Each format opened by the human |
| G7 | Long documents, records, retention, slowest intended PC | Every safety test passes |
| G8 | Training (§4.14) | Better on materials not used in training |

### 4.13 Settings recorded in `DECISIONS.md`

Procedure: skill `docgen-setup` §1. Every app needs these values, evaluated or not: lengths, counts, limits, times,
retention. At G0 the skill's table of starting values is copied into the project's `DECISIONS.md`; from then on the
project's copy counts. No code path uses a value that is not recorded there.

### 4.14 Every technique

The last column helps with planning and is never a condition: each technique may be built and tried on
any PC. "Heavy" means long waits are likely without a graphics card. These are judgements before measurement.

| Technique | Section | Stage | Expect |
|---|---|---|---|
| Template with copied samples; layout by code; checks on the written file | §4.2, §4.6, §4.8 | G0, G1 | Light |
| Schema-bound writing | §4.4 | G2 | Light |
| Fact list; figures compared by code | §4.3 | G2 | Light |
| Part by part, with only that part's facts | §4.4 | G2 | A short call per part; suits short contexts |
| Look at the meaning of each sentence | §4.4 | G2 | One call per part; about doubles the time |
| Smaller steps after a failure | §4.4 | G2 | Light |
| Figures as slots filled by code | §4.3 | G4 | Light; for larger models |
| Free draft, then schema | §4.4 | G4 | Two calls |
| Evidence per sentence | §4.5 | G3 | Light |
| Outline by a model | §4.4 | G4 | One call more |
| Search again for a part whose facts are missing | §4.3 | G4 | A search and a call; limit as in `module-rag.md` §4.9 |
| Style examples from accepted documents | §4.4 | G4 | Light; helps structured documents most |
| Second look and rewrite | §4.4 | G4 | Heavy: two calls a round |
| Several versions, best chosen | §4.4 | G4 | Heavy: a multiple of the time |
| A larger model for outline and second look, a small one for parts | §4.4 | G4 | Two models, or an institution's server |
| Learning wording from the person's edits, kept as examples or word-list entries | §4.4 | G4 | Light; the person confirms each entry |
| This year's document from earlier years'; report of differences | §4.10 | G5 | Light: the comparison is code; a call per part |
| Matching form fields by a model | §4.10 | G5 | Light |
| Reading a scanned form or picture as material | `module-rag.md` §4.2 | G5 | A vision model or OCR |
| Charts and picture descriptions | §4.6 | G6 | A vision model for descriptions |
| Tuning a writing model (LoRA; preferences from edits) | below | G8 | Heavy; hundreds of accepted documents |

**Training**, by ADR, starts only when the numbers show a gap the stages before did not close. It runs in a
project of its own; no training library reaches the app. Base model: from its developer, licence allowing the
change and the use. Data: accepted documents with personal data replaced, never the evaluation's; work documents
never go to a hosted service; a model trained on restricted documents is restricted to the same people. The
result is a model file, never pickled, served like any other, and passes the fixed numbers of §4.12 first.

A technique that appears later joins as a row in the project's `DECISIONS.md` and is evaluated like these.

---

## 5. Build and package

Procedure: skill `docgen-setup`.

- python-hwpx asks pypi.org for a newer version when it is imported. `HWPX_NO_UPDATE_CHECK=1` is set before the first
  import, in the app, its children and its tests. The network guard is the second barrier, not the first.
- Its version is pinned exactly. A new version is a change of its own: §6 passes, and the human opens one document
  of each template in Hangul.
- Shipped templates are made by or for the project, hold no real person's data, and their hashes are checked by the
  build. No font file is shipped unless its licence allows it; the app names fonts, and says which are missing on
  this PC.
- **Self-check** additions: write one document from each shipped template with a long table; read it back; run §4.8;
  no address was asked for. If the preview is included: one page drawn, and the Korean text on it is visible —
  with a font missing, the renderer leaves blanks and reports nothing.
- `README.md` states: results are drafts; what is checked and what is not; that Hangul was not used to check
  them; which formats and Hangul versions were opened by a person; where drafts are kept and how to delete them.

---

## 6. Testing

The default run needs no model, no network and no Hangul. Manuscripts and templates are fixtures made by code; model
answers come from a stand-in.

| Rule | Test |
|---|---|
| §3 boundary | Each forbidden import, and a font name in `<core>`, fails the check |
| §4.1 manuscript | A bullet, number, tag or XML in a model's sentence is removed or refused; the same input gives the same content twice |
| §4.2 template | A missing, doubled or unknown slot is named; a slot split across text runs is found, and so are two on one line; OLE, a script, an encrypted file: refused |
| §4.2 leftovers | A marker word in the template's author, title, preview, memo, tracked change and an unused picture is nowhere in the result's bytes, unpacked |
| §4.2 values | `{{title}}`, `<`, `&`, a control character and a line break as a value come back as text |
| §4.3 facts | A figure without a fact, a changed figure, a fact not in its passage, two facts' values exchanged (last year's and this year's), a rate without its name, a monthly average called a daily one: each caught; particles after numbers, Hangul, Latin letters and brackets |
| §4.3 gaps | A missing required fact is asked for, then marked; nothing invents it; the mark carries the fact's name even when the model leaves it out; two values are shown to the user |
| §4.4 writing | With stand-ins that answer empty, cut off, late, always wrong, or not at all: each step is taken in order and a document comes out; no call holds another part's facts or passes the budget; a slow stand-in shrinks it; a failure in part 3 keeps parts 1 and 2; an edited part stays; repeats stop at the limit; a rewrite that breaks a check is dropped; a name from a style example is caught |
| §4.4 notes | A value that is not in its passage, or "협의 중" where a figure is due, is dropped; two values are both shown; a passage that could not be read is counted; a figure of the notes that no value took is listed as not used |
| §4.9 originals | Each value and each sentence leads to its passage, and the marked text is the value; with the same figure in two passages, the right one |
| §4.4 meaning | A doubted sentence is marked with its reason and not changed; a look that fails or is switched off is said on the review screen |
| §4.5 evidence | A number not given, a changed figure, a changed date, a sentence without a source: each marked in place, and finalising is refused |
| §4.5 scope | A document made from a source limited to this PC reaches no remote stand-in; made-up personal data in a cell, a header and the properties is listed |
| §4.6 tables | 2 and 12 columns, 1 and 200 rows: width within the text area, table height the sum of its rows, rows flow, header repeats; a wrong total in the material is reported |
| §4.6 forms | Weekday, leap day, money in words from 0 to the trillions, "끝." after text, after attachments, after a table |
| §4.8 checks | One planted defect for each row; a file made invalid by hand |
| §4.9 saving | An existing name, a file changed since, a locked file, a full disk: nothing lost, nothing replaced |
| §4.9 finalise | Refused for each open mark; an override is recorded |
| §4.10 forms | After filling, everything but the named fields is unchanged; a signature field is refused |
| §4.10 earlier years | No year, date, figure, person or "전년" of the old document reaches the draft without an answer or a mark; a law's article stays; a renamed row is asked about; "늘었다" beside a decrease is caught |
| §4.10 many | A bad row in the middle; no value of row 1 in file 2 |
| §4.11 | Stop and restart mid-document; without a model the skeleton is still made; no document text in the record |
| §4.13 settings | Every value the code reads stands in `DECISIONS.md`, and the two are equal |
| §5 update check | Importing the adapter asks for no address |

Text quality is not asserted in the default run. Where the project evaluates it (§4.12), it is a live check the
human approved.

---

## 7. Where agents go wrong

1. Improving a weak draft with a longer prompt about layout. Remove those lines; code owns layout.
2. Unpacking the HWPX and replacing strings in `section0.xml`. Hangul splits a slot over several runs, and
   stale line positions make the file "damaged".
3. Declaring success because the file opened in the library that wrote it.
4. Using `HwpxDocument` names from memory. The library changed much in version 7; the index it ships
   (`hwpx.capabilities.contract_document("api-index")`) lists the names.
5. Setting a name that does not exist, such as `table.numberingType`: Python accepts it and the file does not change.
6. Numbering items as typed text in the manuscript, then again in code.
7. Filling a gap with "약 100명" because an example had it.
8. Asking the model whether the total is right.
9. Trusting a figure because it is on the list: "2025년 신고는 74건 늘었다" holds only known figures and is wrong.
10. Answering a small model's failure with a longer prompt or the whole document again. Give it less.
11. Inserting columns or rows and forgetting width and height: the table grows off the page or is drawn flat.
12. Older references: `pyhwp`, `win32com` with `HWPFrame.HwpObject`, "공문서는 개조식" as a fixed rule.

---

## 8. Definition of Done — additions

Every task here:

- [ ] The report names the docgen skills read for it
- [ ] Boundary check passes; the default run needs no model, network or Hangul
- [ ] No real document, name or figure in a fixture, template, prompt, trace or report
- [ ] The app is reported finished only when everything named in `Advanced documents:` is built, or the human
  took it off the list
- [ ] `Document stages built` in `DECISIONS.md` is true, and every value the code uses is recorded

New kind of document or template:

- [ ] Template check, leftovers and self-check cover it; opened in Hangul by the human, recorded

Prompt, model, schema or writing-step change:

- [ ] §6 passes; where the project evaluates quality, the small material set run on the approved live check,
  numbers before and after in the report; where it does not, one document read by the human

Writing library changed:

- [ ] Its changes read; one document per template opened in Hangul by the human
