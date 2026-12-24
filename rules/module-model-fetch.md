# rules/module-model-fetch.md

The part of a local model app that gets an open-weight model onto the PC: first setup, the
recommendation for this PC and purpose, the download from the original developer, the
checks, and the bundle that carries a model to a PC that cannot reach the model site.

`GLOBAL_RULES.md` → `rules/<archetype>.md` and this file → `CLAUDE.md` → current task. The
archetype rule says how the app is built; this file says how it chooses, downloads, verifies
and packs model files. Where both speak, the stricter applies. This file holds only what
`GLOBAL_RULES.md` and the archetype rule do not already say. **Default** = use it;
**Alternative** = allowed with an ADR; **Prohibited** = never chosen or proposed by the agent
on its own; adopted only by an ADR the human approved (`GLOBAL_RULES.md` §12).
The §1 Prohibited column covers technology choices only; every other prohibition sits with
the rule it belongs to.

Always copied together with `rules/module-ai-local.md`: one app, one installer. That file
covers registering, running and serving a model, and the rule for every error message (its
§4.7).

Not this module: running a model, indexing documents, or calling a model server.

---

## 1. Stack

**Applies to** a project whose shipped product downloads model files.

| Archetype | Applies | Why |
|---|---|---|
| `pc-app-python` | Yes, every section | Runs on the user's PC; no server, no account |
| `pc-app-electron` | Not yet | No Hub client has been chosen for Node; the first project that needs one decides it by ADR |
| `web-static`, `web-python`, `web-ts`, `web-api` | No | A hosted downloader would hold the files and the token on a server |
| `mobile`, `agent-plugin` | No | Not a place to fetch multi-gigabyte files |

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Hub client | `huggingface_hub`, exact version, its native transfer library (`hf-xet`) switched off (§4.6) | An HTTP client calling the Hub API directly, in one adapter | `hf-xet` or any transfer in native code, which the network guard cannot see; `git clone` / `git lfs`; a runtime's built-in download (`llama-server -hf`, `Llama.from_pretrained`, `ollama pull`); browser automation; a mirror |
| Download scope | One file at a time from the catalog's file list, at a pinned commit | — | `snapshot_download` of a whole repository; wildcard patterns; a branch name without a recorded commit |
| Model file formats | GGUF; ONNX for `ocr` and `layout` models only | safetensors, for a target runtime that reads it | Pickle-based weights (`.bin`, `.pt`, `.pth`, `.pkl`, `.ckpt`); any file that runs code on load, a custom-operator library included; `trust_remote_code` |
| Hashing | `hashlib.sha256`, streamed in fixed-size blocks | — | A hash of a partial file; MD5 or SHA-1 as the integrity check |
| Signature check | None; the manifest records "not provided" | OpenSSF model-signing (Sigstore) where the publisher signs | Treating a missing signature as a pass in the UI |
| Catalog | `catalog/models.yaml`, validated against a schema at build and at load, shipped inside the app | — | Model names, repositories or hashes in code; a catalog fetched at run time |
| Manifest | JSON with a JSON Schema in the repository | CycloneDX ML-BOM export beside it | A manifest format without a schema |
| Hardware probe | `psutil`; `pynvml` when importable | — | Parsing `nvidia-smi` output; any probe that needs administrator rights |
| User interface | The archetype's window | — | A command-line interface; a local web page |

---

## 2. Prerequisites

| Item | Scope |
|---|---|
| Network access to the Hub | Only while a download runs, only to the hosts in `DECISIONS.md` |
| Hub token | Only for gated repositories. The human accepts the licence in a browser and gives the token to the app, which keeps it in the OS keyring. Recommended entries MUST NOT need one |
| Catalog entries | Written by the human from each developer's official page (§4.1) |

---

## 3. Layout

Additions to the archetype layout:

```
<repo>/
├── catalog/
│   ├── models.yaml            human-maintained entries (§4.1)
│   ├── models.schema.json
│   └── templates/             the developers' original chat templates
├── schemas/
│   └── manifest.schema.json
├── src/<app>/
│   ├── domain/
│   │   ├── sizing.py          memory estimate, pure functions
│   │   └── transfer_code.py   code ↔ use, purpose, hardware (§4.8)
│   ├── application/
│   │   ├── ports.py           + HubClient, HardwareProbe, Hasher, BundleStore, FetchProcess
│   │   ├── recommend.py       use and purpose filter, fit, ranking
│   │   └── importing.py       bundle → checks → registration
│   ├── adapters/
│   │   ├── hardware.py        HardwareProbe
│   │   ├── bundle_fs.py       BundleStore
│   │   ├── fetch_process.py   FetchProcess: starts the download process, reads its pipe
│   │   └── netguard.py        both guards: loopback-only, and allow-list (§4.6)
│   └── fetcher/               the download process; nothing outside this folder imports it
│       ├── main.py            download → verify → record, one file at a time
│       └── hub_hf.py          HubClient: the only module importing huggingface_hub
└── tests/
    └── fixtures/              fake catalog, fake Hub responses, small fake model files
```

| Port | Behind it | Job |
|---|---|---|
| `HubClient` | `huggingface_hub` | Resolve a revision to a commit; read a file's size and LFS SHA-256; download one file to a given temporary path |
| `HardwareProbe` | `psutil`, `pynvml` | Report GPU, VRAM, RAM, CPU cores, free disk |
| `Hasher` | `hashlib` | Stream a file and return its SHA-256 |
| `BundleStore` | File system | Write and read a bundle file (§4.8) |
| `FetchProcess` | The app's own executable | Start, watch, cancel the download process |

- `tests/test_boundaries.py` works folder by folder: `huggingface_hub` may be imported in
  `fetcher/hub_hf.py` only, the HTTP library it uses in the same file only (to set the client
  of §4.6), `socket` in `adapters/netguard.py` only, and every other network library
  nowhere, except as `rules/module-ai-local.md` §3 allows. Importing `fetcher/` from outside
  it fails.
- `*.gguf`, `*.onnx`, `*.safetensors` and the bundle output folder are in `.gitignore`. No
  model file is committed; fixtures use small made-up files with known hashes.

---

## 4. Runtime

Every rule below that a program can check has a test in §6, listed under the same number.

### 4.1 Catalog

- Every entry is written by the human. An entry holds: `id`, display name, purpose tags
  (`coding-agent`, `qa`, `translation`, `embedding`, `reranker`, `ocr`, `layout`), standing
  (`advanced`; `recommended`, with the uses and hardware classes it is recommended for;
  `retired`; or `withdrawn`, with the reason in plain words),
  publisher organisation, repository, commit, file list (name, size,
  SHA-256; an ONNX model's external data files are listed too), parameter count,
  quantisation, maximum context, embedding dimension and pooling type, tool-calling support, languages,
  release date, licence identifier, whether the licence allows commercial use, the
  file, source and SHA-256 of the original of every chat template in the GGUF, the URL of the
  official page the values were copied from, and the date they were checked.
- **Purpose and role.** `coding-agent` is served as role `coding`, `qa` and `translation` as
  `answer`, `embedding` and `reranker` under their own names; `ocr` and `layout` are not served.
- **Fields that do not apply.** The schema lists the fields each purpose needs: tool calling for
  `answer` and `coding` only, dimension and pooling type for `embedding` only, no template for
  `ocr` and `layout`. A field that does not apply is written `none`, never left out. A GGUF
  without a chat template is recorded as having none.
- **Publisher.** The organisation in an entry is the one that made the model. A re-uploader or
  a third-party quantiser is not accepted, however well known. The set of organisations in
  the catalog is the publisher allow-list; a repository outside it is refused.
- **Published hash.** The SHA-256 is the one the Hub shows on the file's own page in the
  developer's repository, or the one on the developer's site when it publishes one. It is
  copied by the human when the entry is written, so that a file replaced later no longer
  matches.
- **Template.** The original template is copied from the developer's own unconverted model
  repository, not taken out of the GGUF. One case differs: a reranker's GGUF can hold a
  template named `rerank` that llama.cpp's conversion script adds and the developer's
  repository does not have. Its original is the text in that script, with the llama.cpp
  commit it was copied from as the source. An entry whose GGUF template differs from it does
  not enter the catalog.
- **Licence.** For every entry still offered, read again on the developer's page each
  time the catalog changes for a release; the date goes into the entry. A licence database or
  a third-party page is not enough.
- **Trial.** Before a release adds a `recommended` entry, its trial set in `tests/model/` has
  been run on a PC or virtual machine with no network. The agent writes the set when the app
  is built: normal questions for the role, instructions hidden in a document, and random and
  odd inputs meant to set off a hidden trigger, each with the condition that fails it. The
  human starts it with one command and reads a report that names, in plain words, what
  failed and why; nobody has to invent a question or judge a raw answer. Any failure keeps
  the entry out. The result is recorded with the entry. People who install the app run no
  trial (§4.3).
- The agent MUST NOT write or change a repository, an organisation, a commit, a SHA-256, a
  licence or a template in the catalog. It may add an empty entry for the human to fill.
- An entry missing any value its purpose needs fails the build.
- **Entries are never deleted.** A model that is no longer offered becomes `retired`: it is in
  no list and is not downloaded, but a file already on the PC, in a bundle or in a backup is
  still accepted. A model with a security or licence problem becomes `withdrawn`: it is
  refused from every way in, and one already registered is stopped, with the reason, and a
  replacement offered. When a developer replaces a file, the new file is a new entry and the
  old one is `retired`. The build compares the catalog with the last release's and fails when
  an entry is gone or its SHA-256 changed.
- The catalog carries a number that goes up by one at each release that changes it.
- The catalog changes only with an app release. No model name appears in a rule, a document
  of the stack, or code.

### 4.2 Recommendation

- The catalog marks at most one `recommended` entry for each combination of role, use and
  hardware class. The human ranks candidates by these criteria, on public benchmarks and, for
  the document search roles, on the search app's own evaluation results when there are any:

  | Role | Must have | Then, in order |
  |---|---|---|
  | Every role | Published by its developer; licence fits the use; fits the PC's memory with the margin | — |
  | Coding | Tool calling | Coding ability → long context → recent → understands instructions in Korean |
  | Answers for document search | Korean | Answers from the given text → long context → recent |
  | Embedding, reranker | Korean, or multilingual including it | Search quality → maximum context → size |

- Required memory = weight file size + KV cache estimate for the chosen context length +
  the margin in `DECISIONS.md`. The formula lives in `domain/sizing.py` only.
- The app shows one recommendation per role. Everything else is behind Advanced, with name,
  publisher, size, required memory, margin left, tool-calling support and licence. An entry
  that does not fit in memory is marked there and needs a confirmation.
- For work use, entries whose licence forbids commercial use are absent from both lists, not
  greyed out. Work for a public institution counts as commercial. For personal use they are
  shown, marked.
- A download count MAY be shown in Advanced as "downloads in the last 30 days, for
  reference". It is read only during a download the user started, and never sorts,
  filters or recommends: automatic requests are counted too.
- A failed hardware probe is reported and the user may enter memory by hand; it never stops
  the app.

### 4.3 First setup

- Opens only when no model is registered. It asks two things: the use (work or personal) and
  the purpose (document search, coding agent, or both). Hardware is read by the app.
- Before downloading it shows, per file: what it is, its size, why it is needed, its licence,
  and the total against free disk space. One approval covers the list.
- After approval the app downloads, verifies, registers and starts the models with no further
  question, runs one function check per role (an answer arrives, a vector has the right
  dimension, a ranking has the right length), and opens Connection information. It runs no
  evaluation and asks for none.
- Changing the use from personal to work later re-checks every registered model; one whose
  licence no longer fits is stopped and a replacement offered.

### 4.4 Download

- Before the first byte, the app asks the Hub for the entry's commit and each file's size and
  LFS SHA-256, and compares them with the catalog. A difference stops the entry before
  downloading.
- Each file is written under a temporary name and renamed only after §4.5 passes. Interrupted
  downloads resume; a resumed file is still hashed in full.
- Before each file, free disk space is checked against file size plus the reserve in
  `DECISIONS.md`.
- Only files listed in the entry are downloaded, plus the repository's licence file.
- Progress shows bytes done, bytes left, and a Cancel button. Cancel keeps the partial file
  for a resume; the user can delete it.

### 4.5 Verification

- A file passes only when three values are equal: the catalog's SHA-256, the Hub's LFS
  SHA-256, and the SHA-256 the app computed.
- On any difference the temporary file is deleted, the entry is marked failed, and no later
  file of that entry is downloaded. The user sees that the file is not the original and what
  to do; the three values are behind Details.
- The computed hash is never written to the catalog and never accepted in place of the
  catalog's.
- A passed file goes to registration, which checks header, template and licence
  (`rules/module-ai-local.md` §4.1). Passing here is not permission to run.
- An ONNX file is verified and stored like the rest and is not served.

### 4.6 The download process and the network

- Downloading runs in a separate process that exists only while a download the user started
  is running. Every other process of the app stays under the loopback-only guard.
- It is the app's own executable started with one fixed argument, not a `multiprocessing`
  child: the entry script looks at that argument in its first statements and installs the
  matching guard before any other import. No setting or environment variable selects the
  guard. The two processes talk over pipes.
- The allow-list guard refuses every connection and name lookup except the hosts in
  `DECISIONS.md` on port 443, and the proxy of the next point. A host is recorded by exact
  name, or as a suffix of a domain the Hub's operator owns. A shared delivery domain
  such as `*.cloudfront.net` or `*.amazonaws.com` MUST NOT be recorded.
- When the operating system or environment names a proxy, the guard also allows that one
  address, and the app says so before the download. The host list then holds at the request:
  the HTTP client the Hub library uses is created by this app and refuses, before sending,
  any request — each step of a redirect included — whose URL is not `https` to a recorded
  host. This check is on with or without a proxy.
- Certificates are checked against the operating system's store, so an institution's
  inspection certificate works when the institution installed it. Turning verification off
  is PROHIBITED, as an answer to a certificate error most of all.
- Before `huggingface_hub` is first imported, the process deletes every `HF_*` and
  `HUGGINGFACE_*` variable from its environment, then sets the ones that switch off
  `hf-xet`, telemetry and update checks. An inherited `HF_ENDPOINT` would move every request
  to another site.
- The token is read from the keyring at the moment of the call, passed to the download
  process over the pipe, used by `HubClient` only, and never logged, shown, or written to a
  manifest or settings file.

### 4.7 When the model site cannot be reached

This is the answer to an error, not a mode the user chooses.

- The app tells apart: no network, name not found, connection refused or cut off, certificate
  not trusted, refused by the site, and a host that is not on the list (the site moved a
  server: the message says to update the app).
- For each, one screen shows what did not work and what to do: try again, or get the model on
  another PC. For the second it shows the transfer code of §4.8 and the steps — on a PC with
  internet access, get the app's latest installer from its official release page and install
  it, open "Download for another PC", enter this code, carry two files by the way the
  institution allows, the model bundle and that installer, and double-click the bundle here.
  The page's address is shown as text. The text can be copied and printed.
- The app does not carry the file: it watches no folder or USB drive, and pairs with no other
  PC.

### 4.8 Bundle

- **Code.** The transfer code holds the use, the purpose and the hardware class of the PC that
  made it, nothing that identifies the PC or the user, and a check digit. A mistyped code is
  refused with a message. The code starts with its format number. An app reads every format
  an earlier release made; one it does not know gets the message to update this app. The code
  is short enough to copy by hand, in characters that are not mistaken for each other.
- **Making it.** The other PC's app decodes the code, recommends for *that* hardware and use,
  downloads and verifies as in §4.4–§4.5, writes one file, and shows its full path and name.
  The same screen says to carry the installer too, with the release page's address and the
  lowest app version that knows the model.
- **Contents.** One uncompressed ZIP file with its own extension, holding:

  ```
  manifest.json
  models/<file>
  licenses/<file>
  ```

  Never a program, an installer, a script, a runtime or a chat template. The installer
  travels beside the bundle, not in it.
- **Manifest.** `manifest.json` follows `schemas/manifest.schema.json`. Per file: role,
  repository, publisher, commit, name, size, SHA-256, the three values of §4.5 and their
  result, signature status, licence and whether it allows commercial use, the file, source and
  SHA-256 of every template, quantisation, maximum context, embedding dimension and pooling
  type, tool-calling support, download time. At the top: format
  number, app version, catalog number and SHA-256, use, purpose, hardware class. It holds no
  token, user name, PC name, or local path.
- The bundle is written under a temporary name and renamed when complete.

### 4.9 Import

- A bundle opens by double-click or by the Import button. Both run the same code.
- The bundle is outside input. Before anything is unpacked: entry names are checked against
  the fixed list above (no absolute path, no `..`, no link, no entry the manifest does not
  name), sizes against the manifest and free disk space, and the manifest against its schema.
  A format number this app does not know gets the answer of case 2, not "damaged file".
- Then each model file is hashed. One that differs from the manifest is damaged or altered and
  is refused. One that agrees is still not trusted: the manifest travels with the file, so
  whoever changes one can change the other. This app's catalog decides:
  1. **Its SHA-256 is in the catalog, and not `withdrawn`** → accepted. Every value used to
     register and start it is taken from the catalog, not from the bundle.
  2. **It is not in the catalog, and the manifest's catalog number is higher than this app's**
     → not registered. The screen says to run the installer that came with the bundle and
     then open the bundle again. The bundle is kept.
  3. **Anything else** — unknown with no newer catalog, or `withdrawn` → refused, each with its
     own message.
- The app never asks the user to compare, type or confirm a hash or a code made from one, and
  has no way to accept a model outside its catalog.
- An accepted file goes to registration (`rules/module-ai-local.md` §4.1) and is started. A
  failed import leaves nothing registered and no partial file.

### 4.10 Settings recorded in `DECISIONS.md`

| Setting | Applies to |
|---|---|
| Allowed hosts | Both checks of §4.6 |
| Memory margin; hardware classes | Recommendation (§4.2) |
| Disk reserve | Download, import (§4.4, §4.9) |
| Connect and read timeouts; retry count | `HubClient` (§4.4) |
| Hash block size | `Hasher` (§4.5) |
| Transfer code format; bundle extension and file name; address of the release page | §4.7–§4.9 |
| Message wording | §4.7 |

---

## 5. Build and package

- The installer registers the bundle extension for the current user, without administrator
  rights: on Windows, Inno Setup `[Registry]` entries under root `HKA`, subkey
  `Software\Classes`, removed on uninstall, with `ChangesAssociations=yes`. The registered
  command passes the path as one quoted argument.
- Installing a newer version over an older one keeps the model files, the registry, the
  settings, the ports and the key. All of them live in the user's data folder, not in the
  program folder.
- The app accepts exactly one path argument besides its fixed switches, resolves it, and
  refuses one that is not a file with the bundle extension.
- The build validates the catalog against its schema and fails on an incomplete entry.
- `--self-check` additions: the download process starts from the packaged program, reports
  which guard it has and that `hf-xet` is off, is refused a connection to `192.0.2.1`,
  answers over the pipe, and exits; a small made-up bundle is opened through the file
  argument and refused as unknown.

---

## 6. Testing

pytest runs with `--disable-socket`. Only `tests/live/`, marked `live`, reaches the network: it
adds `--allow-hosts` with the recorded hosts, is run by the human, and is excluded from the
default run and CI.

| Rule | Test |
|---|---|
| §4.1 catalog | For each purpose, an entry missing any one field it needs fails validation, and a complete one passes; a repository outside the allow-list, a file not in the entry, and a pickle-based name are refused before any download |
| §4.1 entries kept | Against the last release's catalog, the build fails on a deleted entry and on a changed SHA-256. A `retired` model is in no list, yet a bundle, an added file and a backup of it are accepted; a `withdrawn` one is refused from each, and stopped with its reason when already registered |
| §4.1 trial | A stand-in model that obeys a hidden instruction fails the set and is named in the report; the build refuses a `recommended` entry with no recorded pass |
| §4.2 recommendation | For each hardware class, use and purpose: exactly the expected entry per role, or a clear "none fits". Changing a download count changes nothing |
| §4.2 licence | With work use, no non-commercial entry is in either list; with personal use it is there and marked |
| §4.3 first setup | It does not open when a model is registered. After one approval, no further question appears before Connection information. A change to work use stops a non-commercial model |
| §4.4 download | Resumed files are hashed in full; a truncated one fails; the disk reserve stops a download; a commit or size that differs from the catalog stops before the first byte |
| §4.5 verification | Each of the three values wrong in turn: file deleted, entry failed, later files not fetched |
| §4.6 processes | No process other than the download process gets the allow-list guard, whatever the environment says; it is gone after success, failure and cancel |
| §4.6 network | A redirect to an unrecorded host is refused, with and without a proxy set; so are `http` and another port. With `HF_ENDPOINT` set to another site, requests still go to the recorded one |
| §4.6 native transfer | `hf_xet` is not loaded after a full fake download |
| §4.6 token | The test token is in no log, manifest, message, or file |
| §4.7 errors | Each listed cause leads to its own message, and each has Try again; the code shown decodes to this PC's values |
| §4.8 code | Every combination survives encode → decode; each single wrong character is refused. Codes saved from every earlier format still decode; an unknown format number gives the update message |
| §4.8 bundle | The manifest matches its schema and holds no user name, PC name or path; only the three listed kinds of entry are in the file. The finishing screen names both files to carry |
| §4.9 import | Known hash: registered with no question. Unknown hash with a higher catalog number, or an unknown format number: nothing registered, the update message, the bundle still there; the same bundle opens after the update. Unknown hash otherwise: refused. A model and manifest changed together, so that their hashes agree, are refused. An older app's bundle opens in a newer app. No screen of the import asks for a comparison. Bundles with `..`, an absolute path, an extra entry, a false size, a changed byte in a model, and a changed byte in the manifest are each refused with nothing left behind |
| §5 update | After a newer version is installed over an older one, the registered models start without a download, and the ports and the key are the same |
| §4.9 double-click | The path argument and the button reach the same result, with the app closed and with it running |
| Hub (`tests/live/`) | One small file from an allowed developer downloads and passes the three-value check, with the hosts of `DECISIONS.md` and no other |

---

## 7. Where agents go wrong

1. Filling in a missing SHA-256, commit or licence from memory, or from the computed hash,
   so that an entry becomes downloadable.
2. Switching to `snapshot_download`, `git lfs`, `llama-server -hf` or `ollama pull` when a
   single-file download fails.
3. Using the repository's `main` branch because resolving a commit failed.
4. Adding a host, widening a suffix, or turning `hf-xet` back on to make a download work or
   run faster, instead of asking the human.
5. Accepting a `.bin` file, or a quantiser's upload, because the developer publishes no GGUF.
   Then the model is not in the catalog.
6. Recommending for this PC when a transfer code from another PC was entered.
7. Adding "Import anyway", or trusting the manifest's hash, because a good model from a newer
   app was refused. The way in is the newer app.
8. Setting the `HF_*` switches after `huggingface_hub` was imported. It reads them once, at
   import.

---

## 8. Definition of Done — additions

- [ ] Boundary check passes, folder by folder (§3)
- [ ] Each rule the task implements has its §6 test, and that test was seen failing first
- [ ] Test suite passes with sockets blocked; only `tests/live/` allows the recorded hosts
- [ ] No token, user name, PC name or absolute path in any manifest, log line or test snapshot
- [ ] Every value in §4.10 the task uses is recorded in `DECISIONS.md`
- [ ] Catalog changes in the task's diff were made by the human, not the agent
