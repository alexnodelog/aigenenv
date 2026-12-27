# rules/module-ai-local.md

An app that runs open-weight models on the user's own PC and serves them, on 127.0.0.1
only, to other programs on the same PC: a document search app, a coding agent, anything
that speaks an OpenAI-compatible HTTP API.

`GLOBAL_RULES.md` → `rules/<archetype>.md` and this file → `CLAUDE.md` → current task. The
archetype rule says how the app is built; this file says how it registers, starts, serves
and switches models. Where both speak, the stricter applies. This file holds only what
`GLOBAL_RULES.md` and the archetype rule do not already say. **Default** = use it;
**Alternative** = allowed with an ADR; **Prohibited** = never chosen or proposed by the
agent on its own; adopted only by an ADR the human approved (`GLOBAL_RULES.md` §12).
The §1 Prohibited column covers technology choices only; every other prohibition sits with
the rule it belongs to.

Always copied together with `rules/module-model-fetch.md`: one app, one installer. That file
covers first setup, choosing, downloading, verifying and importing a model; this one covers
everything after a verified file is on the PC, and the screens for it.

Not this module: a program that *calls* a model server, whichever server it is. This module
does not know who its callers are; it promises them only §4.3.

---

## 1. Stack

**Applies to** a project whose shipped product serves a model to other programs on the same
PC.

| Archetype | Applies | Why |
|---|---|---|
| `pc-app-python` | Yes, every section | One user, one PC, a window the user can close |
| `pc-app-electron` | Not yet | The first project that needs it decides by ADR |
| `web-static`, `web-python`, `web-ts`, `web-api`, `mobile`, `agent-plugin` | No | Nothing here runs on the user's own PC as an app |

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Model runtime | llama.cpp `llama-server`, official release for the declared OS, CPU build, bundled in the installer, one process per model | The official Vulkan or CUDA build of the same release | Ollama, LM Studio or another resident service; vLLM; `llama-server` router mode (started without a model); a runtime the app downloads or updates by itself |
| Serving address | `127.0.0.1`, one fixed port per role | — | Any other address, `0.0.0.0` included; a Unix socket; a new port at every launch |
| Authentication | One key per installation, in a key file (§4.3) | — | No key; a key in the settings file, the database, an environment variable, or a command line |
| Model files | GGUF, registered by §4.1 | — | Pickle-based weights (`.bin`, `.pt`, `.pth`, `.pkl`, `.ckpt`); a model name or path fixed in code |
| GGUF header reader | Project-owned, reads the header only | The `gguf` package | Loading a file in the runtime in order to inspect it |
| Lifetime | Runs while the app runs, stops with it | — | A Windows service, scheduled task, autostart entry, or a server left running after the app closes |
| HTTP client for health checks and the comparison screen | `http.client`, in one adapter | — | An SDK of a hosted service |
| User interface | The archetype's window | — | A command-line interface; `llama-server`'s built-in web page |

---

## 2. Prerequisites

| Item | Scope |
|---|---|
| `llama-server` release archive | One official llama.cpp release per declared OS. `DECISIONS.md` records its version, the archive's SHA-256, the SHA-256 of every file taken from it, and the date and result of the advisory check (§5.2) |
| GGUF files for `tests/model/` | Outside the repository; the human provides them and sets their paths in environment variables |

---

## 3. Layout

Additions to the archetype layout:

```
<repo>/
├── runtime/                      gitignored; filled by the build from the recorded release (§5.2)
├── src/<app>/
│   ├── domain/
│   │   └── roles.py              roles, model states, allowed transitions
│   ├── application/
│   │   ├── ports.py              + ModelServer, ModelRegistry, EndpointFile, LLMProvider,
│   │   │                           ClientConfig, MemoryProbe
│   │   ├── serving.py            start, stop, adopt, roll back, memory decision
│   │   └── problems.py           every failure → cause, what to do, which button (§4.7)
│   └── adapters/
│       ├── server_llama.py       ModelServer: the only module that starts llama-server
│       ├── llm_loopback.py       LLMProvider and health checks; may import http.client
│       ├── gguf_header.py        header reader (§4.1)
│       ├── endpoint_file.py      endpoint.json and the key file (§4.3)
│       ├── opencode_config.py    ClientConfig (§4.5)
│       └── netguard.py           the runtime network guard (§4.8)
└── tests/
    └── model/                    tests that need a real model file
```

| Port | Behind it | Job |
|---|---|---|
| `ModelServer` | `llama-server` | Start one model on one port, report ready, stop |
| `ModelRegistry` | SQLite | Registered models, their state and their history |
| `EndpointFile` | Files in the shared folder of §4.3 | Publish addresses, create and replace the key |
| `LLMProvider` | The app's own servers | Generate an answer, streamed, cancellable |
| `ClientConfig` | OpenCode's configuration file | Add, refresh and remove the app's own entry |
| `MemoryProbe` | `psutil` | Free and total memory |

- `tests/test_boundaries.py` works folder by folder. Under the folder of the download process
  (`rules/module-model-fetch.md` §3) the Hub client is allowed. Everywhere else under `src/`
  it fails on `socket`, `_socket`, `urllib.request`, `http.client`, `requests`, `httpx`,
  `httpx2`, `aiohttp`, `huggingface_hub` and `PySide6.QtNetwork`, except `socket` in
  `adapters/netguard.py` and `http.client` in `adapters/llm_loopback.py`. It also fails on
  any import of the download folder from outside it.
- `*.gguf`, `runtime/` and the bundle output folder are in `.gitignore`.

---

## 4. Runtime

Every rule below that a program can check has a test in §6, listed under the same number.

### 4.1 Registering a model

- A model is served only from the registry. A row holds: role (`answer`, `coding`,
  `embedding`, `reranker`), state (`active`, `candidate`, `previous`), display name, file
  path, size, modification time, SHA-256, publisher, repository, commit, licence identifier,
  quantisation, maximum context, embedding dimension and pooling type (embedding models),
  tool-calling support, the SHA-256 of each verified chat template, how the file arrived
  (download, bundle, file added), and when.
- Registering checks, in this order, and refuses on the first failure:
  1. The file's SHA-256 is in the app's catalog and its entry is not withdrawn
     (`rules/module-model-fetch.md` §4.1). A hash from a bundle, from the user, or computed
     by the app is never accepted in place of it.
  2. The licence fits the use chosen at first setup. For work use a non-commercial licence
     is refused; work for a public institution counts as commercial use.
  3. The header reader finds no key twice, no key containing a NUL byte, and no key it
     cannot read to the end.
  4. Every header key that starts with `tokenizer.chat_template` is equal to the publisher's
     original template, after line endings are made the same. The original travels with the
     catalog entry, with its own SHA-256. A template that has no recorded original
     is a failure. This holds for every role: `llama-server` applies a reranker's template
     named `rerank` straight from the file, and no option replaces it.
- **Add a file.** A GGUF file already on the PC is registered only when its SHA-256 is in the
  app's catalog. Otherwise it is refused, and the message says to use Download instead: the
  app cannot tell where an unknown file came from, and a hash the user types proves nothing.
- A row, once written, is never edited except for its state. Every registration, adoption,
  rollback, removal, re-verification and runtime update adds a line to an append-only history
  table: what, when, from which version to which. The Installed models screen exports the
  registry, the history, and the runtime's version and SHA-256 as one component list.

### 4.2 Starting the server

- One `llama-server` process per active model. Models are never swapped inside a running
  server.
- Before a start, the app compares size and modification time with the registry and rehashes
  the model file when either differs; and it checks every file of the bundled runtime
  against the hashes recorded at build time. A mismatch stops the start (§4.6).
- The argument list is built by `server_llama.py` from a closed list. An option that is not
  in the list MUST NOT be passed, whatever a setting or a caller says.

  | Always passed | Why |
  |---|---|
  | `--model <path>` | Without it the server starts in router mode, which upstream excludes from its security policy |
  | `--host 127.0.0.1`, `--port <the role's port>` | The only address |
  | `--api-key-file <key file>` | A key on the command line shows in the process list |
  | `--alias <name>` | Otherwise the API reports the file path as the model name |
  | `--offline` | The runtime's own download path stays closed |
  | `--no-ui`, `--no-slots` | No built-in page, no endpoint that shows other callers' prompts |
  | `--cors-origins localhost` | The default reflects any website's origin |
  | `--jinja --chat-template-file <verified template>` for `answer` and `coding` | The template that runs is the verified one, whatever the file contains |
  | `--embedding --pooling <the catalog's value>` for `embedding`; `--reranking` for `reranker` | The role. Without a pooling type the server answers 400 on `/v1/embeddings` for a file that does not name one |
  | Context size, thread count, parallel requests, `--cache-ram` | From `DECISIONS.md` |

  | Passed only while the person has it switched on | Why |
  |---|---|
  | `--slot-save-path <the folder prompt-state>` for `answer` | A long document is not read again after a restart (§4.3) |

  | Never passed | Why |
  |---|---|
  | `-hf`, `--hf-repo`, `--model-url`, `--mmproj-url` and every other download option | §1 |
  | `--mmproj` | With an image model loaded, a request can make the server fetch a web address |
  | `--tools`, `--agent`, `--mcp-servers-config`, `--mcp-servers-json`, `--ui-mcp-proxy` | They give the model a shell, files, or other programs |
  | `--models-dir`, `--models-preset`, `--service-sock` | Router mode; the socket ignores the key |
  | `--rpc`, `--media-path`, `--props` | A second listener, local files, changing settings over HTTP |
  | `--log-prompts-dir`, `--cache-disk` | They write the user's text to disk, where no app can delete one document's part |
  | `--sleep-idle-seconds` | It had a memory-safety flaw; stop and start the process instead |

- The server's environment is built from an empty one plus the few variables the OS needs to
  start a program. `LLAMA_*`, `HF_*` and proxy variables MUST NOT reach it: `llama-server`
  reads an environment variable for almost every option above.
- Ready means all of: the process the app started is alive, `/health` answers 200,
  `/v1/models` with the key lists the alias, and `/v1/models` without the key answers 401.
  `/health` alone proves nothing: it needs no key, and when the port is taken the other
  program answers it while the new server is still exiting.
  Anything else after the load timeout is a failed start.
- Closing the app while a server runs first tells the user that other programs will lose the
  model until the app is opened again.
- No server outlives the app. It is stopped when the app closes, and it also ends when the
  app crashes or is killed; on Windows the app puts each server in a job object that kills
  its processes when the last handle closes. A start fails before the server is counted as
  running if that cannot be set up.
- The app runs once per user session. A second launch, or a double-clicked bundle, hands its
  request to the running app and exits. The hand-over opens no socket.
- When a server exits by itself, the app starts it again at most the recorded number of
  times, then shows the problem (§4.7).
- Server output goes to the app's rotating log at the server's normal verbosity. Prompts,
  answers and the key never appear in it.

### 4.3 Connection contract

The paragraph below is the whole agreement between an app that serves a model and an app that
calls one. The rule for calling apps carries the same text. Change both or neither.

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

The next paragraph is the same in skill `rag-techniques` §10. Change both or neither.

> **Saved document state**, off until the person switches it on in the model app. The folder `prompt-state` beside
> `endpoint.json` exists only while it is on, and that tells a calling app that it may be used. The app calls
> `POST /slots/<n>?action=save` or `restore` on the `answer` server, with `{"filename": "<random ID>.bin"}`, and
> sends `"id_slot": <n>` with the question. A file holds the document's text in another form. The calling app deletes
> its file when the document is removed or changed, or its permission or sending scope changes. The model app
> deletes every file when the person switches it off, and when the answer model or the runtime changes. A state that
> cannot be restored is not an error: the document is read again.

- The switch is off after installation. Beside it the screen says what it is for (a long document that
  was read once is not read again, also after a restart) and that the contents of documents stay on this PC's disk while it is on, and shows how much space the files take, with a button that deletes them. The folder is open to
  the current user only; above the recorded size the oldest files go first.
- One provider per user. If `endpoint.json` names another app and one of its servers answers,
  this app changes nothing and says which app is serving.
- When the app closes it sets every status to `stopped`; a crash leaves `running` behind,
  which is why a caller trusts the connection, not the status.

### 4.4 Ports and key

- Ports are chosen once, at first setup, from the range in `DECISIONS.md`: the first free one
  per role, one trial port for a candidate, and one for a previous embedding model. They are
  then stored and reused at every launch.
- A stored port that is taken is a problem with a button (§4.7), never a silent change. When
  the user presses it, the app picks another port, stores it, rewrites `endpoint.json` and
  every connection it manages (§4.5).
- The key is made at first setup with `secrets.token_urlsafe(32)`. It changes only when the
  user presses Reissue key. The app then replaces the key file, restarts the servers, and
  refreshes the connections it manages, as one action; if any step fails, the old key is
  put back and still works.
- The key file is created with its final permissions, not tightened afterwards. An account
  used to isolate a coding agent's commands cannot read it.

### 4.5 Connection information and OpenCode

- The Connection information screen opens at any time, with or without a download under way.
  For each served role it shows the address, the model name and the key, each with a Copy
  button, and says that the reranker is not an OpenAI-standard endpoint.
- The key is masked until the user presses Show. The clipboard is cleared after the time in
  `DECISIONS.md`, only if it still holds the key.
- **Connect to OpenCode** is one button, shown when OpenCode's configuration folder exists:
  - Before the first write the app shows the file and the exact entry it will add, and
    writes only after the user agrees.
  - It keeps a dated backup, adds or replaces only the provider entry with its own fixed
    identifier, and replaces the file atomically. Every byte outside that entry, comments
    included, stays as it was. A file it cannot parse is left alone, and the entry is shown
    for the user to paste.
  - The key is written as OpenCode's file reference, `{file:<path of the key file>}`, never as
    text. Reissuing the key therefore changes nothing in that file; OpenCode has to be
    restarted, and the app says so.
  - The configuration format is checked against OpenCode's current documentation when this
    is built, and the version it was tested with is recorded in `DECISIONS.md`.
- The screen tells the user, next to the button, how to switch off OpenCode's own network
  features (update check, sharing, model list download, web search), as text ready to copy,
  with the setting names confirmed for the recorded version, and that OpenCode belongs inside its isolation. The
  app does not change those settings: they are not its own entry. A local model that reads a
  malicious text can write a malicious command; isolation is what stops the command.

### 4.6 Models over time

- **Start-up.** With at least one active model, the app starts it and shows the status; no
  download or setup screen appears. Without one, it opens first setup.
- **Installed models** lists role, name, size and state, and is where the user switches, rolls
  back, removes and adds a file. An active model cannot be removed.
- **Trying a candidate.** A candidate runs on the trial port and is published under
  `candidate`. The active model, its port and its entry do not change. The comparison screen
  sends the user's own question to both and shows the two answers side by side as plain text
  (`Qt.TextFormat.PlainText`). It covers `answer` and `coding`. Comparing search results
  belongs to the app that has the documents, which reads the `candidate` entry.
- **Adopting** happens only when the user presses Adopt. The candidate is started on the active
  port; only when it is ready does the registry change, in one transaction: candidate →
  active, active → previous. If it is not ready in time, the former model is started again
  and stays active.
- **Rolling back** is the same action with the previous model. The previous model's file is
  kept until the user removes it.
- A model the user chose outranks the recommendation. A changed recommendation is announced
  after an app update and applied only when the user presses the button. Return to the
  recommended model is always offered.
- Adopting an embedding model tells the user first that apps using it will rebuild their
  index, moves the old one to its own port, publishes it under `previous`, and offers to end it.
- **Memory.** Before starting a second model, the app compares its estimated need with free
  memory and the reserve in `DECISIONS.md`. When both do not fit, it pauses the active model
  by itself, publishes `paused`, and resumes it when the trial ends, however the trial ends.
  It tells the user; it does not ask.
- **Re-verification.** Every active and previous model file is rehashed on a worker when the
  interval in `DECISIONS.md` has passed. On a mismatch, here or in §4.2: the server is
  stopped, the file is set aside, the previous model is offered, and the app offers to restore
  the original from the backup bundle or by downloading it again.
- **Backup bundle.** The user can save a registered model as a bundle
  (`rules/module-model-fetch.md` §4.8) to a folder of their choice; the app records where.

### 4.7 Problems

- Every failure the user can meet has an entry in `application/problems.py`: what did not
  work, what to do about it, and at least one button that does it or tries again. An error
  code alone, a traceback, or a message with no next step is a defect.
- At least these have an entry: model site unreachable, not enough memory (with the amount
  present and the amount needed), not enough disk space (the same), damaged or altered file,
  template mismatch, app older than the model bundle,
  model withdrawn, licence not allowed for work use, port taken, server failed to start,
  server stopped, runtime file altered, key file unreadable, OpenCode configuration
  unreadable, another app already serving.
- The home screen shows an unresolved problem above everything else.
- The wording of each message is recorded in `DECISIONS.md`.

### 4.8 No network

- The app's own processes run under the network guard of `rules/module-model-fetch.md` §3:
  installed by the first statements of the entry script, before any other import. It refuses
  every connection, bind and name lookup that is not loopback, and every loopback endpoint
  except the ports of the servers this app started. The download process is the one
  exception and has its own guard (`rules/module-model-fetch.md` §4.6).
- `llama-server` is native code: the guard does not see it. What keeps it local is the closed
  option list, the empty environment and `--offline` (§4.2). `README.md` says so, and says
  that a flaw in the runtime is stopped only by a PC with no network.
- The app sends nothing about its use anywhere. Checking for an app update is not done by
  the app.

### 4.9 Settings recorded in `DECISIONS.md`

No code path uses a value that is not recorded, and a release is not proposed while any is
missing.

| Setting | Applies to |
|---|---|
| Port range | §4.4 |
| Load timeout, request timeout, restart limit | §4.2 |
| Context size, threads, parallel requests, RAM cache, per role | §4.2 |
| Memory reserve | §4.6 |
| Re-verification interval | §4.6 |
| Largest size of saved document states | §4.3 |
| Clipboard clearing time | §4.5 |
| OpenCode version tested | §4.5 |
| Message wording | §4.7 |
| Runtime version, hashes, advisory check | §2, §5.2 |

---

## 5. Build and package

### 5.1 One package

- One installer, one app, one window. Downloading and serving are two processes of the same
  program (`rules/module-model-fetch.md` §4.6), never two products.
- Model files are never in the installer.
- The installer carries the licence text of llama.cpp and of every third-party part in its
  release archive, and the app shows them. Installed models shows each model's own licence
  text, kept from the download or the bundle.

### 5.2 Runtime binary

- The build fetches the release recorded in `DECISIONS.md`, checks the archive's SHA-256,
  copies the files `llama-server` needs into `runtime/`, and writes their hashes into a list
  that ships with the app.
- The dependency scan reads lockfiles and does not see this binary. Before every release, and
  before every change of version, the human or the agent checks llama.cpp's published
  security advisories and a public vulnerability database for the recorded version, and
  records the date and result. A release with a known, fixed vulnerability in a part this app
  uses MUST NOT ship.
- Updating the runtime is a dependency change, in this order: new version and hashes in
  `DECISIONS.md` → build → self-check → `tests/model/` run by the human → release. The option
  list of §4.2 is compared with the new version's documentation: an option that was renamed,
  or a new one that is on by default and opens a file, a socket or a shell, is dealt with
  before the update is accepted.

### 5.3 Self-check

Additions to the archetype's `--self-check`, in its temp directory, with no model file:

- Every file of `runtime/` matches its recorded hash, and `llama-server --version` prints the
  recorded version. The licence texts of §5.1 are there.
- The network guard refuses a connection to `192.0.2.1`.
- The endpoint folder is redirected into the temp directory; the key file is written there and
  its permissions are read back.
- A stand-in child put in the same job object as a server ends when its parent is killed.
- The download process starts, answers over its pipe, and exits
  (`rules/module-model-fetch.md` §5).

### 5.4 README

States the supported OS; that the app serves models only to programs on the same PC; that any
program running as the same user can read the key; what §4.8 says about native code; and what
stops working in other programs when the app is closed.

---

## 6. Testing

pytest runs with `--disable-socket`. Tests of `llm_loopback.py` and `server_llama.py` that need
a listener use a small stand-in server and add `--allow-hosts=127.0.0.1`. Tests that need a
real model are under `tests/model/`, marked `model`, excluded from the default run and CI,
and run by the human before a release and after a change of model or runtime; run explicitly,
a missing model file is a failure, never a skip.

| Rule | Test |
|---|---|
| §4.1 trust | A file whose hash is not in the catalog is refused, also when a bundle's manifest or the computed hash agrees with it; so is one whose entry is withdrawn |
| §4.1 licence | With work use, a non-commercial entry is refused from every way in: download, bundle, file added |
| §4.1 header | Made-up GGUF files with a repeated key, a key containing NUL, and a cut-off header are each refused |
| §4.1 template | For every role, a changed template and an added second template are each refused; so is a reranker with a changed `rerank` template, and one with the recorded text passes; a template that differs only in line endings passes |
| §4.1 history | Each kind of event listed in §4.1 adds one line, and no code path updates or deletes a line |
| §4.2 options | For every role, the full argument list equals the expected one. A setting that tries to add an option has no effect |
| §4.2 environment | With `LLAMA_ARG_TOOLS`, `LLAMA_ARG_HOST`, `HF_TOKEN` and `HTTPS_PROXY` set in the app, the child receives none of them |
| §4.2 files | A changed runtime file stops the start; a model with a new modification time is rehashed, and refused when its hash changed |
| §4.2 ready | A stand-in that answers `/health` but accepts no key, one that accepts any key, and one with another alias are each not ready |
| §4.2 lifetime | Closing with a server running shows the notice. Killing the app's process ends the server; closing the app ends it; a second launch starts no second server and its request reaches the first |
| §4.2 paths | On Windows, a model, a template and a key file under a folder with a Korean name load |
| §4.2 log | After a request containing a marker string, neither the marker nor the key is in any file the app writes |
| §4.3 contract | `endpoint.json` matches its schema in each state. A reader that opens it in a loop during rewrites never sees a broken file |
| §4.3 permissions | On Windows the access list of both files names no principal but the user, SYSTEM and Administrators; elsewhere the mode is 0600 |
| §4.3 saved state | After installation neither the folder nor the option exists. Switching off, another answer model and another runtime each leave no file. Above the size the oldest goes. On Windows and elsewhere the folder has the permissions of `api-key` |
| §4.4 ports | Ports are the same after a restart. A taken port changes nothing until the button is pressed, and then every place that holds it agrees |
| §4.4 key | After Reissue, the old key gets 401, the new one works, and a caller that follows §4.3 reconnects without user action. A failure at each step leaves the old key working |
| §4.5 screen | The key is masked at first; the clipboard is cleared after the time, and not when it holds something else |
| §4.5 OpenCode | A file with comments and other providers is byte-for-byte the same outside the entry; a backup exists; an unparseable file is untouched; the key text is nowhere in the file; refusing writes nothing |
| §4.6 start-up | With an active model no setup or download screen is created; without one, first setup opens |
| §4.6 candidate | During a trial the active entry, port and answers are unchanged; nothing but Adopt changes them |
| §4.6 adopt | A candidate that does not become ready leaves the former model active and serving; rollback restores the earlier hash |
| §4.6 recommendation | After an update with a different table, the active model is unchanged until the button is pressed |
| §4.6 embedding | After adoption the old embedding model still answers under `previous` until ended |
| §4.6 memory | With a fake probe, too little memory pauses the active model and resumes it after adopt, cancel and a crash of the candidate; enough memory pauses nothing |
| §4.6 re-verification | A model file changed on disk stops its server, is set aside, and restore from a backup bundle brings the original hash back |
| §4.7 problems | Every member of the problem list has a cause, an action and a button; the UI test triggers each listed case and finds all three on screen |
| §4.8 guard | An outside address, a name lookup, and a loopback port the app did not open are refused in the app's process |
| §4.2 real server (`tests/model/`) | Each role answers in the documented form; `coding` returns a tool call for a request that needs one; a file whose built-in template carries a marker does not show it in the rendered prompt |

---

## 7. Where agents go wrong

1. Using Ollama, or `llama-server -hf`, because a model "just works" there.
2. Starting `llama-server` once without `--model` and switching models through its router,
   because it saves a process.
3. Passing `--api-key` instead of `--api-key-file` when the file has a byte order mark or a
   Windows line ending and every request gets 401. Fix how the file is written.
4. Reading `/health` as proof that the right server is up.
5. Loading OpenCode's configuration as JSON and saving it again, which drops the user's
   comments.
6. Making the 401 after a reissue go away by keeping the old key valid as well.

---

## 8. Definition of Done — additions

Every task here:

- [ ] Boundary check passes, folder by folder (§3)
- [ ] Each rule the task implements has its §6 test, and that test was seen failing first
- [ ] Every value in §4.9 the task uses is recorded in `DECISIONS.md`
- [ ] Every new failure has an entry in `application/problems.py`

Change to §4.3's files or fields:

- [ ] The same change is proposed for the rule and the code of the apps that call the server;
      the schema number goes up when an old caller would misread the file

Runtime or model change:

- [ ] Advisory check recorded; `tests/model/` run by the human with zero skipped
