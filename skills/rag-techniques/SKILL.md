---
name: rag-techniques
description: Build, try or judge an advanced document-search technique under module-rag — learned sparse, multi-vector or page-image search, a knowledge graph with community summaries, agentic search, source-code search with tree-sitter, CRAG web search, Docling, sharding, and training an embedding, reranking, answer or search model — and look up what each technique of module-rag §4.14 costs on a PC without a graphics card. Use when a task belongs to stage S10 or S13; when planning which techniques a stage builds or leaves out; when the human asks whether their PC can run a technique, or why the app is slow with one; when code for the graph, search tools for a model, a code index or a training project is about to be written; or when DECISIONS.md has no line for a technique of a finished stage. Not for measuring (rag-eval) or for installing parsers, indexes and OCR (rag-setup).
---

# rag-techniques

Procedures for `rules/module-rag.md` §4.6, §4.9 and §4.14 to §4.16. The rules stay there and hold for
every technique here: permission in the query, sending scope, removal with the document, evidence.
Section numbers with "rule" are those of that file.

## 1. For every technique

1. Read its rule section and its row in §2. Name its port (rule §3); the simplest implementation is
   already behind it, so only one implementation is added.
2. Write the condition for making it the default into `DECISIONS.md` before any run (skill `rag-eval` §1).
3. New dependency or model: licence at the pinned version, then the human's approval. An adopted
   Alternative of rule §1 is an ADR (skill `adr`).
4. Write the removal, permission and sending-scope tests for whatever it stores, then the code.
5. Work that puts many documents through a model starts with a sample and an estimate (rule §4.10). No check
   for a graphics card switches anything off.
6. Compare with and without it (skill `rag-eval`). Record the result: default, available but off, or left out,
   with the numbers or the reason.

With `Evaluation: none` in `DECISIONS.md` (rule §4.12), steps 2 and 6 are one line: built because it is on the
`Advanced:` line, `not evaluated`.

## 2. Every technique, and what to expect

The last column helps with planning and is never a condition: each technique may be built and tried on any
PC. "Light" means usually comfortable on an office PC. "Heavy" means long waits are likely without a
graphics card; a smaller model, fewer documents or a night run make it possible. These are judgements
made before any measurement; the project corrects them in `DECISIONS.md`. The sections are those of the rule.

| Technique | Section | Stage | Expect |
|---|---|---|---|
| Structure-based, fixed-length, semantic chunking; tables as chunks | §4.5 | S2 | Light |
| Parent and child; chunk quality | §4.5 | S7 | Light |
| Contextual retrieval; summary tree (RAPTOR) | §4.5 | S7 | Heavy for large collections: every chunk goes through a model |
| Late chunking | §4.5 | S7 | A server that returns token embeddings |
| Analysed keywords, three-character index, dictionary | §4.6 | S3 | Light |
| Vector search; 8-bit and 1-bit vectors | §4.6 | S4 | Light |
| Learned sparse search (SPLADE family) | §4.6 | S10 | Heavy while indexing |
| Multi-vector search (ColBERT family) | §4.6 | S10 | Heavy; several times the index size |
| Page-image search (ColPali family) | §4.6 | S10 | Heavy, and needs PyTorch (§3) |
| Rank fusion; weighted fusion; metadata profiles | §4.8 | S5 | Light |
| Reranking by cross-encoder | §4.8 | S6 | Light |
| Reranking by a chat model or a multi-vector model | §4.8 | S6 | Heavy |
| Follow-up rewriting, splitting, several wordings, HyDE, filters | §4.7 | S8 | Light, one model call each |
| Routing | §4.7 | S8 | Light |
| Table query; whole document (CAG) | §4.7 | S10 | Light; the second needs a long context |
| Whole document with its state saved to disk (KV cache) | §4.7 | S10 | Light; much disk space. Measured with a 0.5B model and 4,000 tokens on a processor: 21 seconds before the first word without it, about 1 with it, 48 MB |
| Knowledge graph with typed steps; community summaries (GraphRAG) | §4.6, §4.7 | S10 | Heavy to build: every chunk goes through a model |
| Context compression, conflicts, balance | §4.8 | S9 | Light |
| Claim check; correction loop (CRAG) | §4.9 | S9 | Light |
| Web supplement (CRAG web search) | §4.9 | S10 | Light; the question leaves the PC. A search service, often paid beyond a small quota |
| Agentic search | §4.9 | S10 | Heavy: several model calls per question; a model that calls tools reliably |
| Layout analysis and OCR | §4.2 | S10 | Light for a few pages; 3 to 20 seconds a page measured on a processor |
| Picture and chart descriptions; document-reading model | §4.2 | S10 | Heavy; a vision model |
| Answer cache; two indexes together | §4.10, §4.8 | S11, S12 | Light; the second needs a server |
| Replicas, partitions, sharding | §1 | S12 | Several servers to keep running |
| Source code: exact search, syntax tree, relations | §4.16 | S10 | Light |
| Tuning embedding and reranking models | §4.15 | S13 | Heavy; training pairs. Small models can be tuned on a processor, slowly |
| Tuning an answer model on reading passages, self-checking included (RAFT, Self-RAG) | §4.15 | S13 | Heavy; many checked answers |
| Search policy by reinforcement learning (Search-R1 family) | §4.15 | S13 | The heaviest; many questions with a checkable answer. A rented server may be used with made-up or public documents only |

## 3. Further indexes

- **More than one representation** (S10): learned sparse, multi-vector (one vector per word, late interaction)
  and page-image search are additional indexes beside the keyword and vector index. Each joins through fusion, takes the same
  permission condition, and is removed with the document.
- **Learned sparse and multi-vector** can come from one ONNX model (BAAI/bge-m3 and its conversions: sparse weights and one vector per word in one
  run). Sparse weights are rows `(token, chunk, weight, permission)`; the score is the sum of the products. Vectors per word are kept as 8-bit
  numbers and compared only for the candidates of the other searches.
- **Page images** need PyTorch today, which makes the app gigabytes larger: an ADR, or a server app. They need no OCR and find tables and
  drawings by sight; about 4 seconds a page on a processor with a 1.7B model.
- One at a time, each measured against the hybrid search already there. Record the index size and the
  indexing time beside the search numbers.
- **Tests**: For every index in use: permission, scope and removal tests pass; with 1-bit vectors the final order equals the full vectors' order for the candidates.

## 4. Knowledge graph, contexts, summaries

- **Graph.** Entities and relations are extracted from chunks with a fixed schema. Every node and
  relation points to the chunks it came from, and every chunk to its nodes. One without a source
  chunk is not stored. Groups of closely related entities get a summary (community summary) for questions about
  themes and links across the whole collection; it follows the rules of the summary tree.
- The schema of the answer lists the kinds of things and the kinds of relations as `enum`; names are accepted only when they
  stand in the chunk or its headings.
- **Try ten chunks first and show the human the relations.** A 4B model gave wrong or empty relations for most chunks, at 40 to
  50 seconds each on a processor. When more than two in ten are wrong, build the graph only from what code can read (letter fields,
  table rows, references between articles) or with a larger model, and say so. A wrong graph is worse than none.
- Graph questions run as the typed steps of rule §4.7, never as a query a model wrote.
- **Contexts** (contextual retrieval): give the model the heading path of the chunk with the document; without it a small model placed a passage in
  the wrong section. About 7 seconds a chunk with a 4B model on a processor. A run that continues skips chunks already done.

- **Pictures and charts**: ask a small vision model for free lines, `name: number`, one per line, then one sentence on what the picture shows. In a
  fixed JSON form a 2B model gave wrong names and lost numbers that it read correctly as lines. Compare the numbers with the OCR text of the
  same picture; one that OCR does not have is left out.

## 5. Agentic search

- **Search by the model** (agentic search): the model may call search and open-passage tools in
  rounds. The tools only read, take the asking person's rights, and follow `module-ai-api.md`
  §4.8; the number of rounds is limited; anything beyond reading needs the person's approval. It is on
  by default only with an answer model it passed the evaluation with; `DECISIONS.md` lists them. With any
  other model the fixed routes of rule §4.7 answer until the user switches it on, and the screen then says
  that it was not tested with this model. The limits and checks are the same either way.
- For each answer model: run the full question set with it on and off. A model that passes is added to the list
  in `DECISIONS.md`.

## 6. Source code

- **Exact search first.** A name, an error message or a setting is found by exact text and by regular
  expression over the current files, with file and line. The three-character index narrows the files. Vector
  search is added for questions in plain words, never used alone.
- **Structure.** Each file is read into a syntax tree. A chunk is a whole function, method or class with its
  comment, never a slice of so many lines; its context is the file path and the names around it. A file
  with errors is still read, and a language without a grammar is searched as text.
- **Relations** are rows of the graph of §4: defines, calls, imports, reads which table or setting. They come from
  the syntax tree, not from a model. A call the tree cannot resolve for certain is marked "possible".
- **The model searches in rounds** with four read-only tools: list files, search text, open lines, follow a relation.
  Rule §4.9 sets the limits.
- **Position** is the file, the first and last line, and the commit or file hash. An answer about code cites them.
- **Installing the grammars**: skill `rag-setup` §1.
- What is never read, run or indexed: rule §4.16.
- **Tests**: A function is found by name, by its callers and by a question in plain words, each with file and lines; a broken file is still searchable; a key in a source file appears in no index; nothing in the code is run.

## 7. Training

- **Where.** In a project of its own with its own environment. Neither the training code nor its libraries
  reach the shipped app; the result is a model file served like any other through
  `module-ai-api.md`, or an ONNX file shipped by rule §5.
- **Base model.** From its original developer, at a pinned commit, under a licence that allows changing it and the
  project's use of the result.
- **Data.** Question, right passage and wrong passages, or question and checkable answer. The questions of rule §4.11
  are never trained on: they would then measure memory. Marks from "Wrong" (rule §4.10) are used only after a
  person has checked them and agreed. A model can repeat what it was trained on: personal
  data is replaced first, and a model trained on restricted documents is itself restricted to
  the people who may see all of them. Work documents are never sent to a hosted training service.
- **Search policy.** The model learns when to search, with which words, and when to stop. The reward is computed by
  code: the final answer is right and its citations hold (rule §4.9). It practises on the made-up
  documents through the read-only tools of rule §4.9, with the same limit on rounds. The result is an
  answer model like any other: it enters the list in `DECISIONS.md` only by passing rule §4.11.
- **Registration.** `DECISIONS.md` records the base model and commit, the data's version and origin, method and
  settings, the SHA-256 of the result, and the numbers against the base model on questions not
  used in training. Before use the model passes the fixed numbers of rule §4.11 and a set of attacks:
  instructions in documents, and requests for the personal data it was trained near. Weights are GGUF,
  safetensors or ONNX, never pickled. The model app accepts only models in its catalog, so the ADR
  says whether the catalog gets an entry or a server of the institution serves the model.
- **Going back.** The base model stays available. A new embedding model means a new index (rule §4.6).
- **Tests**: No training library in the lock file of the shipped app; no evaluation question in the training data, compared by hash.

## 8. Docling

A library (MIT) that turns PDF, office files, HTML and pictures into blocks and tables. It reads the user's documents
each time one is added, so an app that relies on it ships it. Two uses; the first comes first (§11):

- **In development only**: a dependency group that is not built into the app. Read the evaluation documents with it and with the
  app's parsers, and compare words found, tables and reading order. Good for finding what a parser misses.
- **In the app**, by an ADR that names the size. The default installation brings PyTorch; use the build for processors when there is no
  graphics card (measured on Linux: 6.1 GB with the graphics-card build, its two layout and table models 0.5 GB more).
  A server app bears this more easily than an installer.

Either way:

- HWP and HWPX stay with rule §1: Docling does not read them.
- PDF blocks carry page and position. DOCX blocks carried none when tried, so the adapter numbers the paragraphs itself; without a
  position there is no citation.
- The first run downloads models. They are fetched at build time, checked by hash like those of rule §5, and given by
  path (`artifacts_path`); at run time nothing is downloaded. It runs in the child process of rule §4.2.
- **Tests**: with the network blocked a PDF is still read; every block of every format has a position; the parser tests of rule §6 pass.

## 9. Web supplement, and more than one server

- **Web supplement.** One port `WebSearch`, one adapter. Its ADR names the service, its price, and what it keeps of a question.
  It runs only after the correction loop ended with "not found". The app shows the text to be sent, with personal data already replaced;
  the person may change it, then sends or cancels. Only the texts the service returns are used: no page is opened.
  They go into a prompt as marked data. The service's address joins the network guard's list only while the feature is on, and
  local-only mode keeps it off.
- **More than one server.** Measure first which part is slow. Then the smallest step that helps: partitions in PostgreSQL by a field most searches filter
  on; a read replica for searches; then a self-run Qdrant or OpenSearch with shards and replicas. A removed document or a changed
  permission must hold on every copy before the app reports it done: test with one copy stopped and started again.

## 10. Whole document with its state on disk

The next paragraph is the same in `rules/module-ai-local.md`. Change both or neither.

> **Saved document state**, off until the person switches it on in the model app. The folder `prompt-state` beside
> `endpoint.json` exists only while it is on, and that tells a calling app that it may be used. The app calls
> `POST /slots/<n>?action=save` or `restore` on the `answer` server, with `{"filename": "<random ID>.bin"}`, and
> sends `"id_slot": <n>` with the question. A file holds the document's text in another form. The calling app deletes
> its file when the document is removed or changed, or its permission or sending scope changes. The model app
> deletes every file when the person switches it off, and when the answer model or the runtime changes. A state that
> cannot be restored is not an error: the document is read again.

- The state is made from the text that goes into the prompt, stand-ins for personal data in place. Beside the feature the app says that
  the contents of documents stay on the disk.
- Restore, then ask with the same slot number; the document comes first in the prompt and unchanged. Without the folder, or after a
  failed restore, ask as usual.
- Keep the file's name with the document's row, in the same transaction, so that removal finds it.

## 11. Parts the agent proposes when their moment comes

The human is not asked about these at the start. The agent watches for the sign, then asks one question in plain words: what
went wrong, what this part would change, what it costs, and its own recommendation. Without the sign it stays silent.

| Part | The sign | What the agent proposes |
|---|---|---|
| Docling in development | The parsers missed text or tables in a PDF or office file, and no fix of our own is in sight | To compare on those files. Nothing changes in the app |
| Docling in the app | That comparison was clearly better on the human's kind of documents | "Tables in your PDFs are read right with it. The app grows by about <measured size>." |
| RAGAS | `Evaluation: yes`, the fixed numbers are good, and answers still feel wrong; a strong judge model is there | A second opinion during development |
| Saved document state | The person asks about the same picked document again after restarts, and reading it takes longer than the recorded wait | "This document need not be read again tomorrow. Its contents then stay on this PC's disk." |
| Replicas, partitions, sharding | A server app, and search is measured too slow on one server | The smallest step of §9 |

Which document is read whole is never guessed: the person picks it on the screen ("answer from this document only"). If it does not
fit the token budget, the app says so and searches inside that document instead.
