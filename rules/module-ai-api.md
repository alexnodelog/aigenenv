# rules/module-ai-api.md

An app whose shipped product calls a model server over HTTP: the model app on the same PC,
an institution's internal server, or a hosted service.

`GLOBAL_RULES.md` → `rules/<archetype>.md` and this file → `CLAUDE.md` → current task. The
archetype rule says how the app is built; this file says how it connects to a model, what it
may send, and what it does with the answer. Where both speak, the stricter applies. This file
holds only what `GLOBAL_RULES.md` and the archetype rule do not already say. **Default** = use
it; **Alternative** = allowed with an ADR; **Prohibited** = never chosen or proposed by the
agent on its own; adopted only by an ADR the human approved (`GLOBAL_RULES.md` §12).
The §1 Prohibited column covers technology choices only; every other prohibition sits with
the rule it belongs to.

Not this module: using an AI tool to write the code (`GLOBAL_RULES.md`); downloading, running
or serving a model (`rules/module-ai-local.md` with `rules/module-model-fetch.md`); indexing
and searching documents (the RAG module, which calls models through this one).

---

## 1. Stack

**Applies to** a project from the first commit in which the shipped product calls a model.

| Archetype | Applies | Why |
|---|---|---|
| `web-python`, `web-ts`, `web-api` | Yes. Of §4.2, only the web rules | The server calls the model; the key is a deployment secret |
| `pc-app-python`, `pc-app-electron` | Yes | The user's own connection; the key is in the OS credential store or the model app's key file |
| `web-static`, `mobile` | No | There is no server to hold the key. Such a product moves to an archetype with one |
| `agent-plugin` | Only when its own MCP server or CLI calls a model server; the web rules of §4.2 | Otherwise the host's model does the work |

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| API | OpenAI-compatible HTTP: `chat/completions`, `embeddings`, `models`. Reranking: `POST <base_url>/rerank` in `llama-server`'s format, in an adapter of its own | A provider's native API, for a feature `PRD.md` requires and the compatible one lacks | A request format specific to one provider outside its adapter |
| Client — Python | `httpx2`, in one adapter | The `openai` package, under the conditions below | `litellm` and other multi-provider wrappers; `requests`, `aiohttp`; a second HTTP client for model calls |
| Client — TypeScript | Node's built-in `fetch`, in one adapter | The `openai` package, under the conditions below; `undici`, for a wait longer than the built-in limit of 300 seconds | `axios`; the `ai` package; any model client in code that runs in a browser or renderer |
| Provider | None. Address, model name and key are settings; which service a project uses is an ADR (§4.1) | — | A paid service as a default; a plan whose terms forbid the project's use |
| Orchestration | None: project-owned code | LangChain or LlamaIndex, core package only, every model and address set explicitly in code | Their hosted-service integrations; hosted tracing |
| Tool protocol | Functions of `application/` or `services/` (§4.8) | A fixed list of MCP servers, each named in the ADR with its version and allowed tools | An MCP server a user, a document or a model can add |
| Finding personal data (§4.5) | Structured identifiers: project-owned patterns. Names and addresses: a Korean named-entity model that runs on the same machine as the app, chosen by ADR | — | A detection service over the network; asking the remote model to remove personal data |
| Evaluation (§4.10) | Project-owned code | — | An evaluation framework or hosted evaluation service |

The `openai` package's conditions, because its defaults differ from the rules below: `base_url`
and `api_key` always passed; `max_retries=0`; an explicit timeout; an HTTP client created by
the project that does not follow redirects; every `OPENAI_*` variable removed from the
environment before import. Each has a test.

---

## 2. Prerequisites

| Item | Scope |
|---|---|
| The `AI:` line of `PRD.md` Constraints | What the AI does; its autonomy — drafts only, answers directly, or acts for the user; the actions that need a person's approval; the harm when it is wrong; where the model runs; the cost limit. A planner that finds the line or an item of it missing returns `BLOCKED` with a question starting `PRD:` |
| Provider account and key | Only for a hosted service. The human creates both, and sets a spending limit at the provider where it offers one |
| A model server for `tests/live/` | The human's: the model app, or an address and key in environment variables |

---

## 3. Layout

Additions to the archetype layout. `core` stands for the archetype's use-case folder:
`application/` in the PC archetypes, `services/` in the web ones. TypeScript projects use
`.ts` and the archetype's own file-name style.

```
<repo>/
├── <core>/
│   ├── ports.py             + LLMProvider, EmbeddingProvider, Reranker (those it uses),
│   │                          PiiFilter, InputGuard, OutputGuard, UsageLedger, Tracer
│   └── ai/
│       ├── prompts/         one file per prompt
│       ├── tasks.py         one function per AI task: build, call, check, retry (§4.6)
│       ├── limits.py        every limit of §4.3, decided before a call
│       └── tools.py         tool list and executor, only when the model calls tools (§4.8)
├── adapters/
│   ├── model_http.py        LLMProvider, EmbeddingProvider: the only module that calls a model
│   ├── rerank_http.py       Reranker, only when used
│   ├── endpoint_file.py     PC archetypes: reads the model app's files (§4.2)
│   └── netguard.py          PC archetypes: the runtime network guard (§4.9)
└── tests/
    └── live/                tests that call a real model: questions, rubric, runner (§4.10)
```

| Port | Behind it | Job |
|---|---|---|
| `LLMProvider` | A chat endpoint | Generate an answer, streamed, cancellable; report the finish reason and usage |
| `EmbeddingProvider` | An embeddings endpoint | Turn text into vectors; report model and dimension |
| `Reranker` | A rerank endpoint | Order passages for a question |
| `PiiFilter` | Patterns and a local model | Replace personal data with stand-ins; fail when it cannot check |
| `InputGuard` | Project code | Decide whether an input may go to the model |
| `OutputGuard` | Project code | Decide whether an answer may be shown, stored or sent |
| `UsageLedger` | The app's database | Reserve, settle and total usage |
| `Tracer` | The app's database or log | Record each step of a request (§4.7) |

- `LLMProvider` has the same shape in every app built on these rules, whatever is behind it:
  messages, tools, an output schema, a token limit and a cancel signal in; text pieces, tool
  calls, a finish reason and usage out. Changing from a local to a hosted model changes
  settings, never `<core>`.
- `tests/test_boundaries` also fails on: a model client or HTTP library imported in `<core>`,
  or used for a model call outside `model_http` and `rerank_http`; either adapter reachable
  from code that runs in a browser or renderer; and, in the PC archetypes, any network
  library outside `netguard`, those two adapters, and adapters `DECISIONS.md` lists by host.

---

## 4. Runtime

Every rule below that a program can check has a test in §6, listed under the same number.

### 4.1 Provider and terms

- The project's ADR names each server the product is meant to use, and for a hosted service
  records from its current terms: whether the plan permits the project's use; whether inputs
  are used for training; how long inputs and outputs are kept, and where; and the date read.
- A plan that trains on inputs receives public data only. A provider option that stores
  requests is switched off in the request.
- A provider's own tools — web search, code execution, file storage — stay off unless
  `PRD.md` requires them.
- **"OpenAI-compatible" is not one behaviour.** Servers ignore fields without an error, the
  strict form of a tool or output schema among them. No rule here may rest on a server
  honouring a field: what matters is checked in the app's code after the answer arrives.

### 4.2 Connection

All archetypes:

- Address, model name and key come from settings, never from code, a request, a document or
  a model's output.
- An address is `https`. Plain `http` is accepted for a loopback address only. An
  institution's internal server without TLS needs an ADR naming the server and who accepted
  the risk; the app then accepts that private address only.
- A redirect is an error, never followed: it would carry the text to another address.
- A failure never moves a request to another server. Changing server is a person's action in
  settings.

Web archetypes, and an `agent-plugin` server:

- Address, model name and key are environment variables, documented in `.env.example`, read
  by the archetype's configuration module, and validated at start. They never reach a page,
  a client bundle, an API response or an error message.
- A page with an AI feature says, beside the input, which server or service receives what is
  typed, and for a hosted service that personal data is not to be entered.

PC archetypes offer two ways, on one Connection settings screen, per role the app uses:

- **Automatic**, the default until the user saves another connection. The app connects
  through the files the model app publishes. The paragraph below is the whole agreement
  between an app that serves a model and an app that calls one. The rule for serving apps
  carries the same text. Change both or neither.

> The app that serves models publishes them in one folder per user, the folder
> `platformdirs.user_data_dir("local-model-endpoint", appauthor=False)` returns (on Windows
> `%LOCALAPPDATA%\local-model-endpoint`). The folder holds two files, both readable by the
> current user and by no other ordinary account. `api-key` is the key as ASCII text on one
> line, with no byte order mark and no line break. `endpoint.json` is UTF-8 JSON:
> `{"schema": 1, "provider": <app name>, "updated": <UTC time>, "active": {…},
> "candidate": {…}, "previous": {…}}`. Each of the last three maps a role — `answer`,
> `coding`, `embedding`, `reranker` — to `{"base_url": "http://127.0.0.1:<port>/v1",
> "model": <name to send>, "sha256": <model file hash>, "context": <tokens>,
> "status": "running" | "paused" | "stopped"}`; an `embedding` entry also has
> `"dimension": <n>`. A role that is not served is absent. Both files are replaced atomically
> and never written in place. The port of an `active` role and the key change only when a
> person changes them. Every request carries the header `Authorization: Bearer <key>`.
> `answer`, `coding` and `embedding` speak the OpenAI-compatible API; `reranker` is not part
> of that API and is called as `POST <base_url>/rerank` in llama-server's own format. A
> calling app reads both files each time it connects and never copies the key elsewhere. It
> refuses a `base_url` whose host is not `127.0.0.1`, a `schema` it does not know, and an
> `active` embedding whose `sha256` or `dimension` differs from the one its index was built
> with. On 401 or a refused connection it reads both files again and retries once, then
> tells the user the model app is closed or the connection changed. After an embedding model
> changes, the old one stays under `previous`, still running, until the user ends it, so a
> calling app searches its old index with `previous` while it builds the new one.

- With no `endpoint.json` the app says that no model app was found, and offers to look again
  and to open the direct settings.
- **Direct**: the user enters an address, a model name and a key. The key goes to the OS
  credential store. This is how any other local server, an institution's server or a hosted
  service is used.
- `localhost` in an address is stored as `127.0.0.1`.
- Before saving an address that is not loopback, the app shows that address and says that
  what the user types, and pieces of their documents where the app sends them, will be sent
  there. It saves only after the user confirms. For work use it adds that a public
  institution's staff may send a hosted service only what may be made public. Any later
  change of the address asks again.
- For a loopback address entered directly, the screen says that this app cannot vouch for
  where that server's model came from or whether its chat template was altered.
- **Test connection**, for an outside address only after that confirmation, sends one fixed
  sentence that holds no user data, and checks only what the app uses: the server answers, the
  key is accepted, the model name exists, an answer arrives, it streams, the output schema
  holds, a tool call comes back, the embedding dimension. Each line shows passed or failed; a
  failure says what to do. A feature whose check failed is disabled and says why.
- A key typed by the user is masked until they press Show, with a Copy button; the clipboard is
  cleared after the time in `DECISIONS.md`, only if it still holds the key. In automatic mode
  the key is not shown: the model app shows it.
- The main window always shows where the model runs: on this PC, or the remote host's name.

### 4.3 Calls and limits

- Every call sets a maximum output, a connection timeout, a limit on the wait for each piece
  (a longer one for the first), and a limit on the whole call. The client's default timeouts
  are never relied on.
- Each AI task has limits on: input length, output tokens per call, model calls per request
  (retries and tool rounds counted), time per request, and requests running at once. The app
  has a limit per user per day and one for the whole app per day. A web app with anonymous
  visitors applies the per-user limit per client address.
- Limits are enforced in code before the call. The ledger reserves the most the call could
  use, in one transaction that fails when a total would be passed, and settles it to the
  reported usage afterwards. A call that reports no usage, or whose outcome is unknown, keeps
  its reservation. The totals survive a restart. An app without a database adds the one its
  archetype names. A place counted as "running at once" frees itself when the whole-call time
  limit passes, so a crash does not hold it.
- For a hosted service the daily limits are also kept as money, from prices recorded in
  `DECISIONS.md` with the date read; the app's daily limit follows the cost limit in
  `PRD.md`. For a server on the same PC only the per-request limits apply.
- A request over a limit is refused before anything is sent, and the user is told which limit
  and when it frees.
- **Retries.** Apart from the one retry of §4.2's agreement, a call is repeated automatically
  only when it certainly did no work: the connection was refused, or the server answered 429
  or 503. It waits as long as the server
  says, up to a recorded maximum. A timeout or a connection lost after sending is reported, and
  the user decides; repeating it can charge twice. Repeating after a failed output check is
  §4.6. All repeats count against the request's limit.
- Cancelling closes the connection, and works from the first moment of the wait.
- An answer is complete only when the finish reason says the model stopped by itself. Cut off
  by length, cancelled, refused by the provider, ended without a finish reason, or failed:
  each is shown as that, never as an answer.
- A prompt too long for the model's context is refused or loses whole passages, lowest-ranked
  first, and the user is told how many. It is never cut mid-passage. Length is estimated with
  a recorded ratio before the call, because servers differ in how they count; a server's
  "context exceeded" error is handled the same way.
- A response body and each streamed line have a size limit, refused above it.
- A model server that is down, slow or refusing is an error the user sees, with what to do.
  The app never fills the gap with a made-up or an older answer.

### 4.4 Prompts and answers

- Prompts are files under `ai/prompts/`, changed by commit like code. No key, address or
  personal data is in one, and nothing in one is relied on to stay secret.
- What the user typed, document text and tool results go into the prompt as marked data,
  apart from the instructions. An instruction found in them carries no authority.
- Model output, tool-call arguments included, is external input (`GLOBAL_RULES.md` §5.5,
  §11): parsed and checked before use, never executed, never used to build a query, a path, a
  command or an address without the checks that rule sets for user input.
- Output is displayed as plain text. Rendering it as Markdown is allowed with raw HTML off, no
  image or other resource loaded from it, and links shown as text with their full address. In
  a web page such a link may be clickable when it is `https`; it is never opened by the app
  itself. Any other rendering as HTML is PROHIBITED.
- A model's reasoning text, where a server returns it separately, is not shown as the answer
  and is not stored.
- Text a model wrote is labelled as such where the user reads it, and stays a draft until a
  person accepts it when the autonomy in `PRD.md` is "drafts only".

### 4.5 Personal data and guards

- Detection: structured identifiers — resident registration numbers, phone and account
  numbers, email addresses and the like — by pattern; names and addresses by a Korean
  named-entity model. The same value gets the same stand-in.
- A failed check digit never clears a match: resident registration numbers issued since
  October 2020 end in random digits.
- Remote sending, embedding and generation alike: only pseudonymised text is sent. When the
  check fails, nothing is sent. The original text is never logged. Reranking sends text too
  and falls under the same rule.
- Only text is sent to a model. These checks cannot read an image, a recording or an attached
  file, so sending one needs an ADR, and to a remote address it stays PROHIBITED while the app
  handles real personal data.
- Remote means any address that is not loopback, an institution's own server included. At
  security level **production** both kinds of detection run. At **verification**, where real
  personal data is not allowed at all, the pattern check alone is required.
- A check that errors, times out or cannot load its model has failed. No setting, and no
  button, sends the text anyway.
- The table from stand-in to original stays on the machine that made it, encrypted, and is
  never sent, logged or put in a trace. Stand-ins are turned back into the originals only
  where `PRD.md` says so, after the output guard, by code.
- **Input guard.** Every input passes it before the model: length and form, then text that
  tries to replace the instructions. It lowers the number of attacks that arrive; it is
  never the reason a tool or a permission check is relaxed.
- **Output guard.** Every answer passes it immediately before it is shown, stored or sent.
  Personal data in it is masked, except where `PRD.md` says the original is shown. An answer
  holding content the asking user is not permitted to see is blocked, and a message says so.
  Text is shown only after it has been checked: whole, or streamed sentence by sentence.
- Where the product cites sources, 100% of citations point to a passage that was given to the
  model; where it has per-user permissions, 100% of passages a user may not see are blocked.
  Neither figure is a setting. The model used as a judge, and its threshold, are recorded in
  the app's `DECISIONS.md`.

### 4.6 Output the program uses

- Where code reads the answer, the request carries a JSON schema (`response_format` of type
  `json_schema`, `strict`), and the app parses the answer into its own type whatever the
  server promised.
- Schemas use only what every server accepts: every property listed in `required`, `null` for
  an absent value, `additionalProperties: false`.
- An answer that fails the check is asked for again, with the reason, at most the recorded
  number of times; then the task fails and says so. An answer cut off by length is not
  repeated with the same limit.
- Layout, numbering, dates, totals and file formats are produced by code, not asked for in
  the prompt.
- Whether a task is finished is decided by code that returns passed, or failed with the
  reason. A model's statement that it is done decides nothing.

### 4.7 Records

- Each request writes one record per step: request ID, step, time and duration, server host,
  model name as the server reported it, prompt file and its commit or hash, tokens, cost,
  finish reason, repeats, limits hit, guard results, tool name and target.
- Prompts, answers, document text and tool arguments that hold user content are not in the
  record. A product that needs to keep conversations says so in `PRD.md`; they are user data
  in the app's own store, with a retention time and a way to delete them.
- An action that needed approval records who asked, who approved, what was shown, and the
  result. These records are append-only.
- A record outlives the request that failed, and an administrator, or the user of a PC app,
  can read them on a screen or in one file.

### 4.8 Tools

Applies when the model chooses tools. Which tools exist follows `PRD.md`; this is the floor.

- Tools are functions of `<core>` with typed arguments, validated before they run, from a
  list fixed in code.
- Every permission is enforced by the code that executes the tool, never by the prompt: which
  tools this run may call, which records, paths or hosts each may reach, and which calls need
  confirmation. A tool acts with the rights of the user who asked, never with the app's own.
  A refused call is reported to the model as refused.
- A tool that changes, sends, deletes, publishes or spends runs only after the user confirms
  that call. The confirmation is drawn by the app from the validated arguments, never from
  the model's description, and shows the tool, every target, the action, and the content or
  the difference. What runs is exactly what was shown; a target that changed since is
  refused. Reading asks nothing, so that a confirmation stays worth reading.
- No tool runs a shell command, evaluates code, or requests an address the model supplies.
- An action with an outside effect carries an ID made before the first attempt, so a repeat
  does not do it twice.
- The loop has a maximum number of rounds. At the limit it stops and tells the user. The same
  call with the same arguments failing twice ends the loop.

### 4.9 Network guard and local-only (PC archetypes)

- The guard is installed by the first statements of the entry script, before any other
  import, and first in every child process. It refuses every connection, datagram, name
  lookup and non-loopback bind, except to registered endpoints: a pair of host and port.
- Only `netguard` changes the list. The model adapter registers the endpoint of a connection
  after §4.2 accepted it, and removes the ones it replaces. In automatic mode these are the
  ports in `endpoint.json`, and nothing else on the PC.
- While every connection is loopback the app is **local-only**: no outside endpoint is
  registered, and the main window says that nothing leaves this PC. §4.3's daily and cost
  limits, and the remote rules of §4.5, do not apply. The output guard's permission check does;
  its masking applies where `PRD.md` or another module asks for it, since the person already
  has the text on this PC.
- Saving a remote connection (§4.2) ends local-only and registers that one host. When the
  operating system names a proxy, that address is registered too and shown on the screen. A
  loopback connection never uses a proxy.
- Another outside connection that `PRD.md` requires is registered by its own adapter, with
  its host in `DECISIONS.md`; such an app never says that nothing leaves the PC.
- In Electron the guard covers the main process and each `utilityProcess` through Node's
  sockets, datagrams and name lookups. Chromium has its own network code: the session's
  `webRequest` handler refuses every request that is not the app's own origin, and
  `net.fetch` and `net.request` are not used.
- The guard covers the app's own language, not native code. `README.md` says so, and that
  against a compromised library the protection is a PC with no network.

### 4.10 Evaluation

- `tests/live/` holds a fixed set of questions for each AI task: ordinary ones, ones the
  product must decline, and ones with an instruction hidden in the data. All are made up. The
  human confirms the expected answers in `PRD.md`; the agent writes the rest.
- What has a right answer is judged by code. Only what does not is judged by a model, given a
  written rubric, and the judge is not the model being judged.
- Each question runs the recorded number of times; the report gives the average and the
  worst.
- A run calls a real server, so it happens only as a live check the human approved, and states
  the most it can cost first. It prints one short report in plain words: passed or not, what
  changed since the last run, the model name, tokens and cost.
- A change to a prompt, a model, a schema, a tool's description or a limit has a passing run
  in its done condition. Pass marks are recorded before the run, not after it.
- A smaller model, a cache, or routing between models is adopted by an ADR that quotes an
  evaluation showing the need.

### 4.11 Settings recorded in `DECISIONS.md`

No code path uses a value that is not recorded, and a release is not proposed while any is
missing.

| Setting | Applies to |
|---|---|
| Servers, plans, terms and the date read; prices | §4.1, §4.3 |
| Connection, first-piece, next-piece and whole-call time limits | §4.3 |
| Input length, output tokens, calls and time per request, requests at once | §4.3 |
| Daily limits per user and for the app, in tokens and in money | §4.3 |
| Longest retry wait; response size; characters-per-token ratio | §4.3 |
| Time limit of the personal-data check; the named-entity model and its hash | §4.5 |
| Repeats after a failed output check | §4.6 |
| Retention of records and conversations | §4.7 |
| Rounds per tool loop | §4.8 |
| Outside hosts other than the model server | §4.9 |
| Runs per question, pass marks, judge model | §4.10 |
| Clipboard clearing time; message wording | §4.2 |

---

## 5. Build and package

- No key, and no address of a hosted service, is in the artifact. A PC app ships with
  automatic connection and nothing else set.
- **Self-check** (PC archetypes) adds, with no model server needed: under the guard a
  connection to `192.0.2.1` and one to an unregistered loopback port are refused, in the main
  process and in a child; a stand-in server on a registered port gets one request and its
  answer is read. The endpoint folder is redirected into the self-check's temp directory.
- **Smoke test** (web archetypes) starts the built app with a stand-in server as its model
  address, and also with that address unreachable: the app starts, its other pages work, and
  the AI feature reports the failure. The health check does not call the model.
- The named-entity model, when used, ships inside the installer or the container image. The app
  never downloads or updates it.
  - Its ADR records the developer, the official page, the exact commit, the SHA-256, the
    licence of the weights and any terms on the data it was trained on. All of them permit
    the project's use; a non-commercial term on either rules the model out for
    every use but personal.
  - It comes from its own developer, not a re-uploader, in ONNX, GGUF or safetensors. A
    pickle-based file (`.bin`, `.pt`, `.pth`, `.pkl`) or one that needs
    `trust_remote_code` is PROHIBITED.
  - The build checks the SHA-256 before packaging and the app checks it before loading. A
    mismatch is a failed check (§4.5): nothing is sent, and the app says to reinstall.
  - A new model version is a dependency change: new hash, licence read again, the detection
    tests of §6 run again, then a release. Its licence text ships with the app.
- `README.md` states where the model runs, what is sent there, what is not covered (§4.9), and
  how to connect. Its Architecture section lists the model server as an external service.
- CI never holds a model key. `tests/live/` does not run in CI.

---

## 6. Testing

The default run calls no model. `<core>` is tested with fake ports; the adapters with a small
stand-in server on 127.0.0.1 that replies from fixtures, faults included. Outside addresses
are blocked for the whole run:

| Archetype | How |
|---|---|
| `pc-app-python` | `pytest-socket` with `--disable-socket`; tests that need the stand-in add `--allow-hosts=127.0.0.1` |
| `web-python`, `web-api`, a Python `agent-plugin` | `pytest-socket` with `--allow-hosts=127.0.0.1,::1`. The framework's test client needs loopback sockets, so `--disable-socket` breaks it |
| `web-ts`, `pc-app-electron`, a TypeScript `agent-plugin` | A Vitest setup file for the Node project that makes `net.Socket.prototype.connect` and `dgram` sends throw for any address that is not loopback. This covers `fetch`, `http`, `https`, `http2` and `tls` |

Tests under `tests/live/` are marked `live`, excluded from the default run, and run by §4.10; run
explicitly, a missing server is a failure, never a skip.

| Rule | Test |
|---|---|
| §3 boundary | Importing the model adapter from a page, a client component, a renderer or `<core>` fails the check. The built client bundle holds neither the key nor the address |
| §4.1 fields | With a stand-in that ignores the schema and the strict flag, wrong output is still refused |
| §4.2 address | `http` to an outside host is refused; a redirect is an error and the second address gets nothing; an address in user input, a document or a model answer changes nothing |
| §4.2 failure | With the server down, no other configured server gets a request |
| §4.2 contract | With stand-in files: each refusal the paragraph lists; after the key or port changes, the next request succeeds without user action; closed model app → the message; one retry, not more; no key text in any file, database or log of this app |
| §4.2 automatic | With the files present and nothing saved, the first start connects with no input; without them the screen offers both ways |
| §4.2 web notice | The page names the receiving service beside the input, and follows the setting |
| §4.2 direct | Testing an unconfirmed outside address sends nothing. The key is in the credential store and nowhere else; an outside address is not saved until confirmed and asks again when changed; the loopback notice shows; each item of the connection test fails on its own with its message, and disables its feature |
| §4.2 key display | Masked at first; the clipboard is cleared after the time, and not when it holds something else |
| §4.2 location | The window names the right place after each change of connection |
| §4.3 limits | Each limit, one over, is refused and the stand-in receives nothing. Two requests at once cannot pass a total together. A restart keeps the totals. A call with no usage keeps its reservation |
| §4.3 retries | 429 waits and repeats, within the maximum; a connection lost after sending is not repeated |
| §4.3 endings | Each finish reason, a stream that stops without one, a server that hangs before the first piece and one that hangs in the middle: each ends in time and is shown as what it is. Cancel works in each wait, and the stand-in sees the connection close |
| §4.3 length | A prompt over the limit loses whole passages and the user is told; a server's "context exceeded" answer does the same |
| §4.4 display | An answer holding `<script>`, an image address and a `javascript:` link shows as text, and nothing is requested |
| §4.4 data | A document that contains instructions sits in the marked data part of the request, and a tool call it asks for is refused by the executor |
| §4.5 remote | With made-up personal data in the question and in a document, no original value is in any request the stand-in receives, embeddings included; the same value has the same stand-in |
| §4.5 pattern | A made-up resident registration number whose check digit is wrong is still replaced |
| §4.5 failure | A check that raises, hangs or lacks its model: nothing is sent, and no path sends it anyway |
| §4.5 output | Personal data in an answer is masked, and an answer with content the user may not see is blocked, before anything is shown or stored; the same when the value is split across two streamed pieces |
| §4.5 text only | An image or a file handed to a model call is refused |
| §4.5 citations | A citation of a passage that was not given is caught |
| §5 named-entity model | With one byte of its file changed, the build fails, and the app loads nothing and sends nothing |
| §4.6 schema | Wrong type, missing field, extra field, text around the JSON, and a cut-off answer are each refused; repeats stop at the number; "done" with a failing check is a failure |
| §4.7 records | After a request with a marker string in the question, the document and the answer, neither the marker nor the key is in any record or log; an approved action records both people |
| §4.8 permissions | An unlisted tool, wrong arguments, another user's record, a path or host outside the list: each refused, nothing changed |
| §4.8 confirmation | Before it nothing changes; after it exactly what was shown changes; after a refusal nothing changes; a target changed since is refused; the text on screen comes from the arguments, not the model |
| §4.8 loop | Stops at the round limit and on the same failure twice; a repeated action with one ID happens once |
| §4.9 guard | Refused in the main process and in a child: an outside address, a name lookup, UDP, an unregistered loopback port. Allowed: the registered one. After a change of connection the old one is refused. In local-only, registering an outside endpoint is refused |
| §4.10 live | The runner is tested against the stand-in: it reports a failure as one, and refuses to start without the approval flag the human passes |

---

## 7. Where agents go wrong

1. Putting the key in `NEXT_PUBLIC_*`, a template, or the renderer "for now", or passing
   `dangerouslyAllowBrowser: true`.
2. Assuming a strict schema makes parsing safe. Some compatible servers ignore `strict`; all
   of them can return half a JSON document with status 200 when the output limit is reached.
3. Checking that the server returned the requested model name. `llama-server` answers any name
   with the model it has loaded; what is served is in `/v1/models`.
4. Reading `tool_choice: "required"` as a guarantee. An answer with no tool call is possible
   and is handled.
5. Raising a timeout or the token limit to make an evaluation pass.
6. Calling a hosted service when the local server fails, so the demo works.
7. Writing the older forms: `functions` and `function_call`, `openai.ChatCompletion.create`,
   the Assistants API, `/v1/completions` for chat.
8. Taking the connection lost during a long local answer for a bug in the server: Node's
   `fetch` gives up after 300 seconds without data.

---

## 8. Definition of Done — additions

Every task here:

- [ ] Boundary check passes; the default test run reaches no outside address
- [ ] No key, address of a hosted service, or real user text in the repository, a fixture, a
      log or the task's report
- [ ] Every value of §4.11 the task's code uses is recorded in `DECISIONS.md`

New or changed AI task:

- [ ] Its limits, endings and output check are tested against the stand-in
- [ ] It matches the autonomy and approvals in `PRD.md`

Prompt, model, schema, tool description or limit change:

- [ ] A live run approved by the human: model name, passed and failed counts, cost, zero
      skipped; pass marks recorded before it

New tool:

- [ ] Refusals and, when it changes anything, confirmation tested three ways (§6)

Connection, personal-data or guard change:

- [ ] The requests received by the stand-in were inspected by the test, not only the screen
- [ ] PC archetypes: `--self-check` with §5's additions passes on the developer's OS
