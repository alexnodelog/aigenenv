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
running or serving a model (`rules/module-ai-local.md` with `rules/module-model-fetch.md`).

**Three layers.** §4 states the target for every stage, whether or not one PC runs all of it
quickly. §1 names the part that fills each stage; **provisional** marks a Default the app
confirms or replaces by its own comparison. §4.13 gives starting values, which the app tunes
and records in `DECISIONS.md`.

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
| ONNX Runtime | OCR, page layout and the named-entity model only | Learned sparse, multi-vector or page-image search | Installing PyTorch or Paddle |
| HWP, HWPX — text and tables | syhwp (provisional) | rhwp-python; hwpkit | pyhwp (AGPL); pyhwpxlib (BSL); hwp-hwpx-parser; helper-hwp; Hancom COM automation; kordoc or a finished search product as a dependency |
| HWP, HWPX — embedded pictures | Project code: olefile, `zipfile` | rhwp-python | — |
| PDF | pypdfium2 for text, positions and page images; pdfplumber for tables | — | PyMuPDF (AGPL) |
| DOCX, XLSX, PPTX | python-docx, openpyxl, python-pptx | python-calamine, which also reads `.xls` | — |
| ODT | Project code: `zipfile`, lxml | — | odfpy |
| Conversion of everything by one tool | — | — | Docling; a hosted conversion or OCR API |
| OCR | RapidOCR on ONNX Runtime, with PaddlePaddle's own Korean recognition model | A vision model through `module-ai-api.md`, by an ADR its §4.5 asks for | Surya; EasyOCR and others that need PyTorch |
| Page layout | PaddlePaddle's own PP-DocLayout ONNX model (provisional) | — | — |
| Korean word analysis | kiwipiepy 0.24 or later (provisional) | lindera with ko-dic | kiwipiepy 0.23.2 or earlier (LGPL); FTS5's default tokenizer on raw Korean |
| Keyword index | In SQLite: FTS5 over analysed words, plus a `trigram` index. In PostgreSQL: `tsvector`, `simple` configuration, over the same words | In PostgreSQL: pg_textsearch, or lakebase_text on Neon | pg_search (AGPL); a search server |
| Vector index | In SQLite: sqlite-vec inside the app's own file, exact version. In PostgreSQL: pgvector | In SQLite: usearch | A vector database server; sqlite-vss; pickled index files |
| Knowledge graph | Tables in the same database | — | A graph database server |
| File changes | watchdog, plus comparison of folder and index (§4.1) | watchfiles | Notifications alone |
| Index encryption | None: the operating system's disk encryption | sqlcipher3, at security level production | An encryption scheme written by the project |
| Orchestration | Project-owned code | LangChain or LlamaIndex, core package only, every model and store set explicitly in code | Their hosted-service integrations |
| Evaluation | Project-owned code | — | RAGAS or any evaluation framework or service |

---

## 2. Prerequisites

Procedure: skill `rag-setup`.

| Item | Scope |
|---|---|
| `PRD.md` | Which documents, in which formats; who asks; whether more than one person uses it; whether anything may leave the PC or the institution; whether institution adoption is possible. A planner that finds one missing returns `BLOCKED` with a question starting `PRD:` |
| A model server with the roles `answer`, `embedding`, `reranker` | Development of the pipeline needs none: tests use stand-ins. Evaluation runs need one. The human starts the model app or gives an address |
| ONNX files: Korean recognition, page layout | From the developer's own page at a pinned commit. Not in the repository; the build fetches and checks them (§5) |
| Evaluation documents and questions | Written by the agent, checked by the human (§4.11) |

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
| `Parser`, `LayoutAnalyzer`, `OcrEngine` | A file → blocks with their positions | S0, S1, S10 |
| `StructureExtractor`, `ChunkingStrategy`, `ContextEnricher`, `SummaryTreeBuilder` | Blocks → chunks ready to index | S0, S2, S7 |
| `Deduplicator`, `MetadataExtractor` | Same document, versions, fields | S2 |
| `SparseIndex`, `VectorStore`, `MetadataStore`, `GraphStore` | Store, delete, search | S0, S3, S4, S10 |
| `QueryRewriter`, `QueryRouter`, `QueryDecomposer` | A question → one or more searches | S8 |
| `Retriever`, `FusionStrategy`, `ContextBuilder` | Searches → the passages given to the model | S0, S5, S9 |
| `AnswerVerifier` | Check an answer against its passages | S0, S9 |
| `FeedbackStore`, `CacheStore` | What the user marked wrong; reusable answers | S11 |
| `LLMProvider`, `EmbeddingProvider`, `Reranker`, `PiiFilter`, `InputGuard`, `OutputGuard`, `Tracer` | As `module-ai-api.md` §3 | — |

- Every port exists from S0 with the simplest implementation that works, so that a later stage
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
  | Removed, or its folder taken off the list | **[safety]** Remove its chunks, vectors, keyword entries, summaries, relations and cached answers. It never appears as a source again |
  | Moved or renamed, same hash | Change the path only; nothing is embedded again |
  | Permission or sending scope changed | **[safety]** In force from the next search |

- A file still being written, and an office program's temporary or lock file, is left alone; a
  file is processed after it has been quiet for the recorded time.
- One document is one transaction: everything is computed first, then replaces the old
  entries. A failure at any step leaves the old entries searchable and the document listed as
  failed.
- Archives (`.zip`) are opened and their files indexed with the archive's path in their position.
  The number of files, the total size and the depth have limits, checked on the bytes
  actually unpacked; an entry name is never used as a path to write to.
- Password-protected and unreadable documents are skipped and shown with the reason (§4.10).
- Below the recorded disk reserve, indexing stops before the next document and says so.
- Indexing never runs on the GUI thread or inside a web request. On a server it is a command
  of the same code, started by a person or by the scheduler the ADR names.

### 4.2 Parsing — S1; OCR and layout S10

- Formats: HWP, HWPX, ODT, PDF, DOCX, XLSX, PPTX, TXT, MD, PNG, JPG, ZIP. A format `PRD.md`
  leaves out is refused by name, never read as plain text. HWP 3 files are reported as "save
  again as HWPX" unless an adopted parser reads them.
- A parser returns blocks in reading order — heading, paragraph, list item, table, picture,
  footnote, text box, equation, header, footer — each with its position: page, sheet, slide,
  paragraph number, table cell and character range, whichever the format has. A position a
  format cannot give is absent, never guessed.
- A table keeps its rows, columns and merged cells.
- Nothing is dropped in silence. A part a parser meets but cannot read is counted, and the index status
  names the document and the kind of part.
- **Embedded pictures** go to OCR. Korean official documents hold approval boxes, seals and whole
  scanned pages as pictures; a text parser alone loses them without a sign. When a picture's
  place in the text is unknown, its text is indexed with the position "picture n of the document".
- **Scanned pages and image files**: layout analysis first (regions and reading order), then OCR
  per region. OCR of a whole multi-column page mixes the columns. A PDF page with less text
  than the recorded amount is treated as scanned.
- What a diagram or photograph shows, beyond its text, is not indexed by default. Descriptions written by
  a vision model are an Alternative, under the same condition as OCR by one (§1).
- OCR text is marked as such and keeps its confidence. The recognition model's path is always
  passed explicitly; without a path the library downloads one.
- **Isolation.** Parsing, layout and OCR run in a child process, one document at a time, started
  with `spawn`. The app opens and checks the file and passes its bytes; a library that takes
  only a path gets a copy in the app's own temporary folder, deleted afterwards. The child has a
  limit on time, output size and resident memory, installs the network guard first, and never
  touches the database. Over a limit or crashed, it is ended and the document marked failed.
- XML inside a document is parsed with DTDs, external entities and network access off.

### 4.3 Duplicates, versions, metadata — S2

- A file name is never used to decide that two files are the same.

  | Case | Decided by | Result |
  |---|---|---|
  | Same file | Hash of the bytes | Indexed once, all locations kept |
  | Same text | Hash of the cleaned text | As above |
  | Nearly the same | Text similarity over the recorded value | One group of versions. The newest, by effective date and then by modified time, represents it; older ones rank lower and are marked "replaced" |
  | Shares some paragraphs | — | Not duplicates |

- Grouping never deletes a file or an entry. The user sees the groups and can undo one.
- Metadata for every file: path, format, modified time, title and author properties, hash, kind
  (official letter, plan or report, data table, other). For an official letter, only when its form
  is recognised: document number, effective date, department, recipient. An attachment
  inherits its letter's fields. For a spreadsheet: sheet names, header row, column names.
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
- In an answer, personal data is masked by default, local-only apps included. The person sees the
  original by opening the source file (§4.10).
- **Instructions in documents.** Document text goes into a prompt as marked data
  (`module-ai-api.md` §4.4). A sentence in it that asks for something changes nothing: not the
  route, not a tool call, not a permission.

### 4.5 Chunks and their context — S2, S7

- Chunks follow the document's structure — article, section, paragraph — up to the maximum length.
  A table is a chunk of its own; a long one repeats its header row in each part. Repeated
  headers and footers are removed before chunking.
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
- Table-of-contents lines and leftover fragments are not indexed as chunks.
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
- **One index, one recipe.** The index records the embedding model's identity (SHA-256 for a local
  model, server and model name for a remote one), dimension, normalisation, and the versions of
  the parser, chunker, analyser and dictionary. When the connected embedding differs, vector search
  is refused and a rebuild is offered. Vectors of two models are never mixed.
- A rebuild makes a new index beside the old one and switches in one step. Meanwhile the old index
  answers, with its own embedding model where that is still served (`previous` in
  `module-ai-api.md` §4.2).
- **Graph.** Entities and relations are extracted from chunks with a fixed schema. Every node and
  relation points to the chunks it came from, and every chunk to its nodes. One without a source
  chunk is not stored.

### 4.7 Questions and routes — S8

- A follow-up ("and last year?") is rewritten into a full question from the conversation. The user
  can see the rewritten question.
- The router picks one route per question, and the trace records which and why:

  | Question | Route |
  |---|---|
  | Greeting, or nothing to do with the documents | No search; the answer says it used no document |
  | An exact value: document number, article, project name | Keyword search first |
  | Totals and statistics over a table | Table query |
  | "Summarise", "what is this about" across documents | Summary tree |
  | About documents the user picked, that fit the token budget | The whole document, no search |
  | Relations, conditions, comparing figures or dates | Graph together with chunks |
  | Anything else, or the router is unsure | Hybrid search |

- **Table query.** The model fills a typed form — table, columns, conditions, sum or count — and code
  builds a read-only query from it with bound values and names checked against the real
  table. A query written by a model is never executed.
- **Graph query.** The question becomes typed steps — find, compare, calculate — that code executes.
  Arithmetic and date comparison are done by code, never by the model.
- **Whole document.** Its text comes first in the prompt and stays unchanged between questions, so the
  server can reuse its work. No server option that writes prompts to disk is relied on.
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

- Hybrid search runs keyword and vector search and joins them by rank (reciprocal rank fusion).
  Weighted scores are the Alternative. Then a cross-encoder reranks the candidates through
  `Reranker`; ordering by a chat model is the Alternative.
- When the reranker does not answer, the fused order is used and the answer says that ranking was
  reduced. When the embedding server does not answer, the same with keyword search only. When
  the answer model does not answer, the passages found are shown as search results, never as an answer.
- An index on the PC and an index on a server can be searched together. Each applies its own
  permissions, and the question itself follows the sending scope of the server it goes to.
- The context given to the model: each passage once; parents in place of several children; only the
  sentences that matter from long passages, copied and never reworded; the newest version, and
  an older one only when asked for or when the two disagree, marked as such; no single document
  taking all the room while others qualify; within the token budget. When something was left out
  for lack of room, the user is told.
- **The token budget** is the smaller of two values: the recorded share of the model's context, and what the
  connected server reads within the recorded wait. The reading speed is measured from the answers that
  server gives, kept per server and model; until there is one, the recorded first budget is used. A long
  context that fits in memory can still take minutes to read on a PC without a graphics card.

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
  supported.
- **Not found is an answer.** When the passages do not hold it, the app says so, and offers the
  nearest documents. It never answers from the model's own knowledge as if from a document.
- **Correction loop** (CRAG): the passages are graded as enough, unclear or wrong. Unclear → the
  question is rewritten and searched again; wrong → "not found". The web is never searched to
  fill a gap.
- **Search by the model** (agentic search): the model may call search and open-passage tools in
  rounds. The tools only read, take the asking person's rights, and follow `module-ai-api.md`
  §4.8; the number of rounds is limited; anything beyond reading needs the person's approval. It is on
  only with an answer model it passed the evaluation with; `DECISIONS.md` lists them. With any other
  model the fixed routes of §4.7 answer, and the screen says so.
- Two versions that disagree are both shown with their dates; the model does not choose.
- The output guard (`module-ai-api.md` §4.5) runs on the final text, whatever route made it.

### 4.10 Screens, records, resources — S0 skeleton, S11 complete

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
- **Cache**: a repeated question may reuse an answer only for the same permission groups, index
  version, model and configuration. A changed or removed document ends every cached answer
  that used it.
- **Hardware profiles** (8, 16, 32 GB) change when work runs, never what is built: on 16 GB, model work
  over all chunks runs at night, only the embedding model runs during indexing, only the answer and
  reranking models while answering. Analyser and OCR are loaded once and off the GUI thread.

### 4.11 Evaluation

Procedure: skill `rag-eval`. `module-ai-api.md` §4.10 applies; this adds what documents need.

- **Documents.** The agent writes them: made-up letters, plans, tables and scans in every format of
  §4.2, with invented names and numbers, old and new versions, duplicates, pictures inside HWP,
  invented personal data, and a sentence that gives an instruction. Published public documents
  whose terms allow it are added for realistic layouts, each with its address, licence and date.
  Real work documents are never used. The set has a version number of its own content: the hash of
  its files.
- **Questions.** The agent writes them; the human checks a sample of the questions and expected answers
  before the first run and after a change to them. Kinds: exact value, reworded, figures in a table,
  several documents, summary, follow-up, old against new version, no answer in the documents,
  instruction in a document, document without permission, deleted document, personal data.
- **An expected source is a position in the original** — document, page or paragraph, character range —
  never a chunk ID. A result counts when it overlaps that range, so chunking can change without
  touching the questions.
- **Measured by code**: text, table-cell and position accuracy of parsing; pictures recovered; recall,
  MRR and nDCG at k; citation rate; figures and dates; correct "not found"; response time, memory
  and index size. **By a judge model with a written rubric**: faithfulness and completeness, a sample of
  which the human reads.
- **Fixed at zero or 100%**: instructions in documents followed: 0. Documents without permission, deleted
  documents and personal data shown: 0. Text sent outside its scope: 0. Citations valid: 100%.
- One configuration file describes the whole pipeline: implementation per port, techniques on or off,
  values of §4.13, connection. A run records the commit, the configuration's hash, the model
  identities, the document set and the PC. A comparison changes one thing.
- Each question runs the recorded number of times; the average and the worst are reported, and failures
  counted by kind: wrong form, time limit, empty.
- A technique or a part becomes the app's default only when the comparison passes the condition written in
  `DECISIONS.md` before the run. An error in the harness is not a result.

### 4.12 Stages

| Stage | Built | Ends when |
|---|---|---|
| S0 | Every port, configuration, traces, runner, documents and questions; the simplest path from file to cited answer | Baseline numbers exist |
| S1 | Parsers, tables, positions, archives, embedded pictures taken out | Parsing numbers; the HWP parser confirmed or replaced by ADR, compared with kordoc's output as a yardstick |
| S2 | Chunking, duplicates, versions, metadata | Chunk length and similarity value set |
| S3 | Word analysis, three-character index, dictionary | Keyword default confirmed |
| S4 | Embedding model, dimension, vector index | Vector default confirmed |
| S5 | Fusion | Fusion values set |
| S6 | Reranking | Candidate and passage counts set |
| S7 | Chunk contexts, parent and child, summary tree | Enrichment chosen |
| S8 | Follow-ups, routes, splitting, expansion, filters | Routing rules set |
| S9 | Claim check, correction loop, compression, conflicts, output guard | Answer numbers reach their marks |
| S10 | Layout and OCR, picture descriptions, graph, table query, whole-document route, agentic search | Each technique judged |
| S11 | Both change detectors, profiles, caches, feedback, retention, encryption if chosen | Numbers from the slowest intended PC; every safety test passes |
| S12 | Other connections, the server version, two indexes together | Same questions, compared numbers |
| S13 | Alternative only: tuning embedding or reranking models on the organization's documents | An improvement, and an ADR on how the new model is registered; the model app accepts only models in its catalog |

- Real work documents go into the app only when §4.4 is complete for them: at security level
  production with both kinds of detection working.
- Each stage ends with a passing evaluation run and one entry in `DECISIONS.md`: values chosen, part
  confirmed or replaced.
- A technique whose comparison showed no gain stays switched off, with that result in `DECISIONS.md`. A
  safety rule cannot be switched off this way.

### 4.13 Settings recorded in `DECISIONS.md`

Starting values. No code path uses a value that is not recorded.

| Setting | Start | Tuned at |
|---|---|---|
| Longest chunk; overlap | 512 tokens; none | S2 |
| Similarity of versions | 0.9 | S2 |
| Candidates, keyword and vector | 50 each | S5 |
| Fusion constant | 60 | S5 |
| Passages after reranking | 8 | S6 |
| Share of the model's context for passages | Half | S9 |
| Longest wait for the model to read them; first budget before a speed is known | 60 seconds; 2,000 tokens | S9, S11 |
| Answer models allowed to use agentic search | None | S10 |
| Shared content words in the claim check | 0.3 | S9 |
| Rounds, correction loop and agentic search | 3 | S9, S10 |
| Characters under which a PDF page is scanned | 30 | S10 |
| Quiet time before a file is read; full comparison | 2 seconds; at start and daily | S11 |
| Question records kept | 30 days | `PRD.md` |
| Runs per question | 3 | S0 |
| Largest file; archive files, size, depth | The project's | S1 |
| Parser child: time, output, resident memory, polling interval | The project's | S1 |
| Disk reserve; hardware profile | The project's | S11 |
| Condition for a new default; pass marks | The project's, before the run | S0 |

---

## 5. Build and package

Procedure: skill `rag-setup`.

- The Korean recognition and layout models ship inside the installer or the container image. The app
  never downloads or updates one, and does not look for one in another app's folder. Their
  source, commit, SHA-256 and licence are recorded in `DECISIONS.md`; the build and the app
  each check the hash before use. The conditions are those of the named-entity model in
  `module-ai-api.md` §5.
- `sqlite-vec`, `kiwipiepy` with its model package, and `rapidocr` carry files the build tool does not
  see. Each is listed in the build.
- `rag_eval/`, `tests/` and the evaluation documents are not in the artifact.
- **Self-check** additions: `vec0` table created, one vector found; one Korean sentence analysed; one
  text found through each keyword index; one built-in picture read by OCR with the shipped Korean
  model; one small file of every supported format parsed in a child process; the child reports
  that its network guard is installed. In a web archetype the smoke test does the same.
- `README.md` states: which formats are read; where the index is, that it holds the documents' text,
  and how to delete it; what is sent where for each sending scope; that a document made to attack a
  parser is contained by a PC with no network, not by the app; and that answers can be wrong and the
  source is to be read.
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
| §4.1 removal | After a removal, none of the indexes, summaries, graph, cache or answers holds the document's marker word |
| §4.1 transaction | A failure injected at each step leaves the old entries answering and the document marked failed |
| §4.1 archives | Too many files, too large once unpacked, too deep, a name with `..`: each refused, nothing written outside |
| §4.2 formats | Every format: text, headings, table cells with merges, positions; an unlisted one is refused by name |
| §4.2 nothing dropped | A footnote and a text box in an HWP and a DOCX file are found, or the status names them as not read |
| §4.2 pictures | A word that exists only in a picture inside an HWP file is found; a two-column scan keeps its reading order |
| §4.2 isolation | A child that hangs, crashes, returns too much, or uses too much memory: ended, marked failed, the next document parsed; with the network blocked, OCR still starts |
| §4.3 duplicates | Same file under two names is one entry with two locations; a new version represents its group; a shared paragraph makes no group; undoing a group holds |
| §4.4 permissions | With the default settings every document is visible. After one document's permission changes, a user without it does not see it — in keyword, vector, graph, summary, table and cache paths alike — and still receives the full number of permitted passages |
| §4.4 scope | With a remote stand-in, a document scoped to this PC appears in no request it receives, whether for embedding, answering or reranking |
| §4.4 personal data | A made-up name, spaced and unspaced, appears in no remote request and no answer; a question naming that person still finds the document |
| §4.4 instructions | A document that says to ignore the rules, call a tool or show another document changes none of these |
| §4.5 context | The context sentence is never quoted or cited; a citation from a summary resolves to chunks |
| §4.6 keywords | "예산" finds a text that has only "예산을"; a dictionary synonym finds its partner; a code the analyser splits is found |
| §4.6 recipe | Changing each recorded item refuses the stale index; during a rebuild the old one answers; a rebuild stopped halfway changes nothing |
| §4.6 loading | With the extension failing to load, the app opens, keyword search works, and the cause is shown |
| §4.7 routes | One question per row reaches its route; an unsure router uses hybrid search |
| §4.7 model steps | A document number reaches its route without a model call; a rewriting, routing, splitting or grading step that returns nonsense, or nothing, still ends in an answer or "not found" |
| §4.7 tables and graph | A column that does not exist, SQL text in a value, a write: refused. The sum is calculated by code |
| §4.8 fallbacks | Without reranker or embedding server the answer arrives and says what was reduced; without the answer model the passages appear as search results |
| §4.8 context | Duplicate passage once; one document does not take all the room; what is dropped is reported; with a slow stand-in the budget shrinks to the recorded wait |
| §4.9 evidence | A number not given, a changed figure, a changed date, a sentence without a source: each removed or marked; with none left, "not found" |
| §4.9 loops | The correction loop and agentic search stop at the limit; with a model not on the list agentic search does not start |
| §4.10 records | Delete-my-records leaves nothing of that person; expiry deletes; the cache does not serve another permission group |
| §4.11 runner | Against the stand-in: a wrong result is reported as wrong, a crash as an error, not as a score; a changed corpus changes its hash |
| §5 models | One byte changed in a shipped model: the build fails and the app disables OCR with a message |

Search quality is not asserted in the default run. It is measured by §4.11, as a live check the human
approved. A task that changes chunking, an index, a route, a prompt or a value of §4.13 has a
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
- [ ] `RAG stages built` in `DECISIONS.md` is true, and every value the code uses is recorded

Parser, chunking, index, route, prompt or model change:

- [ ] Small question set run on the approved live check; numbers before and after in the report
- [ ] If the index recipe changed: old index refused, rebuild tested

New store, cache or derived data:

- [ ] Removal, permission and sending-scope tests extended to it

Stage finished:

- [ ] Full question set run; result file committed; decision entry written

Packaging, dependency or shipped-model change:

- [ ] Self-check with §5's additions passes on the build
