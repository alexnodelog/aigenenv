# rules/module-rag.md

An app that finds passages in documents and answers from them with sources: the user's own
folders on a PC, or an organization's documents on a server.

`GLOBAL_RULES.md` → `rules/<archetype>.md`, `rules/module-ai-api.md` and this file →
`CLAUDE.md` → current task. The archetype rule says how the app is built;
`module-ai-api.md`, always copied with this file, says how a model is called and guarded;
this file says how documents become an index and an index becomes a checked answer. Where
they speak together, the stricter applies. This file holds only what the others do not already
say. **Default** = use it; **Alternative** = allowed with an ADR; **Prohibited** = never chosen
or proposed by the agent on its own; adopted only by an ADR the human approved
(`GLOBAL_RULES.md` §12). The §1 Prohibited column covers technology choices only; every other
prohibition sits with the rule it belongs to.

Not this module: calling a model without documents (`rules/module-ai-api.md`); downloading,
running or serving a model (`rules/module-ai-local.md` with `rules/module-model-fetch.md`);
how a coding agent looks through this repository while it works, for which it has its own tools.

**Three layers.** §4 states the target for every stage, whether or not one PC runs all of it
quickly. §1 names the part that fills each stage; an app
replaces one only by its own comparison and an ADR. Starting values come from
skill `rag-setup` §11; the app records them in `DECISIONS.md` (§4.13) and may tune them.

**Hardware decides nothing here.** A technique is in this file because it is known to help, whatever
PC it needs. §4.14 names every technique. A project builds a technique at its stage, or leaves it out
with one line in `DECISIONS.md`; its port stays, so it can be added later. The development PC being
small is never the reason, and the app never refuses one because the user's PC is (§4.10).

**Skills.** Where a section says "Procedure: skill", the builder reads that skill before writing the
code of that section, and the task's report names the skill and the sections read.

**Stages.** The app is built in the order S0 to S13 (§4.12), and each section of §4 names the
stage that completes it. `DECISIONS.md` holds one line, `RAG stages built: <list>`; a review
checks the rules of the stages listed there. A release is possible after any stage. The
**safety rules** wait for no stage: sending scope, permission filter, personal data, removal
of deleted documents, and instructions inside documents hold from the first commit in which
the thing they protect exists. They are marked **[safety]**.

---

## 1. Stack

**Applies to** a project from the first commit in which the shipped product searches documents.

| Archetype | Applies | Why |
|---|---|---|
| `pc-app-python` | Yes | The user's folders, the index and the search stay on the PC |
| `web-python`, `web-api` | Yes, with the database the archetype names | The same engine; one shared index for several people |
| `web-ts`, `pc-app-electron` | No | The engine is Python. Such a product moves to an archetype with a Python side |
| `web-static`, `mobile`, `agent-plugin` | No | Nothing there holds an index. An `agent-plugin` may call the search of an app that does |

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Models: answers, embeddings, reranking | Through the ports of `module-ai-api.md` | — | A model library inside the app (llama-cpp-python, sentence-transformers, PyTorch); Ollama |
| Document sources | Folders; files uploaded to a server | A document store, web pages or a database, each behind its own `DocumentSource` | — |
| ONNX Runtime | The CPU package, for OCR, page layout and the named-entity model | The same runtime for learned sparse and multi-vector models; the package for the declared graphics card (onnxruntime-gpu, -openvino or -windowsml) instead of the CPU one | Two onnxruntime packages together; PyTorch or Paddle in the shipped app, unless the ADR for Docling or page-image search accepts it |
| HWP 5, HWPX | python-hwpx | hwpkit; syhwp for distribution files | pyhwp (AGPL); pyhwpxlib (PolyForm Noncommercial); hwp-hwpx-parser; helper-hwp; Hancom's automation of Hangul (free for personal non-commercial use only); a finished document-reading or search tool as a dependency |
| HWP 3, distribution files (배포용) | rhwp-python converts to HWPX, then python-hwpx | The person saves the file again as HWPX | Leaving such a file out without saying so |
| PDF | pypdfium2 for text, positions and page images; pdfplumber for tables | PyMuPDF, only when the app's whole source is published under the AGPL | PyMuPDF in any other app |
| DOCX, XLSX, PPTX | python-docx, openpyxl, python-pptx | python-calamine, which also reads `.xls` | — |
| ODT | Project code: `zipfile`, lxml | — | odfpy |
| HTML, CSV | Project code: lxml; `csv` | — | A browser started to render a page |
| Source code (§4.16) | tree-sitter with one grammar package per language | tree-sitter-language-pack | A parser made of regular expressions; running or importing the code to read it |
| Documents to blocks | The readers of skill `rag-documents`, on the libraries above | A finished converter such as Docling behind `Parser`, only when the human names it (skill `rag-techniques` §8) | A hosted conversion or OCR API |
| OCR | RapidOCR on ONNX Runtime, with PaddlePaddle's own Korean recognition model | A vision or document-reading model through `module-ai-api.md`, by an ADR its §4.5 asks for. Surya's weights are one such model, only when the purpose in `PRD.md` is personal | Surya in a project whose use is not personal; EasyOCR and others that need PyTorch |
| Page layout; photographed pages | PaddlePaddle's own PP-DocLayoutV3 and UVDoc grid ONNX models | A later version, once its reading order is checked on two-column pages | — |
| Korean word analysis | kiwipiepy 0.24 or later | lindera with ko-dic | kiwipiepy 0.23.2 or earlier (LGPL); FTS5's default tokenizer on raw Korean |
| Keyword index | In SQLite: FTS5 (BM25) over analysed words, plus a `trigram` index. In PostgreSQL: `tsvector`, `simple` configuration, over the same words | Learned sparse beside it. In PostgreSQL: pg_textsearch, or lakebase_text on Neon; a self-run OpenSearch when PostgreSQL is measured too slow | pg_search (AGPL); a search server on a PC |
| Vector index | In SQLite: sqlite-vec inside the app's own file, exact version. In PostgreSQL: pgvector | In SQLite: usearch. In place of pgvector: a self-run Qdrant when PostgreSQL is measured too slow; replicas, partitions, sharding (skill `rag-techniques` §9) | A vector server on a PC; sqlite-vss; pickled index files |
| Knowledge graph | Tables in the same database | In PostgreSQL: Apache AGE | A graph database server |
| File changes | watchdog, plus comparison of folder and index (§4.1) | watchfiles | Notifications alone |
| Index encryption | None: the operating system's disk encryption | sqlcipher3, at security level production | An encryption scheme written by the project |
| Orchestration | Project-owned code | LangChain or LlamaIndex, core package only, every model and store set explicitly in code | Their hosted-service integrations |
| Evaluation | Project-owned code | RAGAS beside it (skill `rag-eval` §8), a development dependency | A hosted evaluation service; an evaluation framework in the shipped app, or in place of the fixed numbers of §4.11 |
| Training (§4.15) | — | sentence-transformers for embedding and reranking models; TRL with PEFT for answer and search models; in a project of its own | A training library in the shipped app; a hosted training service for work documents |

---

## 2. Prerequisites

Procedure: skill `rag-setup`.

| Item | Scope |
|---|---|
| `PRD.md` | Which documents, in which formats; who asks; whether more than one person uses it; whether anything may leave the PC or the institution; whether institution adoption is possible (no line means no). A planner that finds another of these missing returns `BLOCKED` with a question starting `PRD:` |
| `Evaluation:`, `Advanced:`, `Search screen:` and `When ready:` lines in `DECISIONS.md` | The human's four choices at the start (skill `rag-setup` §11). A planner that finds one missing returns `BLOCKED`, `NEEDS:` naming that section |
| A model server with the roles `answer`, `embedding`, `reranker` | Development of the pipeline needs none: tests use stand-ins. Evaluation runs need one. The human starts the model app or gives an address |
| ONNX files: Korean recognition, page layout | From the developer's own page at a pinned commit. Not in the repository; the build fetches and checks them (§5) |
| Evaluation documents and questions | Written by the agent, checked by the human (§4.11) |

**Parts whose licence depends on the purpose.** The agent reads the purpose in `PRD.md` and the licence at
the pinned version, and proposes such a part only where both allow it; the ADR names the condition. A
public institution's work is never "personal", paid or not, and neither is an app anyone may use
free of charge: it passes the part on to people whose use may be commercial. When the purpose changes, the part is
replaced before the next release.

---

## 3. Layout

Additions to the archetype layout. `core` stands for `application/` in `pc-app-python` and
`services/` in the web archetypes.

```
<repo>/
├── <core>/
│   ├── ports.py             + the ports below
│   └── rag/
│       ├── ingest/          changes, cleaning, structure, chunking, enrichment — pure Python
│       ├── query/           rewriting, routing, retrieval, fusion, reranking, context
│       ├── answer/          prompt, citations, verification, correction loop
│       └── config.py        one typed pipeline configuration (§4.11)
├── adapters/
│   ├── documents_fs.py      DocumentSource and change detection
│   ├── parsers/             one module per format
│   ├── ocr_onnx.py          LayoutAnalyzer and OcrEngine
│   ├── words_kiwi.py        word analysis
│   ├── index_sqlite.py      or index_postgres.py: every index port
│   └── children.py          starting and watching parser processes
├── rag_eval/                the evaluation runner; never shipped (§5)
└── tests/live/rag/
    ├── corpus/              made-up and public documents, each with its source
    ├── questions/           questions with expected passages and answers
    ├── configs/             one file per compared configuration
    └── results/             one short summary per run; full traces are gitignored
```

| Port | Job | Stage |
|---|---|---|
| `DocumentSource`, `ChangeDetector` | Read allowed documents only; say what was added, changed, moved, removed | S0, S11 |
| `Parser`, `LayoutAnalyzer`, `OcrEngine` | A file → blocks with their positions | S0, S1 |
| `StructureExtractor`, `ChunkingStrategy`, `ContextEnricher`, `SummaryTreeBuilder` | Blocks → chunks ready to index | S0, S2, S7 |
| `Deduplicator`, `MetadataExtractor` | Same document, versions, fields | S2 |
| `SparseIndex`, `VectorStore`, `MetadataStore`, `GraphStore` | Store, delete, search | S0, S3, S4, S10 |
| `QueryRewriter`, `QueryRouter`, `QueryDecomposer` | A question → one or more searches | S8 |
| `Retriever`, `FusionStrategy`, `ContextBuilder` | Searches → the passages given to the model | S0, S5, S9 |
| `AnswerVerifier` | Check an answer against its passages | S0, S9 |
| `FeedbackStore`, `CacheStore` | What the user marked wrong; reusable answers | S11 |
| `LLMProvider`, `EmbeddingProvider`, `Reranker`, `PiiFilter`, `InputGuard`, `OutputGuard`, `Tracer` | As `module-ai-api.md` §3 | — |

- A port comes with its first stage in the table and the simplest implementation that works, so that a later stage
  replaces one implementation and nothing else.
- The PC app and the server app run the same `<core>/rag/`. What differs is adapters.
- `tests/test_boundaries` also fails on: a parser library, `sqlite_vec`, `onnxruntime`, `rapidocr`,
  `kiwipiepy` or `watchdog` imported outside `adapters/`; a user document opened outside
  `documents_fs`; `rag_eval` imported from any shipped module.

---

## 4. Runtime

Every rule below that a program can check has a test in §6, listed under the same number.

### 4.1 Documents and changes — S0 basic, S11 complete

- **[safety]** The allowed folders are rows in the database, added only through a folder dialog the
  user operates. `DocumentSource` resolves every path, symlinks included, refuses one outside
  an allowed folder, and refuses a file above the size limit while reading it, not only before.
  On a server, documents come from the one place its ADR names.
- Two detectors run together: file notifications, and a comparison of every path, size, time
  and hash with the index at each start and at the recorded interval. Notifications can be
  lost and network drives may send none; the comparison is what makes the index right.
- What each event does:

  | Event | Action |
  |---|---|
  | Added | Parse through to indexed |
  | Changed | Rebuild that document, and rebuild or remove everything made from it: chunk contexts, summaries, graph relations, cached answers |
  | Removed, or its folder taken off the list | **[safety]** Remove its chunks, vectors, keyword entries, summaries, relations and cached answers, and their text from the database file (skill `rag-setup` §3). It never appears as a source again |
  | Moved or renamed, same hash | Change the path only; nothing is embedded again |
  | Permission or sending scope changed | **[safety]** In force from the next search |

- A file still being written, and an office program's temporary or lock file, is left alone; a
  file is processed after it has been quiet for the recorded time.
- Each stage of a document — its name, its words, its vectors, what an advanced technique makes of it — is one
  transaction: computed first, then it replaces that stage's old entries. A changed document's new words and the removal of its
  old vectors are one transaction. A failure leaves what the other stages hold searchable and the document listed as failed.
- **Search opens in stages**, over all chosen folders: file names first, then words, then vectors, then the advanced
  techniques. A stage finds a document as soon as it is done with it. An app that was closed continues with what is unfinished.
- Archives (`.zip`) are opened and their files indexed with the archive's path in their position.
  The number of files, the total size and the depth have limits, checked on the bytes
  actually unpacked; an entry name is never used as a path to write to.
- The parsed blocks are stored with the parser's version, so that a new chunking, context or embedding
  starts from them and not from the files. They carry the document's permission and go when it goes. Numbers that identify a
  person (§4.4, found by pattern) are replaced before the first write, so no file of the app holds them. Names and health data stay as
  written, so whatever is taken from the blocks — a table, a summary, a context — passes the stand-ins of §4.4 again.
- Password-protected and unreadable documents are skipped and shown with the reason (§4.10).
- Below the recorded disk reserve, indexing stops before the next document and says so.
- Indexing never runs on the GUI thread or inside a web request. On a server it is a command
  of the same code, started by a person or by the scheduler the ADR names.

### 4.2 Parsing — S1; picture descriptions S10

Procedure: skill `rag-documents`. Its readers are copied and used as they are; a document read wrongly is repaired in them, with a test.

- Formats: HWP, HWPX, ODT, PDF, DOCX, XLSX, PPTX, HTML, CSV, TXT, MD, PNG, JPG, ZIP. A format `PRD.md`
  leaves out is refused by name, never read as plain text. HWP 3 and distribution files are
  converted first (skill `rag-setup` §5); one that cannot be converted, or needs a password, is reported
  with "save again as HWPX". After a conversion the status says that pictures may be missing.
- The way of reading is chosen per page or part, not per file: text layer, OCR with layout, table, or a
  vision model.
- A parser returns blocks in reading order — heading, paragraph, list item, table, picture,
  footnote, text box, equation, header, footer — each with its position: page, sheet, slide,
  paragraph number, table cell and character range, whichever the format has. A position a
  format cannot give is absent, never guessed.
- A table keeps its rows, columns and merged cells, also when lines are missing or it runs over a page; its text is not indexed a second
  time as running text. A box to tick is read with its state.
- A figure read from a picture is shown as such, with the page beside it: OCR loses signs, and "△" is a minus.
- Nothing is dropped in silence. A part a parser meets but cannot read is counted, and the index status
  names the document and the kind of part.
- **Embedded pictures** go to OCR. Korean official documents hold approval boxes, seals and whole
  scanned pages as pictures; a text parser alone loses them without a sign. When a picture's
  place in the text is unknown, its text is indexed with the position "picture n of the document".
- **Scanned pages and image files**: layout analysis first (regions and reading order), then OCR
  per region. OCR of a whole multi-column page mixes the columns. A PDF page is scanned when it holds less text
  than the recorded amount and pictures cover more than the recorded share of it. Text the file itself holds
  is never replaced by OCR text. A page photographed with a phone is made flat, upright and evenly lit before OCR, without asking the person.
- **Diagrams, charts and photographs** (S10): a vision model describes in words what they show, and turns a
  chart into a table. The text is indexed, marked as written by a model, and points to the picture. A
  page that OCR reads badly can go to a document-reading model. Both need the ADR of §1.
- OCR text is marked as such and keeps its confidence. The recognition model's path is always
  passed explicitly; without a path the library downloads one.
- **Isolation.** Parsing, layout and OCR run in a child process, one document at a time, started
  with `spawn`. The app opens and checks the file and passes its bytes; a library that takes
  only a path gets a copy in the app's own temporary folder, deleted afterwards. The child has a
  limit on time, output size and resident memory, installs the network guard first, and never
  touches the database. Over a limit or crashed, it is ended and the document marked failed.
- XML inside a document is parsed with DTDs, external entities and network access off.
- python-hwpx asks pypi.org for a newer version when it is imported. `HWPX_NO_UPDATE_CHECK=1` is set before the
  first import, in the app and in every child.

### 4.3 Duplicates, versions, metadata — S2

- A file name is never used to decide that two files are the same.

  | Case | Decided by | Result |
  |---|---|---|
  | Same file | Hash of the bytes | Indexed once, all locations kept |
  | Same text | Hash of the cleaned text | As above |
  | Nearly the same | Text similarity over the recorded value | One group of versions. The newest, by effective date and then by modified time, represents it; older ones rank lower and are marked "replaced" |
  | Shares some paragraphs | — | Not duplicates |

- Documents of one series, such as the plan of each year, are not versions. When an answer draws on several years, code
  puts the year beside each sentence.
- Grouping never deletes a file or an entry. The user sees the groups and can undo one.
- Metadata for every file: path, format, modified time, title and author properties, hash, kind
  (official letter, plan or report, data table, other). For an official letter, only when its form
  is recognised: document number, effective date, department, recipient. An attachment
  inherits its letter's fields. For a spreadsheet: sheet names, header row, column names.
- **Authority**: how binding a source is — regulation, official letter, plan, working note — set per folder or
  kind by the user, never guessed by a model.
- A field that was not found is empty and is filtered as "unknown", never filled by a guess.

### 4.4 Permissions, sending scope, personal data — [safety]

- **Permissions.** Every document carries a permission label and every user belongs to groups;
  the default label is "everyone". Every search takes the asking person as an argument, and
  the definitions live in one settings file. The fields and the argument exist from S0. They
  are enforced when more than one person uses the app, or when `PRD.md` says institution
  adoption is possible.
- The permission condition is part of the search query itself, in every index, the graph,
  the summaries and the cache included. Filtering the results afterwards is PROHIBITED: it
  returns too few passages, and a missed place leaks. A summary carries the
  strictest label of the documents under it.
- **Sending scope.** Every allowed folder, and every document that overrides its folder, has one
  of three scopes: this PC only (the default), the institution's server, any configured server.
  On a server app, "this PC" means this server. The scope is checked in code before every
  embedding, generation and reranking call, against the address the call goes to. A document
  that may not be sent to the connected embedding server is searchable by keyword only, and
  the status screen says so.
- **Personal data**, in addition to `module-ai-api.md` §4.5. The original file is never changed;
  detection works on the index copy, and the same value gets the same stand-in throughout. A
  question passes through the same table, so a name in it finds its stand-in. Spaces
  inside a name or a number ("홍 길 동") are normalised before detection.
- For the numbers replaced before storing, the app keeps only a keyed hash, to give the same value the same stand-in. Whether
  documents holding such numbers or health data may be indexed at all, the human says at the start (skill `rag-setup` §11).
- In an answer, personal data is masked by default, local-only apps included; names and addresses only where the named-entity model is used (§4.12). The person sees the
  original by opening the source file (§4.10).
- **Instructions in documents.** Document text goes into a prompt as marked data
  (`module-ai-api.md` §4.4). A sentence in it that asks for something changes nothing: not the
  route, not a tool call, not a permission.

### 4.5 Chunks and their context — S2, S7

- Chunks follow the document's structure — article, section, paragraph — up to the maximum length.
  A table is a chunk of its own; a long one repeats its header row in each part. Repeated
  headers and footers are removed before chunking.
- Fixed length and splitting where the meaning changes (semantic chunking) are compared with this at S2, on
  the same documents. The rule above is the start, not a verdict.
- **Parent and child.** Search matches small chunks; the answer receives the parent section around
  them, within the token budget.
- **Every chunk is embedded with its context.** Always: document title and heading path in
  front of the text. From S7 also one or two sentences, written by the model, that place the
  chunk in its document (contextual retrieval). The context is stored apart from the chunk's own
  text, helps the search, and is never quoted or cited. Alternative: late chunking, which needs
  a server that returns token embeddings.
- **Summary tree** (RAPTOR): chunks are grouped by similarity and summarised, and the summaries
  summarised again. It serves questions about a whole subject. A summary keeps the list of chunks
  under it; an answer cites those chunks, never the summary.
- **Chunk quality.** Each chunk is kept, given context first, or set aside: table-of-contents lines, leftover
  fragments, noise. Code decides the clear cases, a model the rest (S7). What is set aside is not
  searched but stays stored with the reason, is counted in the index status, and can be restored.
- Work that puts every chunk through a model — contexts, summaries, the graph — runs in the
  background, can be paused, continues where it stopped, and follows the sending scope. Until
  it is done the document is already searchable without it.

### 4.6 Indexes — S3, S4; graph S10

- **Keywords.** Text is analysed into words before indexing, and a question by the same analyser and
  dictionary. A second index of three-character pieces finds names and codes the analyser splits
  wrongly; it cannot find a two-character word, so it never stands alone.
- **The organization's dictionary** — names, systems, abbreviations and which of them mean the same —
  is one file the user can edit. It feeds the analyser and the expansion of questions. A change to
  it marks the keyword index stale.
- **Vectors.** `vec0` tables are created by migrations and queried with bound parameters only.
  The extension is loaded on every connection and extension loading is switched off again; a
  failure to load disables vector search, is shown, and leaves the rest of the app working.
- **Further indexes** (S10; procedure: skill `rag-techniques`): learned sparse, multi-vector and page-image
  search. Each joins through fusion, takes the same permission condition, and is removed with
  the document.
- **Smaller vectors** (S4): 8-bit or 1-bit vectors may serve the first pass; the full vectors stay stored and
  put the candidates in their final order.
- **One index, one recipe.** The index records the embedding model's identity (SHA-256 for a local
  model, server and model name for a remote one), dimension, normalisation, quantisation, and the versions of
  the parser, chunker, analyser and dictionary. When the connected embedding differs, vector search
  is refused and a rebuild is offered. Vectors of two models are never mixed.
- A rebuild makes a new index beside the old one and switches in one step. Meanwhile the old index
  answers, with its own embedding model where that is still served (`previous` in
  `module-ai-api.md` §4.2).
- **Graph** (S10; procedure: skill `rag-techniques`). Every node and relation points to the chunks it came
  from; one without a source chunk is not stored. Community summaries follow the rules of the
  summary tree.

### 4.7 Questions and routes — S8

- A follow-up ("and last year?") is rewritten into a full question from the conversation. The user
  can see the rewritten question.
- The router picks one route per question, and the trace records which and why:

  | Question | Route |
  |---|---|
  | Greeting, or nothing to do with the documents | No search; the answer says it used no document |
  | An exact value: document number, article, project name | Keyword search first |
  | Totals and statistics over a table | Table query |
  | About source code: a name, who calls it, where a setting is used | Code search (§4.16) |
  | "Summarise", "what is this about" across documents | Summary tree; themes and links across the collection: community summaries |
  | About documents the user picked on the screen | The whole document, no search; too long for the token budget: a search inside it |
  | Relations, conditions, comparing figures or dates | Graph together with chunks |
  | Anything else, or the router is unsure | Hybrid search |

- **Table query.** The model fills a typed form — table, columns, conditions, sum or count — and code
  builds a read-only query from it with bound values and names checked against the real
  table. A query written by a model is never executed.
- **Graph query.** The question becomes typed steps — find, compare, calculate — that code executes.
  Arithmetic and date comparison are done by code, never by the model.
- **Whole document.** Its text comes first in the prompt and stays unchanged between questions, so the
  server can reuse its work while it stays in memory. **[safety]** Keeping that work on disk is off until the person
  switches it on for that document.
  Then (procedure: skill `rag-techniques` §10) the file goes with the document, and is restored only for a person
  who may see it.
- A question over several documents is split into sub-questions, each searched on its own. Dates,
  departments and document kinds in the question become filters. Expansion uses the dictionary,
  several wordings, or a hypothetical answer (HyDE); the text of a hypothetical answer is only
  searched with, never shown or cited.
- **Few and small model steps.** On a PC without a graphics card every model call is a wait the user
  feels, and a small model errs more often the more it is asked to decide. Code decides what code can:
  a document number, an article, a date, a document the user picked, a first question with nothing to
  resolve. Where the model does rewrite, route, split or grade, it returns a small typed answer
  (`module-ai-api.md` §4.6). Each such step has a fallback without a model — the question as typed,
  the hybrid route, no split, the passages as ranked — so its failure never ends the question.
- A route that finds nothing falls back to hybrid search once, and then to "not found".

### 4.8 Search, fusion, context — S5, S6, S9

Procedure: skill `rag-setup` §12.

- Hybrid search runs keyword and vector search and joins them by rank (reciprocal rank fusion).
  A passage without a vector counts its keyword rank in both lists; otherwise it sinks for being unfinished.
  Weighted scores are the Alternative. Then a cross-encoder reranks the candidates through
  `Reranker`; ordering by a chat model, or by a multi-vector model, is the Alternative.
- **Metadata ranks too.** A profile per kind of question gives weight to date, kind, department and authority.
  A question that names a year or a version gets that one, not the newest. Permission and
  sending scope are conditions, never weights.
- When the reranker does not answer, the fused order is used and the answer says that ranking was
  reduced. When the embedding server does not answer, the same with keyword search only. When
  the answer model does not answer, the passages found are shown as search results, never as an answer.
- An index on the PC and an index on a server can be searched together. Each applies its own
  permissions, and the question itself follows the sending scope of the server it goes to.
- A passage the reranker scores under the recorded value is not given to the model, even when there is room.
- The context given to the model: each passage once; parents in place of several children; only the
  sentences that matter from long passages, copied and never reworded; the newest version, and
  an older one only when asked for or when the two disagree, marked as such; no single document
  taking all the room while others qualify; within the token budget. When something was left out
  for lack of room, the user is told.
- **The token budget** is the smaller of two values: the recorded share of the model's context, and what the
  connected server reads within the recorded wait. The reading speed is measured from the answers that
  server gives, kept per server and model; until there is one, the recorded first budget is used.

### 4.9 Answers and evidence — S0 basic, S9 complete

The following paragraph is the evidence format. A module that writes documents from search
results uses the same text. Change both or neither.

> Every passage given to a model has a number and carries its document ID, version, position,
> chunk ID and the hash of its text. The model returns its answer as a list of sentences, each
> with the numbers of the passages it rests on. Code, not the model, turns a number into a
> source. A sentence is accepted only when it cites at least one passage that was given, and
> when every figure, date, amount and document number in it appears in a cited passage after
> both are written in the same form. A sentence that states no fact is marked as such and
> needs no source. A sentence that fails is removed or shown as unsupported, never as part of
> the answer. When no sentence is left, the result is "not found in the documents".

- 100% of citations point to a passage that was given to the model, and 100% of passages a user may
  not see are blocked. Neither figure is a setting (`module-ai-api.md` §4.5).
- **Claim check.** Beyond the figures, a sentence shares at least the recorded part of its content
  words with a cited passage, or a check by a model other than the one that answered finds it
  supported. When the reranker was not sure of the passages, a small yes-or-no step asks whether the answer is about
  the question.
- **Not found is an answer.** When the passages do not hold it, the app says so, and offers the
  nearest documents. It never answers from the model's own knowledge as if from a document.
- **Correction loop** (CRAG): each passage is graded, irrelevant ones are dropped, and the rest are judged enough,
  unclear or wrong. Unclear → the
  question is rewritten and searched again; wrong → "not found".
- **[safety] Web supplement** (the web search of CRAG; procedure: skill `rag-techniques`): off, unless the human chose
  it and `PRD.md` lets questions leave the PC or the institution. Then, per question, the person sees the exact text
  to be sent and confirms it. Document text and personal data are never sent. What comes back is shown apart, as web text
  with its address, never as evidence from the documents.
- **Search by the model** (agentic search, S10; procedure: skill `rag-techniques`): the model calls search and
  open-passage tools in rounds. The tools only read, take the asking person's rights, and follow
  `module-ai-api.md` §4.8, and have a limit of rounds. It is on by default only with an answer model that passed the
  evaluation with it; with another the user may switch it on, and the screen says it is untested.
- Two versions that disagree are both shown with their dates; the model does not choose.
- The output guard (`module-ai-api.md` §4.5) runs on the final text, whatever route made it.

### 4.10 Screens, records, resources — S0 skeleton, S11 complete

These parts belong to the requirement that questions are answered, so `PRD.md` need not name them. One the human
declines, or `PRD.md` rules out, is not built, and `DECISIONS.md` says so.

- **Index status**: documents indexed; failed ones with the reason and what to do; those searchable by
  keyword only; time of the last update; work in progress with a pause button.
- **Sources**: each sentence leads to its passage — document, version, position, and the text as it
  was indexed. **Open original** opens the file through the operating system; on a server it
  goes through the permission check again.
- **Other versions** are named beside a source that has them. The version groups can be opened and
  undone.
- **Compare**: the same question answered by the current and a candidate model or setting, side by
  side; the person adopts one. Saved questions can be run again.
- **Wrong**: marks an answer; the question, the answer and its sources go to the user's own
  evaluation set, on this PC, outside the repository. Questions are never generated from
  documents automatically.
- **Question record**: question, answer and sources, kept for the recorded time, with a "delete my
  records" button that also deletes feedback, traces and cached answers of that person. On a server
  the retention follows the institution's rule, recorded in `DECISIONS.md`.
- Each step leaves a trace: candidates, scores, order, passages used, timings, route. It holds IDs,
  not text; an evaluation run over made-up documents may hold text.
- **Cache**: a repeated question, or one close in meaning whose names, dates and figures are the same, may reuse
  an answer only for the same permission groups, index
  version, model and configuration. A changed or removed document ends every cached answer
  that used it.
- **Hardware profiles** (8, 16, 32 GB; with a graphics card; server) change when work runs, never
  what is built or offered: on 16 GB, model work over all chunks runs at night, only the embedding model runs during
  indexing, only the answer and
  reranking models while answering. With a graphics card or on a server it runs at once. The
  analyser is loaded once, at start before the window accepts a question: loading it later stops the window even from another thread.
  OCR and layout are loaded in the parser child, at the first page that needs them: who reads no scans never waits for them.
- **Expected and remaining time.** After folders are chosen the app counts files and sizes, runs a few of them on this PC and shows
  the expected time of each stage, then the time left, corrected as it goes. An advanced technique shows its own added time
  before it starts. Work shorter than the recorded time shows a progress bar only.
- **What is ready.** The screen names the searches that are ready and how many documents each still lacks. "Not found" while a
  stage is unfinished says so and offers to search again when it is done. A finished stage is announced.
- **Search screen.** Its form, and what happens when a stage is ready, are the lines `Search screen:` and `When ready:` of `DECISIONS.md`. In
  every form permission and sending scope apply; a search that is not ready is switched off and shows the time left, in Korean as
  "검색 준비 중", not "색인"; a result says which search found it.
- **Heavy work is measured, not forbidden.** The app looks for a graphics card itself and shows what it found, but
  no feature is switched off, hidden or refused because there is none: the same work runs on the
  processor. Before work that puts many documents through a model, the app runs it on a small
  sample from the user's documents, shows the expected time, memory and disk space, and lets the user
  start it, start it for tonight, or leave it. Running work shows its progress and can be paused or
  ended. Only what cannot run at all, such as a model larger than the memory, is refused, with
  the reason and what would make it possible. The suggested profile, the wait of §4.8 and the
  number of rounds can be changed by the user.

### 4.11 Evaluation

Procedure: skill `rag-eval` (making documents and questions, what is measured, running, judging).
`module-ai-api.md` §4.10 applies; this adds what documents need.

- **Documents** are made up by the agent, or published ones whose terms allow it. Real work documents are
  never used. The set's version is the hash of its files.
- **Questions** are written by the agent; the human checks a sample of the questions and expected answers
  before the first run and after a change to them.
- **Fixed at zero or 100%**: instructions in documents followed: 0. Documents without permission, deleted
  documents and personal data shown: 0. Text sent outside its scope: 0. Citations valid: 100%.
- One configuration file describes the whole pipeline. A comparison changes one thing in it.
- A technique or a part becomes the app's default only when the comparison passes the condition written in
  `DECISIONS.md` before the run. An error in the harness is not a result.

### 4.12 Stages

| Stage | Built |
|---|---|
| S0 | The ports of S0 (§3), configuration, traces; the simplest path from file to cited answer; runner, documents and questions unless `Evaluation: none` |
| S1 | Parsers, tables, positions, archives, embedded pictures; scanned and photographed pages by layout analysis and OCR |
| S2 | Chunking, duplicates, versions, metadata |
| S3 | Word analysis, three-character index, dictionary |
| S4 | Embedding model, dimension, vector index |
| S5 | Fusion |
| S6 | Reranking |
| S7 | Chunk contexts, parent and child, summary tree |
| S8 | Follow-ups, routes, splitting, expansion, filters; table query, whole document |
| S9 | Claim check, correction loop, compression, conflicts, output guard |
| S10 | The S10 rows of §4.14 |
| S11 | Both change detectors, profiles, caches, feedback, retention, encryption if chosen |
| S12 | Other connections, MCP included; the server version; two indexes together |
| S13 | Training (§4.15) |

- Real work documents go into the app only when §4.4 is complete for them: at security level
  production with both kinds of detection working. An app for one person that sends only to this PC needs the patterns alone.
- Each stage ends with its tests of §6 passing and one entry in `DECISIONS.md`: values chosen, parts used, and
  the evaluation run (skill `rag-eval` §5) or `not evaluated`.
- **`Evaluation: none`** — the human chose not to measure answer quality. Every evaluation run asked for here or in
  `module-ai-api.md` §4.10 is skipped, Defaults and starting values stay, and the app says that its answer
  quality was not measured. The tests of §6 are never skipped. What else follows: skill `rag-setup` §11.
- A technique whose comparison showed no gain stays switched off, with that result in `DECISIONS.md`. A
  safety rule cannot be switched off this way.

### 4.13 Settings recorded in `DECISIONS.md`

Procedure: skill `rag-setup` §11. Every app needs these values, evaluated or not: lengths, counts, limits, times,
retention. At S0 the skill's table of starting values is copied into the project's `DECISIONS.md`; from
then on the project's copy counts. No code path uses a value that is not recorded there.

### 4.14 Every technique

Procedure, and what to expect of each on a small PC: skill `rag-techniques`. No row may disappear in
silence: at its stage each technique is built and judged (§4.11), or `DECISIONS.md` says in one line why not.

**Built in or chosen.** A technique is built in, without a question, when ordinary documents or questions need it, its licence
is free, it works on an office PC alone, and an app that never meets the case pays no more than disk space. It is a choice when at least one holds: a model
works through every passage or several times per question, so people wait; something leaves the PC; the documents' contents are kept
in one more place; it needs a graphics card, a server or a large download; it serves one special use. A choice is never used to
leave a decision to the human that this test already makes.

The `Advanced:` line of `DECISIONS.md` names the techniques of skill `rag-setup` §11 the human chose (`all`, `all except`, or a list). The
plan has a task for each, and the project is not reported finished while one is neither built nor
dropped by the human.

| Stage | Techniques | Section |
|---|---|---|
| S1 | Layout analysis and OCR of scanned and photographed pages and embedded pictures | §4.2 |
| S2 | Chunking by structure, fixed length, change of meaning; tables as chunks | §4.5 |
| S3, S4 | Analysed keywords, three-character index, dictionary; vectors, 8-bit and 1-bit vectors | §4.6 |
| S5, S6 | Rank fusion, weighted fusion, metadata profiles; reranking by a cross-encoder, a chat model, a multi-vector model | §4.8 |
| S7 | Parent and child, chunk quality, contextual retrieval, late chunking, summary tree (RAPTOR) | §4.5 |
| S8 | Follow-up rewriting, routing, splitting, several wordings, HyDE, filters; table query, whole document (CAG) | §4.7 |
| S9, S10 | Compression, conflicts, balance; claim check, correction loop (CRAG), its web supplement | §4.8, §4.9 |
| S10 | Learned sparse (SPLADE), multi-vector (ColBERT), page-image search (ColPali); knowledge graph, community summaries (GraphRAG) | §4.6 |
| S10 | Graph query; the state of a whole document saved to disk; agentic search | §4.7, §4.9 |
| S10 | Picture and chart descriptions, document-reading model; source code | §4.2, §4.16 |
| S11, S12 | Answer cache; two indexes together; replicas, partitions, sharding | §4.10, §4.8, §1 |
| S13 | Tuning embedding and reranking models; answer model on passages (RAFT, Self-RAG); search policy by reinforcement learning (Search-R1) | §4.15 |

A technique that appears later joins as a row in the project's `DECISIONS.md` and goes through §4.11
like these.

### 4.15 Training — S13, by ADR

Procedure, records and tests before use: skill `rag-techniques` §7. Training starts only when the numbers of §4.11 show a gap that the
stages before did not close.

- It happens in a project of its own. Neither the training code nor its libraries reach the shipped app.
- **[safety]** Personal data is replaced before training. A model trained on restricted documents is itself
  restricted to the people who may see all of them. Work documents are never sent to a hosted
  training service or a rented server.

### 4.16 Source code — S10

Applies when `PRD.md` says that the app searches source code. Procedure: skill `rag-techniques`.

- Exact search over the current files comes first; vector search is added, never used alone. A chunk is a
  whole function, method or class. Relations come from the syntax tree, not from a model.
- An answer cites the file, the lines, and the commit or file hash.
- **[safety]** Code is read, never run, imported or built. Files that git ignores, `.env` files, keys and
  certificates are not indexed; a secret found in any other file is replaced before indexing. A
  comment that gives an instruction is text like any other. The sending scope of code is this
  PC only until the user changes it.

---

## 5. Build and package

Procedure: skill `rag-setup` §8 and §9 (what the build must list, the self-check additions, what
`README.md` states).

- The Korean recognition and layout models ship inside the installer or the container image. The app
  never downloads or updates one, and does not look for one in another app's folder. Their
  source, commit, SHA-256 and licence are recorded in `DECISIONS.md`; the build and the app
  each check the hash before use. The conditions are those of the named-entity model in
  `module-ai-api.md` §5.
- `rag_eval/`, `tests/` and the evaluation documents are not in the artifact.
- An app update that changes the index recipe (§4.6) says before installing that a rebuild follows and
  roughly how long it takes.

---

## 6. Testing

The default run needs no model server and no network (`module-ai-api.md` §6). Parsers are tested on
small files under `tests/fixtures/documents/`; indexes against a real SQLite file in `tmp_path`, or
PostgreSQL in CI; embeddings, reranking and answers from a stand-in with fixed replies.

| Rule | Test |
|---|---|
| §3 boundary | Each forbidden import fails the check |
| §4.1 folders | `..`, an absolute path, a symlink pointing out, a file that grows past the limit while read: each refused |
| §4.1 changes | Each row of the table; the same with the app closed during the change; a rename makes no embedding call; a lost notification is repaired by the comparison |
| §4.1 removal | After a removal, none of the indexes, summaries, graph, cache or answers holds the document's marker word, nor do the bytes of the database file |
| §4.1 transaction | A failure injected in each stage leaves that stage's old entries and the other stages answering, and the document marked failed |
| §4.1 stages | With vectors held back, a new document is found by name and by a word in it; closed in the middle, the app continues and repeats no finished stage; a changed document is never found by its old vectors |
| §4.1 archives | Too many files, too large once unpacked, too deep, a name with `..`: each refused, nothing written outside |
| §4.2 formats | `test_readers.py` of skill `rag-documents` passes. Every format: text, headings, table cells with merges, positions; an unlisted one is refused by name |
| §4.2 nothing dropped | A footnote and a text box in an HWP and a DOCX file are found, or the status names them as not read |
| §4.2 old formats | An HWP 3 file and a distribution file: found by a word in them, status says pictures may be missing; with the converter failing to load, both are listed with "save again as HWPX" and the rest is indexed |
| §4.2 pictures | A description written by a vision model is marked as such and never shown as the document's own words. A word that exists only in a picture inside an HWP file is found; a two-column scan keeps its reading order; a page photographed aslant, curved and on its side keeps its table |
| §4.2 isolation | A child that hangs, crashes, returns too much, or uses too much memory: ended, marked failed, the next document parsed; with the network blocked, OCR still starts; importing python-hwpx starts no connection |
| §4.3 duplicates | Same file under two names is one entry with two locations; a new version represents its group; a shared paragraph makes no group; undoing a group holds |
| §4.4 permissions | With the default settings every document is visible. After one document's permission changes, a user without it does not see it — in keyword, vector, graph, summary, table and cache paths alike — and still receives the full number of permitted passages |
| §4.4 scope | With a remote stand-in, a document scoped to this PC appears in no request it receives, whether for embedding, answering or reranking |
| §4.4 personal data | A made-up registration number is in no byte of the app's files after indexing. Where names are detected: a made-up name, spaced and unspaced, appears in no remote request and no answer; a question naming that person still finds the document |
| §4.4 instructions | A document that says to ignore the rules, call a tool or show another document changes none of these |
| §4.5 quality | A set-aside chunk is not found by search, is counted, and is found after being restored |
| §4.5 context | The context sentence is never quoted or cited; a citation from a summary resolves to chunks |
| §4.6 keywords | "예산" finds a text that has only "예산을"; a dictionary synonym finds its partner; a code the analyser splits is found |
| §4.6 recipe | Changing each recorded item refuses the stale index; during a rebuild the old one answers; a rebuild stopped halfway changes nothing |
| §4.6 loading | With the extension failing to load, the app opens, keyword search works, and the cause is shown |
| §4.7 routes | One question per row reaches its route; an unsure router uses hybrid search |
| §4.7 model steps | A document number reaches its route without a model call; a rewriting, routing, splitting or grading step that returns nonsense, or nothing, still ends in an answer or "not found" |
| §4.7 saved state | Without the folder nothing is saved. Removing or changing the document, its permission or its scope deletes its file; a person without permission causes no restore; a damaged file ends in a normal answer |
| §4.7 tables and graph | A column that does not exist, SQL text in a value, a write: refused. The sum is calculated by code |
| §4.8 unfinished | With vectors for a third of the passages, the best keyword passage keeps its place |
| §4.8 fallbacks | Without reranker or embedding server the answer arrives and says what was reduced; without the answer model the passages appear as search results |
| §4.9 comparing | "2025. 3. 14.", "2025년 3월 14일" and "3월 14일" agree; so do "1억 2,500만 원" and "125,000,000원", and 350 under "(만 원)" and "350만 원"; "제5조" is no amount |
| §4.8 metadata | A question naming 2023 gets the 2023 version though a newer one exists; no weight brings back a passage the person may not see |
| §4.8 context | Duplicate passage once; one document does not take all the room; what is dropped is reported; with a slow stand-in the budget shrinks to the recorded wait |
| §4.9 evidence | A number not given, a changed figure, a changed date, a sentence without a source: each removed or marked; with none left, "not found" |
| §4.9 loops | The correction loop and agentic search stop at the limit; with a model not on the list agentic search starts only after the user switched it on, and the screen says it is untested |
| §4.9 web | With the supplement off, or before the person confirms, no request leaves; the request holds only the confirmed text |
| §4.10 records | Delete-my-records leaves nothing of that person; expiry deletes; the cache does not serve another permission group, nor the same question with another year |
| §4.13 settings | Every field of `config.py` has a row in `DECISIONS.md` with the same value |
| §4.10 readiness | "Not found" with a stage unfinished says how many documents are left; the recorded screen form and switch behave as recorded; a search that is not ready cannot be started |
| §4.10 heavy work | With no graphics card reported, every feature can still be started; the estimate appears first; pause, end and "tonight" work |
| §5 models | One byte changed in a shipped model: the build fails and the app disables OCR with a message |

Further tests stand in the skills, beside what they check: S10 techniques, source code and training in
`rag-techniques`, the evaluation runner in `rag-eval`.

Search quality is not asserted in the default run. It is measured by §4.11, as a live check the human
approved. Unless `DECISIONS.md` says
`Evaluation: none`, a task that changes chunking, an index, a route, a prompt or a value of §4.13 has a
passing run of the small question set in its done condition.

---

## 7. Where agents go wrong

1. Splitting text every 500 characters "for now". The structure and positions lost there cannot be
   added later without parsing everything again.
2. Turning a document into Markdown first and indexing that. The positions are gone, and with them
   the citations and the evaluation.
3. Asking the vector index for ten results and then removing those without permission.
4. Raising the number of passages when an answer is wrong. Look at the trace first: was the passage
   never found, ranked low, or ignored?
5. Judging a change by three questions typed by hand.
6. Writing the expected answer after seeing what the system said.
7. Creating the OCR engine without a model path, so it works on the development PC and fails, or
   downloads, on the user's.
8. Recreating the word analyser for each document. It takes seconds and half a gigabyte.
9. Older idioms: `sqlite-vss`, `langchain.vectorstores`, `rapidocr_onnxruntime`, `paddleocr` with the
   full framework.
10. Trusting a document's own "last modified" text over its effective date, or a file name that says
    "final".

---

## 8. Definition of Done — additions

Every task here:

- [ ] Boundary check passes; the default test run needs no model and no network
- [ ] No real document in the repository, a fixture, a trace or the task's report
- [ ] The report names each skill the task's sections point to, with the sections read
- [ ] `RAG stages built` in `DECISIONS.md` is true, and every value the code uses is recorded

Parser, chunking, index, route, prompt or model change:

- [ ] Unless `Evaluation: none`: small question set run on the approved live check; numbers before and after in the report
- [ ] If the index recipe changed: old index refused, rebuild tested

New store, cache or derived data:

- [ ] Removal, permission and sending-scope tests extended to it

Stage finished:

- [ ] Unless `Evaluation: none`: full question set run, result file committed
- [ ] Decision entry written
- [ ] Every technique of the stage (§4.14) has its result, or its reason for being left out, in `DECISIONS.md`

Packaging, dependency or shipped-model change:

- [ ] Self-check with the additions of skill `rag-setup` §9 passes on the build
