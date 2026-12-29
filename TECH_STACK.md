# TECH_STACK.md

**What this is.** The official technology selections for every project built in this
framework. `GLOBAL_RULES.md` decides *how* to build; this document decides *what to
build with*.

**Precedence.** This document is not loaded in project sessions; rules are written from
it, and what a project needs is copied into its rule files. An archetype or module rule
MAY narrow a choice made here. It MUST NOT widen one. Session precedence:
`GLOBAL_RULES.md` → `rules/<project>.md` → `CLAUDE.md` → current task.

**RFC 2119.** MUST / MUST NOT / SHOULD / SHOULD NOT / MAY carry their RFC 2119 meaning.

**How to read a selection.** Every entry is one of three things:

| Marking | Meaning |
|---|---|
| **Default** | Use this unless the project rule says otherwise. No justification needed. |
| **Alternative** | Allowed, but the reason MUST be recorded in the project's `DECISIONS.md`. |
| **Prohibited** | MUST NOT be chosen or proposed by an agent on its own. Listed because it is a plausible-looking wrong answer. A project adopts one only when a requirement in its `PRD.md` needs it, by an ADR the human approved (`GLOBAL_RULES.md` §12). |

---

## 1. Selection Principles

Priority order, highest first:

1. Maintainability
2. Simplicity
3. Consistency
4. Developer Experience
5. AI Readability
6. Vendor Independence
7. Long-term Sustainability
8. Extensibility
9. Performance
10. Trend

Performance and trends MUST NEVER outweigh maintainability.

Every tool selected here MUST be free, be installable on a company-owned PC, and be
actively maintained. It MUST allow commercial use, with one exception: hosting for
personal and free public use (§6). Always-free offerings are preferred over time-limited trials.

**Personal use** means a project whose `PRD.md` Constraints record that only the human
and people close to them use it, for no job, organization or income. **Free public use**
means one made by an individual that anyone may use, with no income of any kind,
advertising and donations included, and only material anyone may see. A tool whose main
use is an organization's work, that takes in its unpublished material, or that an
organization ordered or runs is work: commercial use, even when nothing is charged and
nobody asked for it. A free tier that forbids commercial use MAY be a Default only for
personal and free public use. A library, model or other part whose licence forbids commercial
use MAY be used only for personal use: a free public app hands it to people whose use may be
commercial. When the recorded use changes, the
PRD is revised through discover and the hosting ADR is reopened before the next release.

---

## 2. Choosing an Archetype

A project picks **one archetype** (what it deploys as) and **zero or more modules** (what
capabilities it has), or **none**. The PRD is never narrowed to fit an archetype.
Hosting follows the use recorded in the PRD's Constraints (§6), not the archetype alone.

- **An archetype fits.** Its rule is copied unchanged. A stack entry the project cannot
  use — a PRD requirement needs something else, or the entry no longer holds because
  terms, limits or maintenance changed — is replaced by ADR and listed in the project's
  `CLAUDE.md` (`GLOBAL_RULES.md` §12).
- **None fits.** No archetype deploys the way the project does, or what must be replaced
  is the archetype's own framework, as with Tauri in place of Electron (§5.2). The
  project writes its own `rules/<project>.md` in the archetype rules' section structure.
  Procedure: skill `project-setup`.

| Archetype | File | Pick it when |
|---|---|---|
| PC App — Python | `rules/pc-app-python.md` | Desktop tool, Python only, no web UI |
| PC App — Electron | `rules/pc-app-electron.md` | Desktop app whose UI is genuinely a web UI |
| Web — Static | `rules/web-static.md` | No server logic. Content, docs, calculators, portfolio |
| Web — Python | `rules/web-python.md` | Server logic in Python, no separate frontend build |
| Web — TypeScript | `rules/web-ts.md` | Real app UI, and nothing forces Python on the server |
| Web — Split | `rules/web-api.md` | Real app UI **and** Python needed on the server |
| Mobile | `rules/mobile.md` | iOS / Android application |
| Agent Plugin | `rules/agent-plugin.md` | The deliverable is **installed into an AI coding tool**: skills, commands, hooks, a CLI, an MCP server, or several together |

| Module | File | Adds |
|---|---|---|
| Document search (RAG) | `rules/module-rag.md`, always with `rules/module-ai-api.md` | Finding passages in the user's or an organization's documents and answering from them with sources |
| Calling a model | `rules/module-ai-api.md` | The product calls a model server over HTTP: the model app on the same PC, an institution's server, or a hosted service |
| Document writing | `rules/module-docgen.md`, always with `rules/module-ai-api.md`; with `rules/module-rag.md` when material comes from files or a search | The product writes document files: reports, official letters, filled-in forms |
| Local model | `rules/module-ai-local.md` and `rules/module-model-fetch.md`, together | Downloading open-weight models and serving them on 127.0.0.1 to other programs on the same PC |
| Deployment | `rules/module-deployment.md` | Release automation, signing, distribution |

**Agent Plugin against the others.** Pick it when the thing being built is installed into
an AI coding tool and used through it — skills and commands, a CLI the user or the model
runs, an MCP server, or all of these from one repository. It has no window and no site of
its own. If the project needs its own window, it is a PC app; if it needs its own site or
API, it is a web archetype.

**Decision order for web projects.** Start at the top and stop at the first "yes":

1. Does anything have to happen on a server — including a form whose contents must be sent
   somewhere or stored? No → `web-static`.
2. Is the audience internal, or is it a dashboard / data tool / PoC? Yes → `web-python`.
3. Does the server genuinely need Python libraries (ML, scientific, pandas, a Python-only
   SDK)? No → `web-ts`. Yes → continue.
4. → `web-api`.

Choose `web-api` only after answering yes to step 3. It is the only archetype with two
toolchains — uv and pnpm — and two test stacks in one repository, and every task in it
pays for both.

**AI at build time is not a module.** Using Claude, Cursor, or Copilot to write the code is
universal and belongs to `GLOBAL_RULES.md`. The AI modules apply only when the
shipped product itself uses a model. A photo-classification desktop app written with AI
assistance but running purely offline is `pc-app-python` with **no** AI module.

---

## 3. Common Stack

Applies to every archetype.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Python runtime | Python 3.12+ | — | Python 3.11 and below |
| Python packaging | **uv** (`uv.lock`, `.python-version`), with `exclude-newer = "7 days"` in `[tool.uv]` | — | Poetry, pipenv, bare pip in projects |
| Node runtime | Node.js LTS, installed by pnpm, pinned in `package.json` `devEngines.runtime` | — | `.nvmrc` and separate version managers (nvm, fnm, Volta) as the version record |
| Node packaging | **pnpm**, standalone install, exact version in `package.json` `packageManager` (`pnpm-lock.yaml`), with `minimumReleaseAge: 10080` (7 days) in `pnpm-workspace.yaml` | — | npm, yarn; Corepack |
| Frontend language | TypeScript, `strict: true` | — | Plain JavaScript in new code |
| Python lint + format | Ruff, with the `S` rules (flake8-bandit) added by `extend-select` | — | Black + isort + flake8 (superseded); bandit run as a second linter |
| Python typing | mypy, strict on domain code | pyright | — |
| TS lint + format | Biome, `security` group at `error` | ESLint + Prettier | — |
| Python tests | pytest, pytest-cov | — | unittest-only |
| TS tests | Vitest | Jest (mobile only) | — |
| Config / secrets | `.env` + committed `.env.example` | — | Secrets in source or in Git |
| Documentation | Markdown | MkDocs | — |
| API specification | OpenAPI (generated, never hand-written) | — | — |
| Version control | Git + GitHub | — | — |
| CI | GitHub Actions | — | — |
| Commits | Conventional Commits | — | — |
| Pre-commit | pre-commit (lint, format, type check) | — | `--no-verify` |
| Dependency vulnerability scan | osv-scanner, tagged release binary, version and SHA-256 in `DECISIONS.md`; runs in CI only | `uv audit` once uv no longer marks it experimental, with `pnpm audit` for `pnpm-lock.yaml` | A scan in the builder's or reviewer's check commands; any setting that turns a failed lookup into a pass |
| SBOM | Syft, tagged release binary, version and SHA-256 in `DECISIONS.md`; CycloneDX JSON | — | An SBOM generated on a developer machine |
| Accessibility check | axe-core: `@axe-core/playwright` (`web-ts`, `web-api`), `axe-core` in Vitest browser mode (`web-static`), axe-playwright-python (`web-python`) | — | Accessibility overlay widgets; a passing automated check reported as conformance |
| Web vulnerability scan (institution adoption only) | ZAP, plus AIGenEnv's own script for what ZAP misses; against a copy of the app started for the scan, with made-up data | — | Scanning a live server; reporting an item the scanner cannot see as passed |
| Load test (institution adoption only) | Locust, run with `uvx` | k6 | Load on a live or free-tier host |
| HTML and CSS standard check (institution adoption only) | Nu Html Checker (`vnu-jar`) | html-validate | — |

**Why uv instead of Poetry.** uv resolves and installs an order of magnitude faster, ships
as a single binary, and replaces pip, virtualenv, pipx, and pyenv at once — so Python
version pinning comes free and no PC needs a separate version manager installed.

**Why pnpm installs Node, not the other way round.** Since pnpm 11, pnpm ships as a
standalone executable and installs the Node.js version the project declares in
`devEngines.runtime`, the way uv installs Python. The older route — Corepack, bundled with
Node, fetching pnpm — ends with Node 25, which no longer ships Corepack. One tool installed
first, one file recording both versions.

**Why a seven-day wait for new releases.** A hijacked or invented package is usually found
and removed within days of being published. With the wait, neither tool picks a version
younger than seven days, for direct and indirect dependencies alike. An agent adds packages
without the hesitation a person has, so the guard is a setting.
- uv has no wait unless it is set. It takes a length of time from 0.9.17 on and writes that
  length, not a date, into `uv.lock`, so the lockfile does not change from day to day
  (checked with 0.11.32 and 0.14.0).
- pnpm waits one day by default, but that default gives way: when no older version fits, it
  installs the new one. A value written in `pnpm-workspace.yaml` is enforced instead.
- When a newer version is needed sooner, such as a security fix, it is let through for that
  one package only (`exclude-newer-package`, `minimumReleaseAgeExclude`), with the human's
  approval, and the exception is removed once the version is old enough.
- The wait does not stop malicious code that stays hidden for longer. Lockfile hashes, the
  vulnerability scan and the fence (§4.3) cover other parts of the risk.

**Why these security checks.** The rules forbid; the checks make the forbidding stick,
because a rule nothing checks is eventually ignored. Ruff's `S` rules and Biome's
`security` group run offline with every lint, so the builder sees them. Known-vulnerability
data changes daily and must be downloaded, so the dependency scan runs in CI, not inside
the agent's sandbox, which allows no network. osv-scanner is a released tool that reads
both `uv.lock` and `pnpm-lock.yaml`, so one command covers every archetype, and its ignore
file records each ignored advisory with a reason and an expiry date. `uv audit` queries the
same advisory database from inside uv, for Python only, and uv still marks it experimental
(0.14); it becomes the alternative once it is stable, paired with `pnpm audit`.
Syft builds an SBOM from the checked-out tree for both ecosystems. Each check covers what a
public-sector security weakness review looks for; `SECURE_CODING.md` maps every item of
that review to the rule or check that covers it.

**Why axe-core.** Automated checks find only part of what KWCAG requires, but they find it
on every release at no cost. axe-core is the engine most tools wrap; it is MPL-2.0, which
permits commercial use. Overlay widgets that claim to fix a site at runtime are prohibited:
they do not make the markup accessible.

**Why ZAP, Locust and vnu.** Tried on a sample app with planted defects (2026-12-27). ZAP
2.17.1 (Apache-2.0) found the SQL injection, the cross-site scripting and the path traversal
in under a minute and reported nothing on the sound app. It missed the directory listing, the
error page, the cookie flags and the open administrator page, which a short script of our own
found. Neither saw one user reading another's record: only the app's own access tests do.
Locust (MIT) runs from `uvx` in one line on every OS; k6 (AGPL-3.0) is a separate binary. ZAP
needs Java or Docker, so it runs in GitHub Actions for a private repository, and in Docker on
the owner's PC for a public one, whose run logs anyone can read.

---

## 4. Development Environment

### 4.1 Native first, Docker optional

Dependencies and language runtimes are reproduced by lockfiles, not by containers:

```
uv sync      # Python: exact deps + exact interpreter version
pnpm install # Node: exact deps + exact runtime version
```

System tools a lockfile cannot pin — compilers, SDKs, OS build tools — are listed per
archetype in §9 and pinned in CI. A project MUST start from a clean clone with those
commands alone, once §9's tools are installed. A project MUST NOT
require Docker to run its tests or its development server.

Docker Compose is RECOMMENDED for web archetypes whose deployment artifact is itself a
container. It is not used for `web-static`, desktop, or mobile archetypes, where GUI and
emulator toolchains make containers a net loss.

| Container runtime | Status |
|---|---|
| Docker Engine / Docker CE | Default |
| Podman Desktop, Rancher Desktop | Alternative — where Docker Desktop licensing or install policy blocks it |

Dev Container configuration is OPTIONAL. It MUST NOT become the only supported way to
develop a project.

### 4.2 Editor and agent orchestration

| Role | Default | Add when |
|---|---|---|
| Editor | VS Code + a CLI coding agent | — |
| Parallel agent workspace | Orca | Two or more agents need to work at once on separate features |
| Terminal agent multiplexer | Herdr | Long-running processes, remote machines, or agents that must watch each other's output |

Start with VS Code alone. Orca and Herdr overlap substantially — both give worktree
isolation and multi-pane agent sessions — so running all three at once is tool sprawl, not
rigour. Add the second tool only when a concrete limitation forces it.

These are recommendations, not requirements. The binding rules are in `GLOBAL_RULES.md`
and are stated in terms of behaviour, not tools: no two agents share a working directory, and
in an orchestrated run each builder and reviewer gets a full copy of the repository (§4.3);
every agent gets an explicit directory scope; an agent that fails the same way three times
stops and asks a human. Any tool that satisfies those rules is acceptable, and the rules
survive these tools being replaced.

### 4.3 Agent isolation

Every shell command an agent runs is confined by the operating system, not by instruction.
The requirement is the same for every coding agent and OS; only the mechanism differs.
**Scope.** This section governs the environments AIGenEnv sets up and supports. Using the
rule files alone, without AIGenEnv's setup, is outside that scope; `README.md` describes it
as unsupported use and its risks.

The coding agent's own process stays outside the fence, where its login is; its shell
commands run inside. Its file tools do not pass through the fence, so permission settings
limit them to the same folders.

In isolated mode the mechanism MUST provide all of:
- Writes only to the repository, its task copies, and a temporary directory
- No reads of the rest of the user's home folder (on Linux the repository may sit in it), nor
  of the coding agent's own login and settings
- Network only to an allowlist of hosts the work needs
- No writes to what holds the fence up: the coding agent's settings, the fence's own files,
  `.git/hooks` and `.git/config`
- Fail closed: if the fence cannot start, the command does not run

**Non-isolated mode** is the one exception, for a PC where the fence cannot be installed or
started. The human chooses it; it is never what an agent falls back to by itself.
AIGenEnv then adds only rules, skills and agent roles, which work as in isolated mode, and keeps the agent
from changing those, by its file tools and by commands. Approvals and
limits are the coding agent's own, as the human has set them.

| Coding agent | Linux, macOS | Windows |
|---|---|---|
| Claude Code | Own sandbox (bubblewrap; Seatbelt on macOS) | Own shell wrapper in place of Git Bash, running each command in `srt` (sandbox-runtime, Apache-2.0). PowerShell tool off |
| OpenCode | Own plugin that runs each shell command in `srt` | The same shell wrapper |
| Codex | Own sandbox, only the permission profile `aigenenv` allowed by the managed requirements file | Own MXC sandbox (Microsoft Execution Containers), same profile rule |
| Copilot | Own sandbox, turned on by the start command, or for the whole PC where the agents work only in projects | Own MXC sandbox, the same |
| Antigravity | Own sandbox, turned on by the start command, or for the whole PC where the agents work only in projects, plus a project hook that refuses to leave it | The same |

| Alternative | When |
|---|---|
| Non-isolated mode | The fence cannot be installed or started on this PC |
| A Podman container with only the repository mounted | Linux only, for a coding agent outside the table |

| Prohibited | Why |
|---|---|
| Running with the fence off or unavailable, or skipping approvals, other than in non-isolated mode | Nothing then stops a command from deleting files outside the repository, which Git cannot restore |
| A mode in which a model decides what is allowed (Claude Code and Antigravity auto mode, Codex `auto_review`), relied on for any requirement above | The answer can differ each time |
| Codex's own modes (`:workspace`, `:read-only`, full access) | They let shell commands read the user's folder, and the VS Code panel starts in one of them |
| Copilot's and Antigravity's VS Code panels in a project | They take no sandbox settings from a project. They work in the window that `hosts/window.py` opens with the fence in VS Code's own settings. Copilot's `Local` mode runs no administrator's hook, so `set_up_project.py` turns VS Code's own chat off (`chat.disableAIFeatures`) everywhere else |
| WSL2 on Windows | A second OS, disk and toolchain to look after, and Windows apps could be run only as Linux builds |
| `srt` around the whole agent process | On Windows it gives the program no console, so there is no chat; everywhere the agent's login ends up inside the fence with the commands |
| MXC process container around Git Bash | Git Bash cannot start in it (`0xC0000142`); no setting changes that |
| MXC session container | It has no file path rules, so other folders on `C:` stay writable, and each command takes about 2.6 seconds longer |
| Claude Code's PowerShell tool on Windows | It cannot be sandboxed and has no setting for the program it runs, so there is nowhere to put the wrapper |
| Docker Desktop | Paid for government entities and larger organizations |

#### Supported coding agents

A coding agent is supported only after it passes the blocking tests, and only in the ways of
opening it that passed. The tests are run again when its major version changes. The install
script installs the versions below and turns off the automatic updates of Codex and Copilot.
The version of `srt` that passed is 0.0.84.

| Coding agent | Version passed | Windows (work PC, real model) | Linux (Ubuntu 24.04) | VS Code panel on Windows |
|---|---|---|---|---|
| Claude Code | 2.1.354 | Passed | Fence passed | Passed |
| OpenCode | 2.6.6 | Passed | Fence passed | Its extension opens OpenCode's own screen beside the file: fence passed on Linux, not yet tested on Windows |
| Codex | 0.179.0 | Passed | Fence passed | Passed, only with the managed requirements file |
| Copilot | 1.0.129 | Passed | Fence passed | In the VS Code window that the project icon opens: the fence settings arrive (seen on Linux before sign-in); a command after sign-in not yet tested |
| Antigravity | 1.6.3 | Passed, with the hook | Fence passed | In the VS Code window that the project icon opens: the fence settings arrive (seen on Linux before sign-in); a command after sign-in not yet tested |

- Tested 2026-12-22 to 24, on Windows 11 Pro 26H2.
- **Linux: "fence tested, real model not yet tested".** The Linux run used a stand-in model
  that returned fixed tool calls. The exception is Claude Code 2.1.332, which passed seven
  blocking tests with its real model on Ubuntu under WSL2. `README.md` states the Linux
  status in these words.
- **Task copies instead of git worktrees.** On Linux, Claude Code's sandbox keeps a git worktree
  outside the repository from committing, because its commits are written in the repository's
  own `.git/worktrees`. Under every coding agent a task therefore gets a whole copy of the
  repository, and its commits are fetched back.
- **Tested by GitHub on every change** (`.github/workflows/pc.yml`), with the real coding agents and
  a stand-in model: installing, the blocking tests, rule and skill delivery, task copies and
  uninstalling. First passed 2026-12-25 on Windows 11 25H2 (26200.10251, ARM), Windows Server 2025
  (Claude Code and OpenCode only: it has no MXC) and Ubuntu 24.04. Antigravity is not in it.
- **macOS: passed the same automatic tests** (macOS 15, 2026-12-25), but no person has used it;
  feedback is requested.
- **Antigravity before the first release** must still pass: the fence when `agy` is opened
  without the start command, rule delivery to the main session, adding a dependency inside
  the fence, and the blocking tests on Linux.
- Not yet tested for any of them: a standard (non-administrator) Windows account, a project on
  a drive other than `C:`, Windows Home, and the desktop apps.

#### What the tests showed

- **Settings, not judgment.** Under auto mode Claude Code let a model approve a network
  request and a write outside the repository, and retried a blocked command outside the
  sandbox on its own. Antigravity's auto mode read a file in the user's folder unasked, and
  no setting removes that mode on a personal account; the hook is what makes it harmless.
  Each requirement above is met by a setting or program that gives the same answer every time.
- **A sandbox covers shell commands only.** Claude Code's sandbox with `enabled` and
  `failIfUnavailable` alone still let a command read the home folder, and its Read, Edit and
  Write tools follow permission settings.
- **Where a setting is put matters.** Claude Code applies the project settings' `env` only
  after the folder is trusted, and falls back to the real Git Bash when the wrapper's path is
  wrong. The wrapper's path therefore goes in the start environment and the user settings,
  and the blocking tests are run again on each machine.
- **`srt` on Windows** runs commands as a separate account, which cannot open the user's
  folder. Tools MUST be installed for the whole PC, and a project MUST NOT sit under
  `C:\Users`: Node.js and pytest fail there. The default place is `C:\projects`.
- **`localhost` inside `srt` on Windows** is opened when `srt` is installed, because the web
  archetypes' tests need it. The cost: a fenced command also reaches any `localhost` service
  outside the fence, and a local proxy among them would bypass the host allowlist.
- **MXC** needs no administrator rights but an updated Windows 11: 24H2 or 25H2 with
  KB5120998, 26H2 with KB5124010 (MXC documentation). Copilot's documentation asks only for
  a recent update, and VS Code's panel lists 25H2 with KB5124010 and does not name 24H2.
  25H2 and 26H2 were tested, so Copilot on 24H2 is unconfirmed; where its sandbox cannot do what
  the settings ask, it refuses the command. The install script and the start command check the
  update. `srt` needs administrator rights once, to install.

Setting names, file locations and the wrapper's design are in `AGENT_DESIGN.md` §10 and §11.

**Why by environment.** An instruction cannot stop a test that wipes a database or reads
`~/.ssh`; only a boundary the agent cannot cross does. The requirement is fixed here so a
new agent is adopted by checking its mechanism against it, not by rewriting the rules.

---

## 5. Archetype Stacks

### 5.1 PC App — Python

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| GUI framework | **PySide6** (Qt for Python, LGPLv3) | — | **PyQt6** — GPL or paid commercial only |
| UI construction | Qt Widgets, hand-written Python | Qt Designer `.ui` files, QML | — |
| Persistence | SQLite via SQLAlchemy | stdlib `sqlite3` for trivial cases | — |
| App data paths | `platformdirs` | — | Hard-coded paths, writing beside the executable |
| Settings format | TOML | JSON — when the app writes settings back | INI, pickle |
| Long-running work | `QThread` + worker objects | `concurrent.futures` | Blocking the GUI thread |
| Tests | pytest + pytest-qt | — | — |
| Build | PyInstaller, one-folder | Nuitka `standalone` — code that must be hard to read, or a dependency that cannot be made to work in PyInstaller | One-file builds, UPX compression |
| Windows installer | Inno Setup | — | — |
| macOS / Linux | `.app` bundle / AppImage via `appimagetool` | Linux: `.tar.gz` of the build directory | — |

**Why PySide6 over PyQt6.** Both wrap Qt 6 with near-identical APIs. PySide6 is the
official Qt binding and is LGPL, so a closed-source application can ship against it when
linked dynamically. PyQt6 is GPL or a paid commercial licence, forcing either source
disclosure or a purchase.

**Why PyInstaller over Nuitka.** `pyside6-deploy` wraps Nuitka, which translates the app to C
and compiles it. That was the default until it was measured (Linux, a small PySide6 +
SQLAlchemy app):

| | PyInstaller | Nuitka |
|---|---|---|
| Size | 187 MB | 180 MB |
| Start | 0.32 s | 0.33 s |
| Build | 14 s | 567 s, part of it alongside other work |

Text chunking, rank fusion and plain loops ran no faster under Nuitka. What it costs:

- A C compiler on every build machine. On Windows that is Visual Studio Build Tools. As we
  read Microsoft's terms, building one's own app needs a Visual Studio licence; the free
  Community edition excludes organisations with more than 250 PCs or more than USD 1 million
  a year. Compiling open-source dependencies is exempt.
- On Windows x64 it asks to download Dependency Walker during the build and stops without it.

What PyInstaller costs instead:

- The code is easy to extract. No secret ships in the app, which holds for either tool. An app
  whose code must stay hidden takes the Alternative.
- It cannot see dynamic imports or data files. The build succeeds and the app fails when it
  runs, so the self-check uses every such dependency once in the built app. llama-cpp-python,
  sqlite-vec, kiwipiepy and rapidocr each needed an option; with them, all four ran in one build
  together with Qt, SQLAlchemy, keyring and the document parsers (Linux only).
- Antivirus false positives. Nuitka's documentation reports the same for its own builds.
  One-file builds and UPX look more suspicious and are Prohibited; one-file also unpacks itself
  at every start.

One-folder output keeps Qt as separate, replaceable library files, which suits the LGPL.
Windows and macOS builds have not been tried yet.

**Linux system libraries.** On a machine with only `libxcb-cursor0`, `libxkbcommon-x11-0`,
`libegl1` and `libgl1`, Qt does not open a window; `libxcb-icccm4` and `libxcb-keysyms1` are needed
too (tested on Ubuntu 24.04). An app built where all six are installed opens on a PC without
the `xcb` ones.

**Settings writer.** stdlib `tomllib` reads TOML but cannot write it. An app that saves its
own settings needs a writer, and JSON is the stdlib one.

**SQLite backup.** In WAL mode recent writes can sit in the `-wal` file, so copying the
`.db` file alone is not a consistent snapshot. `sqlite3.Connection.backup` is.

**AppImage.** `appimagetool` turns the build directory into an AppImage. Pin a tagged
release: the `continuous` release changes under the same URL. `appimagetool` otherwise
downloads the AppImage runtime from the `continuous` release at every build, so the
runtime is pinned the same way: a dated release of `AppImage/type2-runtime`, passed with
`--runtime-file`. Licence not yet verified — check before first use..

### 5.2 PC App — Electron

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Shell | **Electron**, one of the three supported majors | — | — |
| Renderer UI | React + TypeScript | — | — |
| Build tooling | electron-vite | — | `vite-plugin-electron` (a different project with a similar name) |
| Styling | Tailwind CSS v4 + shadcn/ui | CSS Modules | — |
| Renderer state | None — React state | Zustand, for state shared by distant components | Redux, Redux Toolkit |
| Renderer data | Loaded through the preload bridge by the view that shows it | TanStack Query, for polling or optimistic updates | SWR |
| IPC | `contextBridge`, typed, explicitly enumerated channels | — | `nodeIntegration: true`, `contextIsolation: false`, exposing `ipcRenderer` wholesale |
| Persistence | SQLite via better-sqlite3 13+ in the main process; schema on `PRAGMA user_version` | — | Direct DB access from the renderer; `node:sqlite` while it is a release candidate |
| User credentials | Electron `safeStorage` | — | keytar |
| Packaging | electron-builder | Electron Forge | — |
| Auto-update | None | electron-updater, from GitHub Releases | — |
| Tests | Vitest — `node` for logic, browser mode in Chromium for renderer components; Playwright's Electron support for the whole app | — | jsdom, happy-dom; Spectron |

**Why Electron stays the default.** Tauri's smaller binaries and lower idle memory are
real, but it moves custom native behaviour into Rust and pushes WebView compatibility
testing onto the developer, while Electron keeps the whole application in one language
with a mature packaging and auto-update ecosystem. For one developer maintaining a project
for years, a second language costs more than a hundred megabytes on disk. Tauri shares
none of Electron's build, IPC, packaging or test tooling, so it is not an Alternative row
here: a project that needs it writes an ADR and its own rule.

**Why no state or data library by default.** Same reasoning as `web-ts`: the renderer
asks the main process over IPC, which is local and does not sleep, so loading and error
states stay small. Each library is added when a concrete need from the Alternative column
appears.

**Why better-sqlite3 13, not `node:sqlite`.** From 13.0 better-sqlite3 is an N-API module
and ships prebuilt binaries that load in both Node and Electron, so it is no longer
rebuilt against Electron's ABI on every upgrade, and the same binary runs the adapter
tests under plain Node. `node:sqlite` needs no native module at all, but in Node 24 it is
Stability 1.2, release candidate. Reconsider when it is stable.

**Why `safeStorage`.** It is Electron's own API: the key lives in the OS store (Keychain,
DPAPI, a Linux secret service) and the app keeps only ciphertext. keytar, the former
choice, is archived. On Linux without a secret service `safeStorage` falls back to a
hard-coded key; the rule treats that as no credential store.

### 5.3 Web — Static

No server process. Everything is built once and served from a CDN; what runs, runs in the
visitor's browser.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Language | HTML, CSS, TypeScript | — | Untyped JavaScript |
| Build | Vite, multi-page | Astro, static output — content-heavy sites with many pages | A component framework or client-side router; Astro server output or adapters |
| Styling | Tailwind CSS v4 | Plain CSS | — |
| Interactivity | Standard DOM APIs | Alpine.js, CSP build (`@alpinejs/csp`) | React for a page with three buttons; Alpine's standard build |
| Third-party runtime resources | None — everything ships in the build | — | CDN scripts, hosted web fonts, tracking tags |
| Tests | Vitest; DOM code runs in real Chromium through Vitest browser mode (Playwright provider) | — | jsdom, happy-dom |

**Promotion path.** A form whose contents must be sent somewhere or stored, a call that needs
a secret, or a login is server logic, and the project becomes `web-python` or `web-ts`. Do
not grow a backend inside a static site through edge functions or Worker scripts; that is
the signal to change archetype. A form that computes and shows a result in the page is not
server logic.

**Why a real browser for DOM tests.** A simulated DOM such as jsdom is faster and needs no
browser download, but which behaviours it gets wrong — layout, focus, applied CSS — cannot
be told from the code, so no rule can say when it is safe. Pure logic is tested in Node;
everything that touches the page runs in Chromium. One browser download, once.

**Why Alpine's CSP build.** The standard build evaluates expressions from strings, which a
Content-Security-Policy without `'unsafe-eval'` blocks. The CSP build works under that
policy.

### 5.4 Web — Python

One Python process serves everything. No Node, no bundler, no `node_modules`.

Two tracks. Both deploy identically, so a project MAY start on one and move to the other.

**Track A — Streamlit.** Internal tools, dashboards, data apps, PoCs.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Framework | Streamlit | — | Gradio, Dash, Panel, NiceGUI |
| Charts | Streamlit built-ins, Plotly | — | — |
| State | `st.session_state` | — | — |
| Login | `st.login` (OIDC — Google, Microsoft, …) + an email allowlist | — | A password form written in Streamlit; streamlit-authenticator |
| Tests | pytest + `streamlit.testing.v1.AppTest` | — | — |

Streamlit reruns the entire script top to bottom on every interaction, keeps session state
per user *and per tab*, and gives almost no control over CSS. Its login tells the app *who*
the user is through an external identity provider; it has no accounts of its own and no
notion of roles or permissions. Those are design choices, not bugs, and they are fine for a
tool with a handful of known users. They are disqualifying for a public service. If the
project needs its own accounts, designed URLs, or a designed UI, it is Track B or it is
`web-ts`.

**Track B — FastAPI + server-rendered HTML.** Public-facing apps that do not need a
JavaScript framework.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Framework | FastAPI | — | Flask, Django, Litestar |
| Templates | Jinja2, autoescape on | — | HTML built in Python strings |
| Interactivity | htmx 2.x, vendored into the repository | htmx 4; Alpine.js for local client state | React, Vue, a bundler; scripts loaded from a third-party CDN at runtime |
| Styling | Tailwind CSS v4 via its standalone CLI | Plain CSS | A Node-based asset pipeline; the Tailwind Play CDN |
| Schemas | Pydantic v2, separate from ORM models | — | ORM models as API response models |
| Accounts | Users table in the app's own database, server-side sessions | — | Accounts held by a hosting or database vendor's auth service |
| Password hashing | pwdlib (Argon2) | — | passlib — unmaintained, broken on Python 3.13+ |
| Second factor | None | TOTP with pyotp, by ADR, when an organization's standard requires it | SMS codes |
| User file uploads | None by default; storage chosen by ADR | — | The local disk of a host without a persistent disk |
| Server | Uvicorn | — | — |
| Tests | pytest + FastAPI `TestClient` (built on httpx) | — | — |

**Why htmx 2, not 4.** htmx 4.0 shipped in August 2026 with renamed events and changed
defaults. The htmx project keeps 2.x as its `latest` release until early 2027 and supports
it indefinitely, and coding agents have been trained on 2.x. Choosing 4 is an ADR, and the
agent must check which major version a project vendors before writing htmx code.

**Both tracks.**

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Database | SQLite for development, tests, and hosts with a persistent disk; PostgreSQL in production when the host has no persistent disk and the app keeps durable data (§6) | PostgreSQL on a host that has a persistent disk | — |
| PostgreSQL driver | psycopg 3 | — | — |
| ORM | SQLAlchemy 2.0 (`Mapped[]` declarative) | — | SQLModel |
| Migrations | Alembic | — | Hand-applied schema changes; `create_all()` on a deployed database |
| Deploy artifact | Container image from a `Dockerfile` | The host's native Python runtime building from `uv.lock` | Docker required for local development or tests |
| Background work | None — work finishes inside the request or rerun | FastAPI `BackgroundTasks` for best-effort follow-ups | A job-queue service (Celery, RQ) |

Sharing everything below the UI is what makes a move from Track A to Track B a rewrite of
the presentation layer only.

**Where the database runs.** The code reads one connection URL, so each stage uses the
database that suits it: SQLite on the developer's PC, offline and with no setup; PostgreSQL
in a CI service container, which catches the differences between the two engines before
deploy; Neon in production. Local development and the default tests therefore never need
the production database. A developer MAY run PostgreSQL locally — in a container, or as a
separate Neon project for development — but a project MUST NOT require it.

**Why no job queue.** A queue needs a broker and a separate worker process: two more
services to host and keep alive on free tiers that have room for one. Work that must
survive the request is out of scope for this archetype until an ADR names where it runs.

**Agent scoping rule for this archetype.** Business logic lives under `services/` and
contains no UI calls. Presentation lives in templates and route handlers and contains no
business logic. When several agents work in parallel here, each is scoped to one side of
that line. This split is what makes the archetype survivable as it grows.

**Why a security level separate from use.** Use decides where a project may be hosted; it
cannot decide how hard the project must be. A work tool is first tried by the human and a
few colleagues, and becomes a real service only when moved to the organization's server;
a hobby project that takes public sign-ups holds strangers' accounts from day one. So
`PRD.md` records a security level — verification or production — beside use, and the web
archetypes (§5.4–§5.6) set session lifetime, re-authentication and password history by it.
The production values follow the public-sector design criteria for session control and
password management, except where a stated reason departs: re-entering the password
before a sensitive action replaces a 2–5 minute session timeout, and no forced periodic
password change, since forced changes push people toward weak passwords.

### 5.5 Web — TypeScript

One language, one process, one deployment. Next.js runs as a Node.js server in a
container, the same way `web-python` runs.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| UI library | React | — | — |
| Framework | Next.js, App Router, Node.js runtime; `output: "standalone"` for the container build | — | Pages Router in new code; vinext or any other reimplementation of the Next.js API |
| Server logic | Server components, server actions, route handlers | — | A separate backend service — that is `web-api` |
| Styling | Tailwind CSS v4 + shadcn/ui | — | — |
| Client state | None — React state and URL search params | Zustand, for state shared across distant client components | — |
| Server state | None — data is read in server components | TanStack Query, for polling, infinite scroll, or optimistic updates | — |
| Database | PostgreSQL. PGlite (Postgres compiled to WASM, in-process) for development and tests; Neon Free in production | — | SQLite and Cloudflare D1 — Drizzle schemas are written per engine, so one codebase holds one engine |
| ORM | Drizzle, `drizzle-kit` migrations | — | Prisma |
| Validation | Zod 4 | — | Hand-written parsing of request input |
| Accounts | Better Auth, tables in the app's own database through its Drizzle adapter | Better Auth `twoFactor` plugin (TOTP), by ADR, when an organization's standard requires it | Accounts held by a vendor's auth service (Clerk, Supabase Auth, Firebase Auth, Auth0); Auth.js / NextAuth for new projects |
| Deploy artifact | Work or revenue use: container image from a `Dockerfile`. Personal use: Vercel's build of the tagged commit (§6) | — | Docker required for local development or tests |
| Tests | Vitest — `node` for logic, browser mode in Chromium for client components; Playwright for whole pages | — | jsdom, happy-dom |

**Why a Node server, not Cloudflare Workers.** The Workers Free plan stops a request at
10 ms of CPU time and rejects a Worker larger than 3 MB compressed. Cloudflare's own
documentation puts server rendering and authentication at 10–20 ms per request, and a
Next.js bundle can cross 3 MB on an adapter upgrade alone. On the free plan an ordinary
Next.js page fails at random; making it reliable costs a monthly fee. Next.js
self-hosted as a Node server is supported by the Next.js project itself, so the same
image runs on any host that runs a container. It also puts `web-ts` on the same host,
database and backup procedure as `web-python`.

**Why not vinext.** Cloudflare now recommends vinext for Next.js on Workers. It is a
reimplementation of the Next.js API on Vite, not Next.js, released as 1.0 in September
2026. It does not remove the Workers Free limits, and coding agents trained on Next.js
cannot tell where its behaviour differs.

**Why PGlite for development.** Drizzle has no engine-neutral schema, so the database
must be PostgreSQL at every stage. PGlite is PostgreSQL in WASM, installed as an ordinary
dependency: no server, no Docker, offline. CI also runs the database tests against a real
PostgreSQL service container, which catches what PGlite does differently.

**Why no client-state or data-fetching library by default.** With the App Router, a page
reads its data on the server and sends finished HTML. A client cache or a global store
duplicates that path. Each is added when a concrete need from the Alternative column
appears.

**Why Better Auth.** Password hashing, session rotation and login rate limiting are the
code a one-person project can least afford to get wrong, and the least likely to be
caught by tests. Better Auth stores accounts in the app's own tables, so the user data
never leaves the project's database. The Auth.js team recommends it for new projects.
Vercel acquired it in July 2026; it remains MIT-licensed. Its tables are ordinary
Drizzle tables, so replacing it later is a data migration, not a vendor exit.
It hashes passwords with scrypt by default, a memory-hard function in the same class as
Argon2; a project whose security review names another algorithm replaces it through
Better Auth's `password.hash` and `password.verify` options.

### 5.6 Web — Split

A Next.js frontend built as a static export, and a FastAPI backend that serves both that
export and the API, from one container. The backend is §5.4 Track B without templates,
htmx, or the Tailwind standalone CLI. The frontend uses the toolchain of §5.5 without a
Node server.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| UI library | React | — | — |
| Frontend framework | Next.js, App Router, `output: "export"` | — | A Next.js server (`output: "standalone"`) beside the backend; Pages Router in new code |
| Styling | Tailwind CSS v4 + shadcn/ui | — | — |
| Backend | FastAPI, serving `/api/v1` and the exported files | — | — |
| API boundary | Versioned prefix `/api/v1` | — | Unversioned public API |
| Client types | Generated from OpenAPI via `openapi-typescript` | — | Hand-maintained duplicate types |
| API client | `openapi-fetch`, typed by the generated file | — | axios; a hand-written `fetch` wrapper per endpoint |
| Server state | TanStack Query v5 | — | SWR; `useEffect` + `fetch` to load a page's data |
| Client state | None — React state and URL search params | Zustand, for state shared across distant client components | Redux, Redux Toolkit |
| Frontend → backend wiring | Same origin by construction: one process serves both | — | A separate frontend host; a proxy in front of the backend; CORS in any deployed environment; backend URLs in source |
| Accounts | As §5.4 Track B: users table, server-side sessions, HTTP-only cookie | TOTP with pyotp, by ADR, when an organization's standard requires it | Tokens in `localStorage`; bearer tokens handed to the browser; JWT browser sessions |
| Deploy artifact | One container image: a Node stage builds the export, a Python stage serves it | — | Two images; Docker required for local development or tests |
| Tests | Backend as §5.4 Track B; frontend as §5.5, with Playwright against the backend serving the export | — | jsdom, happy-dom |

**Why one container.** Two hosts need a proxy to stay same-origin, and Cloudflare's
`_redirects` cannot proxy to an external domain, so that proxy becomes Worker code. Two
hosts also mean two deploy pipelines and a frontend that can run against an API version it
was not built with. Served by the backend, the export is same-origin by construction: no
CORS, no proxy, one image, one tag, one version. The cost is that the pages sleep with the
backend, so the first visit after idle waits about a minute, as in `web-python` and
`web-ts`.

**What a static export gives up.** Dynamic route segments without `generateStaticParams()`,
rewrites, redirects, `headers()`, cookies, server actions, and route handlers that read the
request. Record IDs travel in query parameters (`/items?id=3`), not in path segments.
Redirects and response headers are set by the backend.

**Why TanStack Query is the default here and not in `web-ts`.** In `web-ts` a page reads
its data on the server. Here every read happens in the browser, against an API that may be
waking up, so loading, error, retry and cache invalidation are needed on every page. That
is the library's whole job.

**Cold start.** `README.md` says the first visit after idle is slow. If always-on response
time is a requirement, move to an always-free VM rather than keeping the service awake.

### 5.7 Mobile

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Framework | React Native via **Expo**, Continuous Native Generation: `android/` and `ios/` are generated, not committed | — | Bare React Native without a stated reason; committed, hand-edited native directories |
| Navigation | Expo Router | React Navigation | — |
| State | None — `useState`, `useReducer` | Zustand, for state shared by distant screens | Redux, Redux Toolkit |
| Local storage | expo-sqlite | AsyncStorage for key-value only | — |
| Secure storage | expo-secure-store | — | Tokens in AsyncStorage |
| Unit tests | Jest (`jest-expo`) | — | — |
| E2E | Maestro | — | — |
| pnpm linker | `isolated` (pnpm's default) | `hoisted`, when a named library fails under `isolated` | `enableGlobalVirtualStore`: Metro cannot resolve packages stored outside the project |
| CLI | Expo CLI from the `expo` package, run as `pnpm expo` | EAS CLI, only with an EAS alternative below: `pnpm dlx eas-cli@<exact version>` | `npx`; `eas-cli` as a project dependency (Expo advises against it); a global install |
| Development build | Local — `pnpm expo run:android`, with `expo-dev-client` | EAS cloud build | Expo Go as the only test path |
| Android release build | CI — GitHub Actions runs `expo prebuild` and Gradle, signed with the upload key held in CI secrets | EAS cloud build — personal non-commercial projects only | A release built on a developer machine; `eas build --local` on Windows |
| iOS build | Deferred | EAS cloud build; local on macOS + Xcode | — |
| Device testing | Android emulator | Physical device over USB; Expo Go on the same LAN | — |
| OTA updates | None | EAS Update — personal non-commercial projects only | Shipping native changes as OTA |

**Why EAS is not the default.** EAS is Expo's hosted build, update and submit service.
Its free plan is limited to pre-revenue startups, proofs of concept, and hobby and student
projects, and a commercial project earning more than US$1,500 a month must move to a paid
plan. Under §1 it could be a Default for personal use only, and GitHub Actions serves
every use, so EAS stays an Alternative. The free plan also caps
builds at 15 Android and 15 iOS a month and updates at 1,000 monthly active users. The Expo
SDK itself is MIT-licensed and needs no account; only EAS does. GitHub Actions produces the
same Android artifact with no account beyond GitHub.

**Why not `eas build --local`.** It still requires an Expo login, and Expo supports it only
on macOS and Linux. On Windows, `pnpm expo run:android` is the local build.

**Distribution path**, in order:

1. **Internal** — the signed release APK that CI attaches to a GitHub Release, for the
   developer and people close to them. No store account.
2. **Google Play** — one-time developer registration fee, AAB built by CI. A personal
   account created after 13 November 2023 must run a closed test with at least 12 testers
   opted in for 14 continuous days before it can apply for production access. An
   organization account is exempt but needs a D-U-N-S number. An app made by or for a
   government agency must use an organization account. Play App Signing uses the key Google
   generates — the default most new apps take — so a Play build cannot update a GitHub APK.
   Testers move to Play's internal testing track; anyone on a GitHub APK exports their data
   and reinstalls from Play once. Handing Play the project's own key instead is for apps
   that keep shipping outside Play as well.
3. **iOS** — deferred. Requires a yearly Apple Developer membership and either a Mac or EAS
   cloud build, so choosing it reopens the EAS question above.

**Android developer verification.** Google is extending to every country in 2027 a
requirement that apps installed on certified Android devices, sideloaded APKs included,
come from a verified developer who has registered the app's package name and signing key.
A free limited-distribution account covers up to 50 devices without government ID.
Installing over ADB during development is not affected. The package name and the signing
key are therefore permanent: an app distributed outside Play cannot ship an update once
its key is lost.

Target floor: set by the Expo SDK (Android 7+, iOS 16.4+ when this was written). A project
never lowers it.

### 5.8 Agent Plugin

The deliverable is **installed into an AI coding tool** rather than run on its own. It has up
to three components, and a project takes only the ones it needs.

| Component | When |
|---|---|
| **A. Bundle** | Always. Skills and agents the host reads, plus the hook configuration and any scripts those hooks run |
| **B. Executable** | Only when instructions cannot do the work: a CLI, an MCP server, or both from one codebase |
| **C. Distribution** | Always. How a user installs A, B, or both |

**The dividing line.** A skill tells the host's model what to do with what it already has.
An executable is needed when the capability itself does not exist in the host: parsing a
binary file format, OCR, a network API with authentication, anything requiring a library.
Most requests that sound like "add a small MCP server" are one skill.

**The preferred shape when both exist.** The program does the work and is published to a
package registry. The skill stays thin and invokes it (`npx -y <pkg>`, `uvx <pkg>`). The
plugin is a subdirectory of the program's repository with its own manifest. This keeps one
codebase, one release, and a bundle that still works when the program is absent — it can
say so instead of failing.

**`npx` and `uvx` in the bundle.** The launch command in the bundle runs on the user's
machine, where pnpm cannot be assumed, so the bundle's MCP configuration, its skill text,
and the README's install section use `npx -y` or `uvx`. That is not a breach of the pnpm
rule: it governs the project's own scripts, CI, and developer documentation.

#### A. Bundle

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Content format | Markdown with YAML front matter for skills and agents; JSON for `hooks.json`. Every skill and agent file carries at least a `description` — a missing one produces load errors, and a skill is only reached when its description matches the situation, so it is written as the trigger condition rather than a summary | — | Instructions embedded in code strings. A `description` that summarises the skill instead of saying when to use it |
| Layout | Components at the plugin root: `skills/<name>/SKILL.md`, `agents/<name>.md`, `hooks/hooks.json`, `hooks/scripts/`, `.mcp.json`. Only the manifest sits in `.claude-plugin/plugin.json`. Skill discovery reads one level only, so `skills/<group>/<name>/SKILL.md` is not found | — | **Components inside `.claude-plugin/`** — the host reads that directory as manifest only. **A `.claude/` directory anywhere in the plugin** — a host defect has been reported where its presence makes the root `skills/` directory invisible. New files in `commands/` — the host documents commands as the older format that skills supersede. A `CLAUDE.md` at the plugin root — the host does not load it; instructions are skills. A top-level `bin/` — host-specific, and claude.ai and Cowork refuse to install a plugin that has one; executables ship through npm or PyPI |
| Host manifests | The Claude Code manifest is canonical; manifests for other hosts are generated from it | One manifest when only one host is supported | Hand-maintained copies that drift |
| Agent definitions | `agents/<name>.md`: a `description` stating when the host should delegate to it, an explicit `tools` allowlist, and the system prompt as the body | — | No `tools` field — the agent then inherits everything the session can do. Write or edit tools on an agent whose job is to review or verify. Preloading skills into an agent that does not need them, which costs its whole context on every spawn. A `model` field — a shipped agent runs on the user's account and inherits the session model |
| Hooks | Configuration in `hooks/hooks.json`; the checks themselves in `hooks/scripts/` | — | A hook that auto-approves a tool call |
| Hook scripts | TypeScript or Python from the Common Stack. A non-zero exit blocks the action; the script states a time limit and keeps well inside it | PowerShell on Windows and POSIX `sh` elsewhere, as a matched pair, when the hook must run before any runtime exists | A hook slower than the action it guards. A hook that writes outside the paths it was handed, or reaches the network |
| Other scripts | **None.** Skills and hook scripts are the only executable content in the bundle | A bootstrap script, under the same language rule as hooks, with the reason recorded | A script where a skill is enough |
| Validation | `claude plugin validate <path> --strict`, which checks the manifests, front matter, `hooks/hooks.json` and `.mcp.json`; plus a check that every internal link resolves, which validate does not do | — | Releasing without validation |
| Behaviour tests | **Scenario records**: for each skill, a fixed request and the expected behaviour, in Markdown. Written before the skill is added or its behaviour changed, and run then; re-run on each supported host before a release. Not run per commit | — | "It worked in my session" with no record; a host-specific eval tool as the only record |

**Folder name to check.** At least one host treats a root `rules/` directory as its own
rule location. A plugin storing rule files there MUST confirm no supported host claims the
name.

**Hosts differ** in how they install plugins, how they prompt for approval, and how closely
their model follows instructions. A plugin names the hosts it supports and keeps a scenario
record per host.

Scenario records are integration tests: they need a live host and are not deterministic, so
they are excluded from the default test run.

#### B. Executable — CLI and MCP server

One codebase. The CLI and the MCP server are two front doors onto the same core functions,
which know about neither.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Language | TypeScript on Node.js LTS — `npx` makes it runnable with nothing installed | Python, when the work needs Python libraries; run with `uvx` | A language the target users cannot run without a toolchain |
| MCP SDK (TypeScript) | `@modelcontextprotocol/server` (SDK v2) | `@modelcontextprotocol/sdk` (v1) for an existing server; it receives fixes for at least six months past the v2 release | Framework wrappers adopted before the official SDK proves insufficient |
| MCP SDK (Python) | `mcp` 2.x; the server class is `MCPServer` (FastMCP was its v1 name) | — | `mcp<2` in a new server; the separate `fastmcp` package |
| Transport | **stdio** — local, subprocess-isolated, what an AI coding tool launches | Streamable HTTP, only for a server that must be remote | Legacy HTTP+SSE |
| Tool surface | Few tools, each doing one thing, with descriptions written for a model to choose between | — | Exposing every internal function as a tool |
| Secrets | **None.** An executable that needs a user's credential for another service is decided by ADR before it is built | — | Credentials in the server's config file or its repository |
| Filesystem reach | Only paths the caller passes in | — | Reading or writing outside them without being asked |
| Offline operation | An environment switch that disables all outbound traffic | — | Silent network calls from a tool the user believes is local |
| Testing | pytest or Vitest against the core functions, which are plain code | `pnpm dlx @modelcontextprotocol/inspector@<exact version>` for manual tool checks | Testing only through the host's model |
| Optional heavy dependencies | Declared optional, with the feature degrading and saying so when absent | — | A multi-hundred-megabyte install that every user pays for |

**Why stdio is the default.** An AI coding tool launches the server as a subprocess on the
same machine. There is no port, no origin, and no authorization layer to get wrong, and the
process dies with the client.

**Why the core is separate from both front doors.** The same functions serve the CLI, the
MCP tools, and the tests. Only the adapters know about argument parsing or JSON-RPC — §8
applies here as it does anywhere else.

#### C. Distribution

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Bundle | GitHub repository with `.claude-plugin/marketplace.json` at its root | Listing in a third-party marketplace, in addition | Distributing files by hand |
| Executable | npm for TypeScript, PyPI for Python, runnable with `npx` / `uvx` and no prior install. Published by CI with trusted publishing (OIDC) and no stored token | — | Install instructions that require cloning and building; a long-lived publish token |
| MCP discovery | An entry in the official MCP registry, published by CI with `mcp-publisher` logged in through GitHub OIDC | — | — |
| Client registration | A `setup` command that writes the MCP configuration for whichever clients are installed | Documented manual configuration per client | Editing a client's config without saying what changed |
| Versioning | Semantic Versioning, Git tags, from Conventional Commits. The bundle pins the executable to the exact version released with it, so a published package reaches users only when the marketplace pin moves. The marketplace entry pins the bundle to the release tag and its commit SHA, so users never install from `main` | — | A skill pinned to `latest` or to a version range; a marketplace entry that follows a branch |
| Documentation | README stating the prerequisite, the supported hosts, each host's install command, and the manual fallback | — | Install steps only in a wiki |
| Secrets | None anywhere in the bundle | — | Tokens in plugin files |

**The first npm version.** npm accepts a trusted publisher only for a package that already
exists; PyPI accepts one in advance. The first npm version is therefore published by CI with
a short-lived granular token, which is revoked once trusted publishing is configured.

**Why the marketplace pins a commit.** Every finished task is merged into `main`, so `main`
holds work that has not been released. Pinning the entry to the release tag and its SHA means
a user receives only what was approved for release. A release is the tag and the pin update
together; if the tag's CI fails, the pin is not moved and users keep the previous version.

---

## 6. Hosting

Every Default below permits commercial use, except where its column is personal use (§1).
Free public use follows the work column, except `web-ts`, which takes the personal one.

| Archetype | Default — personal use | Default — work or revenue | Alternative | Notes |
|---|---|---|---|---|
| `web-static` | GitHub Pages when the code may be public; otherwise Cloudflare Workers, static assets only | Cloudflare Workers, static assets only (no Worker script) | Netlify Free | GitHub Pages: public repository on GitHub Free; no response headers or redirect rules. Workers Free: static asset requests free and unlimited; 20,000 files per deployment, 25 MiB per file. Netlify Free: 300 credits/month shared by deploys, bandwidth and requests; every site pauses until the next cycle when they run out |
| `web-python` | As work | Render (free web service) + Neon Free Postgres when the app keeps durable data | Oracle Cloud Always Free; **Streamlit Community Cloud — Track A, personal non-commercial practice only** | Render free: 512 MB RAM, sleeps after 15 min idle, about 1 min to wake. Neon Free: 1 GB and 100 CU-hours a month per project, sleeps after 5 min idle and wakes on the next query |
| `web-ts` | Vercel Hobby + Neon Free Postgres when the app keeps durable data | Render (free web service) + Neon Free Postgres when the app keeps durable data | Oracle Cloud Always Free | Vercel Hobby: 1,000,000 function invocations and 4 hours of active CPU a month; no spin-down. Render: as `web-python`. Cloudflare Workers Free is not listed: see §5.5 |
| `web-api` | As work | Render (free web service — one container serving the frontend and the API) + Neon Free Postgres when the app keeps durable data | Oracle Cloud Always Free | Same limits as `web-python`. One service: one cold start, one draw on the workspace's 750 free instance hours a month. Vercel does not run the one-container shape of §5.6 |
| Desktop | As work | GitHub Releases | — | — |
| Mobile | As work | GitHub Actions build → GitHub Releases (internal) → Google Play | EAS Build, EAS Update — personal non-commercial projects only | EAS Free: 15 Android builds a month, updates to 1,000 monthly active users; commercial projects excluded (§5.7) |
| `agent-plugin` | As work | GitHub repository as the marketplace source; npm or PyPI for an executable; the official MCP registry for a server | — | No hosting service and no account cost. Publishing to npm, PyPI, and the MCP registry is free |

**Cloudflare Workers, not Pages.** Cloudflare directs new projects to Workers static
assets and adds new features only there; Pages keeps working but is no longer the target.
An assets-only Worker has no script, so it serves files the way Pages does, with
`_headers` and `_redirects` supported.

**Vercel — personal and free public use only.** Its Hobby plan is for personal or
non-commercial use (terms of service §4, read 27 December 2026). Vercel can stop a Hobby
project at any time, and a team paused at a limit does not resume by itself, so a free public
service that people come to rely on moves to Render or a paid plan. It is the Default for
`web-ts` in both uses because it does not spin down — Render's free
service takes about a minute to wake, which a non-developer reads as a broken app — and
because it builds Next.js natively. Exceeding a Hobby limit pauses the account's
deployments until the owner acts. Runtime logs are kept for one hour. Hobby deploys
public and private repositories of a personal GitHub account, not private repositories of
an organization.
- Region: functions default to `iad1` (US East); Hobby has one region, set to the Neon
  project's region.
- Deploy: Git deployments are off (`git.deploymentEnabled: false`). CI runs the locked
  Vercel CLI, `vercel deploy --prod`, from the tagged commit's checkout, with a token
  scoped to the one project. A deploy hook deploys a branch, not a tag, so it is not used.
- Database: the `pg` pool is registered with `attachDatabasePool` from
  `@vercel/functions`, inside the database adapter only.
- Migrations: there is no container start, so the human runs them right after the
  backup, in the same sitting, then deploys.
- Moving to the work Default changes the deployment files and the adapter's pool line;
  the data stays in Neon.

**GitHub Pages — personal use, public code only.** Its terms exclude online businesses,
e-commerce and commercial SaaS, and on GitHub Free it serves only public repositories. CI
deploys with `actions/deploy-pages` (`pages: write`, `id-token: write`), so no deploy
token is stored. It cannot set response headers or redirects: the Content-Security-Policy
goes in a `<meta>` tag, which cannot carry `frame-ancestors`, and a renamed page keeps a
stub at its old path. Moving to Cloudflare later adds `_headers`, `_redirects` and
wrangler; the site's address changes. Free public use starts on Cloudflare for that reason:
strangers keep the address, and Cloudflare sets the headers GitHub Pages cannot.

Render's documentation says its free instances are not for production applications.

**Durable data on free hosting.** Render's free web service loses its filesystem on every
restart, redeploy, and spin-down, so a SQLite file or uploaded file kept there is lost.
Render's free Postgres expires 30 days after creation and has no backups. Any backend on
Render's free tier that keeps durable data MUST store it outside Render, in Neon Free
Postgres by default. The app reaches the database only through its connection URL, so
moving to another Postgres changes one environment variable.

Neon was chosen over Supabase Free. Supabase pauses a free project after 7 days of low
activity, and the database stays down until someone restores it by hand from the
dashboard; an internal tool left unused for a week would appear broken. Supabase's bundled
login and file storage would also place user accounts inside one vendor. Neon provides
Postgres only and wakes on its own. Personal apps, often unused for a week, are the case
this hits hardest.

Neon Free's instant restore reaches back 6 hours, capped at 1 GB of change history. It
undoes a mistake noticed the same morning; it is not a backup. An app holding data its
users cannot recreate keeps its own dumps off Neon.

Neon's terms (updated 14 October 2026) and its plans page place no commercial-use
restriction on the Free plan. Neon has no Korean region; the nearest is Singapore
(`aws-ap-southeast-1`), and a project's region cannot be changed after creation. An app
holding personal data records the region in `DECISIONS.md`.

The Neon account is created directly, and its connection string is set in Vercel's
environment variables by hand. The Vercel-managed integration bills through Vercel and
ties the database to the Vercel account, so leaving Vercel would mean moving the data.

**Streamlit Community Cloud.** Its terms prohibit business or commercial use and the
processing of sensitive personal data. It is listed only for personal learning projects
with public data. A work tool, including any public-sector tool, MUST NOT be hosted there.

**Real work data on an outside cloud.** When the PRD records work use at production security
level (`GLOBAL_RULES.md` §11) and the host is an outside cloud, `project-setup` warns that the
institution's security officer has to confirm it first. Every work Default for a web
archetype above is an outside cloud. A public body may use a private cloud only within its
security certification and verification rules, and those are changing: the CSAP certificate
gives way to a single verification by the National Intelligence Service, announced for the
second half of 2027, with the items still to be published and existing certificates honoured
until they expire. None of the hosts above has been checked against either. The warning
applies to a trial run with real data too, whether or not the institution will adopt the app.

**Idle policies.** Free tiers sleep, pause, or reclaim idle resources by design. A project
MUST NOT generate artificial traffic or CPU load to defeat that policy. It breaks silently
when the pinger stops, and it risks the account. If always-on behaviour is a requirement,
choose a host that provides it.

**Platform independence.** Hosting is the single most volatile item in this document —
free-tier terms change yearly. Business logic MUST NOT call hosting-provider-specific APIs.
Deployment configuration lives in its own files and MUST be replaceable without touching
application code. Verify current free-tier terms before starting any new project; do not
trust this table's limits without checking.

---

## 7. Module Stacks

### 7.1 Document Search (RAG) Module

Applies when a shipped product finds passages in documents and answers from them with
sources. Rule file: `module-rag.md`, always copied with `module-ai-api.md`: every model call
— answers, embeddings, reranking — goes through that module, so the model runs in the model
app of §7.3, on an institution's server, or in a hosted service, and never inside this app.

The rule fixes the best known technique for each stage from ingestion to the checked answer,
whether or not one PC runs all of it quickly. The parts below fill those stages.
Every Default was tried before release, as told below; an app replaces one only by its own comparison
and an ADR.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Archetypes | `pc-app-python`; `web-python`, `web-api` for a shared server. One Python engine for both | — | A second engine in TypeScript; `web-static`, `mobile` |
| Models | Through §7.4 | — | A model library inside the app (llama-cpp-python, sentence-transformers, PyTorch); Ollama |
| Document sources | Folders; uploaded files | A document store, web pages, a database, each behind an adapter | — |
| ONNX Runtime | CPU package, for OCR, layout, and the named-entity model | Learned sparse and multi-vector models; onnxruntime-gpu, -openvino or -windowsml for the declared card | Two onnxruntime packages together; PyTorch or Paddle in the shipped app, unless the ADR for Docling or page-image search accepts it |
| HWP 5, HWPX | python-hwpx | hwpkit; syhwp for distribution files | pyhwp (AGPL); pyhwpxlib (PolyForm Noncommercial); hwp-hwpx-parser; helper-hwp; Hancom's automation of Hangul (free for personal non-commercial use only); kordoc or another finished document-reading or search tool as a dependency |
| HWP 3, distribution files (배포용) | rhwp-python converts to HWPX, then python-hwpx | The person saves the file again as HWPX | Leaving such a file out without saying so |
| PDF | pypdfium2 for text, positions and page images; pdfplumber for tables | PyMuPDF, only when the app's whole source is published under the AGPL | PyMuPDF in any other app |
| DOCX, XLSX, PPTX | python-docx, openpyxl, python-pptx | python-calamine, which also reads the old `.xls` | — |
| ODT | Project code: `zipfile` and lxml | — | odfpy — no release since 2020 |
| HTML, CSV | Project code: lxml; `csv` | — | A browser started to render a page |
| Source code | tree-sitter (MIT) with one grammar package per language | tree-sitter-language-pack (MIT) | A parser made of regular expressions |
| Documents to blocks | Our own readers on the libraries above (skill `rag-documents`) | Docling (MIT), by ADR, only when the human names it | A hosted conversion or OCR API |
| OCR | RapidOCR on ONNX Runtime with PaddlePaddle's own Korean recognition model | A vision model behind §7.4, for pages OCR cannot read; Surya's weights are one, only for a personal project | Surya in a project whose use is not personal; EasyOCR and others that need PyTorch |
| Page layout; photographed pages | PaddlePaddle's own PP-DocLayoutV3 and UVDoc grid ONNX models | A later version, once its reading order is checked on two-column pages | — |
| Korean word analysis | kiwipiepy 0.24 or later | lindera with ko-dic | kiwipiepy 0.23.2 or earlier (LGPL); FTS5's default tokenizer on raw Korean |
| Keyword index — PC | SQLite FTS5 over analysed words, plus a `trigram` index | Learned sparse beside it | A search server |
| Keyword index — server | PostgreSQL `tsvector`, `simple` configuration, over the same analysed words | pg_textsearch on a self-run server; lakebase_text on Neon; self-run OpenSearch (Apache-2.0) when PostgreSQL is measured too slow | pg_search (AGPL) |
| Vector index — PC | sqlite-vec, exact version | usearch, when measured search time needs it | A vector database server; sqlite-vss |
| Vector index — server | pgvector | Self-run Qdrant (Apache-2.0) when PostgreSQL is measured too slow | Another vector database |
| Knowledge graph | Tables in the same database | Apache AGE in PostgreSQL (Apache-2.0) | A graph database server (Neo4j's free edition is GPL-3.0); OpenSPG |
| File changes | watchdog, plus a comparison of folder and index at start and daily | watchfiles | Notifications alone |
| Finding personal data | §7.4: patterns, and a Korean named-entity model | — | A detection service |
| Index encryption | None: the operating system's disk encryption | sqlcipher3, by ADR | An encryption scheme written by the project |
| Similar documents | Project code | — | — |
| Orchestration | Project code | LangChain or LlamaIndex, core package only, by ADR | Their hosted integrations |
| Evaluation | Project code inside the app's repository | RAGAS (Apache-2.0) beside it, in development only | A hosted evaluation service; a framework in the shipped app |
| Training (stage S13) | — | sentence-transformers (Apache-2.0) for embedding and reranking models; TRL with PEFT (both Apache-2.0) for answer and search models; in a separate project | A training library in the shipped app; a hosted training service for work documents |

**A small app was built from the rule and the skills, 2026-12-25, Linux, 4 cores, no graphics card.** Models: Qwen3-4B (Q4),
Qwen3-Embedding-0.6B, bge-reranker-v2-m3. 14 documents (HWPX, DOCX, XLSX, PDF, PNG, ZIP, text), 156 chunks, indexed in 108
seconds. 39 of 40 questions right, 22 seconds in the middle; 18 of the 40 were written after the settings. The one miss is a table
in a PDF. Table query 5 of 5, correction loop, agentic search and whole document worked; relations for the graph from the 4B
model were mostly wrong. Deleted text stayed in the SQLite file until `secure_delete` and FTS5's `secure-delete` were both on. A
query instruction for the embedding model changed nothing here. A `llama-server` built without the processor's own instructions
wrote about 1 token a second, the same version built for it about 7: use the developer's release, which picks at run time.

**The parts the small app had left out, tried 2026-12-25 on the same PC.** Small samples; they show that a part works, not how good it is.

| Part | Result |
|---|---|
| Learned sparse and multi-vector, `gpahal/bge-m3-onnx-int8` (MIT, 570 MB, a third party's ONNX of BAAI/bge-m3) | 156 chunks in 19 seconds, both at once. On 27 questions the right passage came first 20 and 21 times, plain vectors 20. Multi-vector takes 29 MB as 8-bit numbers against 0.6 MB for plain vectors |
| Page images, `VAGOsolutions/SauerkrautLM-ColQwen3-1.7b-Turbo-v0.1` (Apache-2.0, 2.8 GB) | 4 seconds a page; the right one of 8 Korean pages came first for 7 of 8 questions. Needs PyTorch: its conversion to ONNX failed |
| Names and addresses | Below, "Named-entity models" |
| Picture descriptions, Qwen3-VL-2B (Q4) on `llama-server` | 8 to 27 seconds a picture. Numbers of a bar chart right as free lines, wrong or missing in a fixed JSON form |
| PostgreSQL 16 with pgvector 0.6.2 | Permission filter and word search work. A filtered `hnsw` search returned 40 of 50 rows; the setting that mends it needs pgvector 0.8 |
| Tuning `multilingual-e5-small` | 18 steps on 70 pairs in 14 seconds on the processor. Shows only that it runs |
| Window (PySide6, no real screen) | Answer, sources and the marked place on the PDF page. Loading the word analyser from a thread stopped the window for about 1.7 seconds; loaded at start, 27 ms |
| MCP, `mcp` 2.4.1 | One read-only search tool listed and called |

Still not tried: a remote server, a graphics card, Search-R1-style training, a real Windows screen.

**Docling and RAGAS, tried 2026-12-25 on Linux.** Docling 2.159.2: 6.1 GB installed with the graphics-card build of PyTorch, models
0.5 GB; three Korean PDFs, 99 to 100% of the words, tables found, 1 to 12 seconds for up to three pages without a graphics card;
no HWP or HWPX; blocks of a DOCX had no position. RAGAS 0.4.4: 627 MB, 94 packages; works with a server on the same PC;
connects to t.explodinggradients.com unless `RAGAS_DO_NOT_TRACK=true`. Both were Prohibited before; the reasons were size and
dependencies, not licence, so they are now a choice.

**Our readers against Docling, 26 December 2026, Linux, 4 cores, no graphics card.** Public Korean documents that exist as HWP or HWPX and as Hancom's
PDF, so the HWP file says what is right: seven real documents (a 35-page work plan, a 74-page project proposal, a press release with 26 tables, an
annual report, exam papers in two columns, a one-page form) and two made from their tables with no or few lines. Docling 2.159.2 with its Defaults, OCR off.

| | First skill code | Docling | Skill `rag-documents` |
|---|---|---|---|
| Pairs of neighbouring table cells found, of 7,985 | 66% (of the documents tried) | 79% | 95% |
| Pairs given that are right | 98% | 89% | 98% |
| Paragraphs whole, in one block, of 1,264 | 52% (as above) | 69% | 95% |
| Boxes to tick in a form, of 180, with the right state | — | Joined to other words in part, no table | 180 |
| Time | — | 492 s | 47 s |
| Ten pages as slightly turned, noisy scans, same Korean OCR model: exact pairs of 1,303 | — | 661 | 1,074; now 1,200 of 1,279 (below) |
| "△" (minus) kept on three scanned pages, of 119 | — | 13 | 109; now 409 of 421 on eleven |

- Tuned on the plan, the press release and the annual report; the proposal and the exam papers were looked at less, and one exam paper came
  at the end: 99.5% of its paragraphs whole, Docling 78%. No document was read by a person cell by cell.
- DOCX, XLSX, PPTX: one made-up file each. Same tables from both; Docling had no footer, speaker notes, comments, chart figures or number formats.
- Left out of the sums: a maths paper whose PDF fonts give wrong letters (both read nonsense) and two forms whose HWP holds invisible or hidden cells.
- The comparison also found two faults in our HWP reader, now mended: form fields (tick boxes) and boxed words in a sentence were missing.
- Not tried: stamps over text, Docling's larger models.

**Scanned tables, second round, 27 December 2026, same PC.** 62 pages of the same documents, turned by up to 0.8 degrees, blurred, with noise and JPEG loss.
Correct: what the PDF reader takes from the original. A pair counts only when both cells are right letter for letter.

| Pages | Before | After | Text after |
|---|---|---|---|
| 25 used while mending: pairs of 2,984 | 76% | 91% | 95% |
| 13 and 12 looked at later: pairs of 2,616 | 58% | 81% | 92% |
| 12 measured last, when the work was done: pairs of 1,357 | 31% | 83% | 95% |

- Largest faults found: a page with a shaded table was tilted by up to 1.8 degrees; thin grey lines were not seen; letters
  set far apart came out in the wrong order; text of two cells ran together; "-", ticks and single letters were passed over.
- The angle is now the one at which the rows of ink part most sharply: right to 0.02 degrees on all 50 pages checked. Time per page did not grow.
- Tried without gain: widening narrow letters before reading. Phone photos (below) stay as they were: 92% of the text, 72% of the pairs.
- OCR as part of every app: about 0.45 GB (OpenCV 173 MB, ONNX Runtime 74, RapidOCR 32, models 175), loaded in 2 to 3 seconds with 0.4 GB of memory, only for a page that needs it.

**Photographed pages and handwriting, 26 December 2026, same PC.** Photos: Real5-OmniDocBench of PaddlePaddle (Apache-2.0), six pages each taken by
phone curved, aslant and in bad light; English, because no Korean set with a free licence and correct answers was found. Korean: two pages of a printed booklet and three handwritten
notes of Korean_Handwritten_Notes_Dataset by HumynLabs (CC-BY-4.0), compared by eye or with a transcript made here. Used for measuring only; no file is in the repository.

| | Reader for scans | With `photo.py` |
|---|---|---|
| 15 upright photos: three-character pieces of the text found, of 26,631 | 83% | 93% |
| The same: pairs of neighbouring table cells, of 2,013 | 28% | 70% |
| Of these, bad light alone, of 671 | 27% | 51% |
| Korean booklet page with a two-column table | No table, columns run together | Table with all rows |

- Three photos of a page on its side: turned rightly, 87% of the text, 18% of the table pairs. Worst cases: crumpled paper in hard shadow, a check list with nearly empty cells.
- Photo or scan was told rightly for all 27 photos and 61 pages of documents. Whether a page is upright is read from OCR itself: PP-LCNet_x1_0_doc_ori, the ready model for
  this, called pages on their side upside down and turned pages with little text wrongly, so it is not used.
- UVDoc_grid_v1_onnx (PaddlePaddle, Apache-2.0, 32 MB, commit 5bc4999) gives the grid, so the photo is pulled flat at full size; UVDoc_onnx gives a finished small picture.
- RapidOCR's own check of each line for "upside down" is off: it turned right lines over. With that and a better test for drawn lines, the scans above went from 1,011 to 1,074.
- Handwriting, letters wrong in three short notes: OCR 25, 64 and 28%; PaddleOCR-VL-1.6 (0.9B, Apache-2.0) through llama-server 25, 45 and 19%, at 6 to 8 minutes a
  page while other work ran on the PC; Qwen3-VL 2B invented text. So OCR stays the Default and the document-reading model a choice. Not tried with a graphics card.

**Searching before indexing is done, 27 December 2026, Linux, 4 cores, no graphics card.** 720 pages of 32 public Korean documents
with 114 questions (`yjoonjang/markers_bm`), and 30 of these questions rewritten by the agent in everyday words that the documents do not use.
Qwen3-Embedding-0.6B (Q8), Kiwi with FTS5, fusion constant 60. A question counts when its one marked page is among the first 8; no
reranker unless named. Preparing: words 6 seconds, vectors 820; reading the files not counted.

| Share of the questions, % | As asked | Everyday words |
|---|---|---|
| Keywords only; vectors only; both | 100; 92; 97 | 53; 57; 70 |
| Only finished documents can be found, 10, 30, 50, 80% done | 10, 30, 50, 78 | 8, 23, 35, 55 |
| Keywords for all, plain fusion with the vectors there are | 89, 41, 53, 80 | 29, 29, 37, 55 |
| The same, a passage without a vector counts its keyword rank twice | 100, 99, 99, 98 | 55, 58, 62, 65 |
| Keywords, with search words added by Qwen3-4B (6 seconds a question) | — | 67 |
| Both, added words, bge-reranker-v2-m3 (Q4) over 30 pages (20 for "as asked", 15 questions); 16 to 21 seconds a question | 100 | 73 |
| Vectors of the first 150 characters of each page only (139 seconds), with keywords | 82 | 67 |
| 30% of the vectors, bge-reranker-v2-m3 over 30 pages, before and after: only finished documents; plain fusion; keyword rank twice | — | 13 to 17; 17 to 67; 60 to 67 |
| Contextual retrieval, Qwen3-4B, 120 easily confused pages, both searches, without and with it; 40 to 70 seconds a page | 100; 100 (42 questions) | 73; 70 |
| Agentic search, Qwen3-4B, up to 4 rounds of 4 pages, against the basic search with 4 and with 8 pages; about 64 seconds a question; it stopped after one search in 29 of 30 | — | 67; 67, 70 |

**Why the model left the app.** An earlier version of this module ran llama-cpp-python in a
child process of the search app. With the model app of §7.3, one copy of a multi-gigabyte
model serves the search app, the document app and a coding agent; the search app needs no C
compiler; and the same code moves to an institution's server by changing an address. What
is given up: the search app alone no longer answers, so its connection screen has to say so.

**Read and tried on 24 December 2026.** On Linux with Python 3.12, all from PyPI. Versions:
syhwp 0.0.8 (MIT), rhwp-python 0.8.1 (MIT), hwp-hwpx-parser 1.0.0 (Apache-2.0), pypdfium2
5.16.0 (BSD-3-Clause and Apache-2.0), pdfplumber 0.11.11 (MIT), python-docx 1.2.0 (MIT),
openpyxl 3.1.5 (MIT), python-pptx 1.0.2 (MIT), RapidOCR 3.10.1 (Apache-2.0), ONNX Runtime
1.32.0 (MIT), kiwipiepy 0.26.0 (Apache-2.0), watchdog 7.1.1 (Apache-2.0), sqlite-vec 0.1.9
(MIT or Apache-2.0), usearch 2.26.6 (Apache-2.0), sqlcipher3 0.7.0. The Defaults and
sqlcipher3 also ran from one PyInstaller build. Windows has not been tried.

**HWP readers.** Measured on 25 December 2026, Linux, Python 3.12, on public sample files of two open-source
repositories (hwplib, rhwp): press releases and notices of Korean public bodies, exam papers, one file per feature.
Share of the text found, in six-character pieces, against the text inside the HWPX file itself:

| | python-hwpx 7.4.0 (Apache-2.0) | hwpkit 1.0.5 (MIT) | syhwp 0.0.8 (MIT) | rhwp-python 0.8.1 (MIT) |
|---|---|---|---|---|
| 24 HWPX files of public bodies | 100% (the measure favours it: same source) | 99.8% | 98.8% | Not comparable: its plain text leaves tables out |
| Words of Hancom's own PDF of the same document, 4 documents | 100% | 100% | 99.5 to 100% | — |
| Merged cells in HWPX | Yes | Not checked | None reported in any file | Not checked |
| Pictures | Place and bytes | Not checked | A marker; most missing in HWPX | Bytes |
| Footnotes, headers, text boxes, hidden comments | Marked as such | Text found, kind not checked | Text without the kind | Text boxes lost |
| Distribution files | Refused | Refused | Read | Converted |
| HWP 3 | Refused | Refused | Refused | Converted |

- The reader `hwp.py` of skill `rag-documents`, built on python-hwpx, then read 304 files (HWPX and HWP 5). In every HWPX file
  among them it returned all the text, and it counts what it could not read.
- rhwp-python's conversion: 16 of 17 HWP 3 files opened, the other has a password. Seven had a twin saved
  as HWP 5: 91 to 99.9% of the text by its own output. Three distribution files: 98 to 100% of what
  syhwp reads; one lost its pictures.
- Its Linux wheel still fails to load (`undefined symbol: FT_Palette_Data_Get`) unless the system's freetype is
  loaded first. It is only needed for old files, in a child process, so a failure there costs those files alone.
- hwp-hwpx-parser mixed control codes into the text and dropped cell merges. helper-hwp installs Playwright,
  pytest and pip as run-time dependencies.
- Windows: not run here.

**Korean words.** SQLite's default tokenizer splits on spaces, so a search for "예산" missed
"예산을". The `trigram` index matches inside words but needs three characters: it missed
"예산" too. Neither replaces word analysis; the trigram index is there for names and codes
the analyser splits wrongly. Kiwi changed its licence from LGPL to Apache-2.0 after 0.23.2.
It took about 4 seconds and 550 MB of memory to load and then analysed about 165,000
characters a second, so it is loaded once, off the GUI thread. ko-dic, the dictionary behind
the Alternative, is Apache-2.0.

**Filtering by permission in sqlite-vec.** A condition on a metadata column inside the `vec0`
query is applied while searching: ten results were asked for and ten permitted ones came
back. The same condition written outside, on the results, returned none. `k` cannot exceed
4,096. Searching 20,000 vectors of 1,024 dimensions took 33 ms, so a personal collection needs
no approximate index.

**OCR models.** RapidOCR's package holds the detection model and a recognition model for
Chinese, Japanese, English and Latin scripts. PP-OCRv6 does not list Korean, so the Korean
recognition model is still PP-OCRv5's; RapidOCR fetches it from a Chinese file host at first
use unless given a path. PaddlePaddle publishes that model and PP-DocLayoutV3 as ONNX itself,
both Apache-2.0, so no third-party conversion is needed. Measured on 25 December 2026 on four pages
of Korean documents with a PDF text to compare (plan, duty table, form, two-column exam paper), as three-character
pieces: 80 to 96% found at 200 dpi, 72 to 95% after tilting the page by 0.8° and adding blur and noise, 59 to
84% at 120 dpi. The recognition model inside RapidOCR's package found 0 to 2%. With PP-DocLayoutV3 in front, the two-column
page went from 69 to 94% of the text in the right order and the plan from 89 to 94%; the one-table form
got slightly worse (84 to 80%). A page took 2 to 4 seconds for OCR alone and up to 18 with layout, on a
small server processor. PP-DocLayoutV4 is newer, but its reading order could not be read from its output as
documented, so it is not the Default. These models ship inside the installer or image, like the named-entity
model of §7.4: they are small, the app works on a PC with no network, and no other app's
folder has to be found.

**Small models and PCs without a graphics card.** Reading the prompt, not writing the answer, is
the long wait there. One published measurement (llama.cpp, processor only, Ryzen 9 7940HS with
DDR5, 26B and 35B mixture-of-experts models, dev.to/ikkun1222, read 25 December 2026) read about
100 tokens a second: 4,000 tokens take 40 seconds, 16,000 almost three minutes. No figure was
found for an ordinary office PC. So the token budget for passages follows the measured reading
speed as well as the context size. A comparison of fixed pipelines with agentic search
(arXiv 2601.07711) found neither better throughout, about 3.3 times the input tokens for the
agentic one, and the fixed pipeline ahead from 4B models upwards on one of its data sets. So
agentic search is on only for answer models that passed the app's own evaluation. The 60 seconds
and 2,000 tokens the rule starts with are chosen, not measured.

**Every technique is in the rule, whatever hardware it needs.** Decided by the user, 25 December 2026:
the rule serves people with a graphics card too, and a project builds in stages and may leave
a technique out. The rule's §4.14 lists them with their needs. Licences read that day in each
project's own repository or on PyPI: Qdrant, OpenSearch, Apache AGE, sentence-transformers, TRL,
PEFT, Search-R1 Apache-2.0; onnxruntime-gpu 1.32.0, -openvino 1.24.1, -windowsml 1.30.1 MIT.
onnxruntime-directml is not named: its last release was in March 2026, and Microsoft's Windows ML page
calls DirectML legacy. In sqlite-vec 0.1.9 a 1-bit first pass over 5,000 made-up vectors, then
ordering 200 candidates by the full vectors, returned the same ten results as exact search. The
graphics-card packages are untried here; the other parts were tried on small samples only (§7.1); the
"light" and "heavy" notes of the rule are judgement, not measurement, so the rule lets no app
refuse a technique by them: the app measures a sample and the user decides. Reinforcement learning
of a search policy is published for 3B and 7B models (Search-R1, arXiv 2503.09516).

**PyMuPDF and Surya.** Read in their repositories on 25 December 2026. PyMuPDF is AGPL-3.0 or a paid
licence: an app that includes it must offer its own whole source under the AGPL to everyone who
gets the app or uses it over a network. pypdfium2 and pdfplumber cover text, positions, page
images and tables under permissive licences. Surya's code is Apache-2.0, but its model weights
are free only for research, personal use and startups under 5 million dollars; the weights'
licence also passes its terms on to the output and lets the licensor restrict use remotely. RapidOCR
with the Korean model takes its place, and a vision model behind §7.4 takes the hard pages; how they
compare with Surya on Korean documents has not been measured. So both are Alternatives by purpose:
PyMuPDF for an app published under the AGPL, Surya for a personal project. Publishing the source
does not free Surya. Its package starts a server and downloads the weights by itself, so the
app uses the published GGUF weights through the model server instead; not tried here.

**Source code.** tree-sitter 0.27.0 with the Python and Java grammars found functions with
their class and line numbers, calls with the function they stand in, and still read a file
with a syntax error (Linux, 25 December 2026).

**Late chunking is an Alternative.** It needs one vector per token, which `llama-server` gives
only on `/embeddings` with pooling off. The agreement between apps (§7.3) promises
`/v1/embeddings`, which refuses that setting. Adding a short context to each chunk before
embedding works with every server.

**Answering from a whole document uses the server's memory, and the disk only by choice.** `llama-server` can write
a prompt's computed state to disk, but that is the document in another form, so §7.3 keeps the option off until
the person switches it on. Tried on 25 December 2026 (Linux, 0.5B model, 3,952 tokens): after a restart the first word took 21
seconds, and 1 second with the saved state (48 MB); a cut-off file is refused and the document read again; a file
name with `..` is refused; it works with `--no-slots`. `--cache-disk` does the same by itself, but is experimental and one
document's part cannot be deleted. Keeping the document first and unchanged in the prompt lets the server
reuse its state while it stays in memory.

**Named-entity models.** Candidates read on 24 December 2026, each published as ONNX by its
own developer under Apache-2.0 with KoELECTRA underneath: `1T/veil-pii-ko-lite` (143 MB; on
real Korean conversations its author reports F1 0.93), `locon-team/ko-pii-mask-base` (108 MB;
its author reports 22% of real utterances with something missed) and
`chungryeung/korean-pii-koelectra-small-ner-komask` (15 MB; trained and measured on synthetic
text only). All figures are the authors' own. Names written with spaces ("홍 길 동"), common in
official documents, cost the first one 61 points, so spacing is normalised first. None is a
Default: the first project that needs one compares them on its evaluation documents.
Tried on 25 December 2026 with 35 made-up names and addresses in official sentences and 15 sentences without any: the first
found 33 whole with no false mark, the other two 29 each, the last with two false marks; 3 to 11 ms a sentence. What the first
missed were "홍길동", the usual specimen name, and "김 과장". `tokenizers` 1.0 no longer returns character positions, so 0.23 is used.

**PostgreSQL ranking.** `ts_rank_cd` is not BM25. pg_textsearch (PostgreSQL licence) adds BM25 but
Neon does not offer it; Neon retired pg_search in September 2026 and offers its own
lakebase_text. The fusion step uses ranks, not scores, which softens the difference.

**Index encryption.** sqlcipher3 loaded sqlite-vec, built FTS5 tables and worked under
SQLAlchemy. It stays an Alternative because it brings its own SQLite and a key whose loss
loses the index, and an index can be rebuilt from the documents.

**What the network guard does not cover.** The guard of §7.4 is Python code. A parser or an ONNX
file's loader exploited by a crafted document runs with the user's permissions, and a child
process is not a sandbox. Against that, the protection is a PC with no network.

### 7.2 Deployment Module

| Target | Mechanism |
|---|---|
| Web | GitHub Actions → the host's deploy CLI, deploy hook, or Pages deployment |
| Desktop | GitHub Actions matrix build → GitHub Releases |
| Mobile | GitHub Actions build → GitHub Releases, then Google Play |
| Versioning | Semantic Versioning, Git tags, generated from Conventional Commits |

Release artifacts MUST be produced by CI, never from a developer's machine.

Applies to every project from its first GitHub Actions workflow, not only to projects that
release: a workflow that only runs tests still executes third-party code with a token.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Action references | Full commit SHA in `uses:`, the release tag as a trailing comment; repository policy "Require actions to be pinned to a full-length commit SHA" on | Workflow lockfile (`.github/workflows/actions.lock`, `gh actions-lock`) | Tags, branches, short SHAs |
| Action updates | Dependabot, `github-actions` ecosystem, with a cooldown | — | Auto-merging update PRs |
| Workflow check | zizmor, offline audits, pinned version | — | — |
| Dependency vulnerability scan | osv-scanner over the lockfiles on every push and pull request and at the start of a release; a finding fails the job | `uv audit` + `pnpm audit`, once `uv audit` is stable | `continue-on-error` on the scan; an ignore without a reason and an expiry |
| SBOM | Production level: Syft over the tagged checkout, CycloneDX JSON attached to the release | — | — |
| Secret scan | Gitleaks CLI, tagged release binary, version and SHA-256 in `DECISIONS.md` | Betterleaks | gitleaks-action |
| Backup encryption | age, tagged release binary, version and SHA-256 in `DECISIONS.md`; CI holds only the recipient public key | — | A passphrase or private key stored as a CI secret |
| Release record | GitHub Release, immutable: drafted by CI with assets and `SHA256SUMS`, published by CI once its installer has passed on another computer | — | Assets added or replaced after publish |
| Versioning | SemVer from Conventional Commits; the agent proposes the version, the human approves | — | semantic-release and any tool that tags or publishes on merge |

**Why age for backups.** A backup job encrypts with a public key only, so neither CI nor
the backup store holds anything that can decrypt; the private key stays with the human.
age (BSD-3-Clause) is a single binary with no keyring or configuration, and it streams, so
a dump never has to be written to disk as plaintext on the human's machine.

**Why SHAs and not the lockfile.** Workflow lockfiles became generally available on all
plans, Free included, on 28 October 2026, and they also pin the actions an action calls.
They were two weeks old when this was written, and the `gh actions-lock` extension was at
0.x. SHA pinning works everywhere today and the repository policy enforces it. Reconsider
when the lockfile has a stable extension and a year of use.

**Why Gitleaks with Betterleaks as the alternative.** Gitleaks' CLI is MIT, but
gitleaks-action is not: since v2 it carries its own licence and needs a key for
organization-owned repositories, so CI runs the CLI binary directly. In March 2026
Gitleaks' original author said he no longer fully controls the project and started
Betterleaks, which reads Gitleaks configuration unchanged and is actively developed but
was planning a v2 with CLI and configuration changes. Gitleaks was chosen for stability;
switching changes one CI step.

**GitHub Free and private repositories.** Environments, environment secrets, deployment
protection rules and rulesets are available only in public repositories on GitHub Free.
In a private Free repository every secret is a repository secret, readable by any workflow
any pusher writes; the deployment module's rule follows from that. Immutable releases
carry no plan restriction in GitHub Docs.

**`pull_request_target`.** GitHub blocks it by default in public repositories from
2 December 2026 because it runs with the base repository's secrets. It is prohibited here
regardless of visibility.

### 7.3 Local Model Module

Applies when a `pc-app-python` product serves open-weight models to other programs on the
same PC. Two rule files, always copied together: `module-model-fetch.md` gets a model onto
the PC, `module-ai-local.md` runs and serves it. A program that only *calls* the server does
not use them.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Archetype | `pc-app-python`, one installer, one window; download and serving in separate processes | — | Two products; a command-line interface; a local web page |
| Model runtime | llama.cpp `llama-server`, official release, CPU build, bundled, one process per model | The official Vulkan or CUDA build | Ollama, LM Studio; vLLM; `llama-server` router mode; a runtime that updates itself |
| Address and key | `127.0.0.1`, fixed port per role, one key per installation in a key file | — | Any other address; a new port or key at every launch; a key on the command line |
| Connection for callers | `endpoint.json` and `api-key` in one per-user folder | — | A caller guessing a port; a copy of the key in the caller's settings |
| Hub client | `huggingface_hub`, exact version, `hf-xet` off | An HTTP client on the Hub API | `git lfs`, `snapshot_download`, a runtime's download option, a mirror |
| Model source | The model's own developer, commit and SHA-256 pinned in a catalog shipped with the app | — | Re-uploaders and third-party quantisers; ranking by downloads |
| Model formats | GGUF; ONNX for OCR and layout models | safetensors | Pickle-based weights; anything that runs code on load |
| Offline PC | One bundle file made by the same app on another PC, checked against the catalog inside the app | — | Watching folders or USB drives; pairing two PCs |

**Why `llama-server`.** This module exists to let other programs use the model, and what
they all speak is HTTP. One server also means one copy of a multi-gigabyte model in memory
instead of one per app.

**Why fixed ports and a lasting key.** A coding agent's configuration names an address and a
key. If either changed at each launch, the connection would break each time the model app
restarted. The key file is readable by the user only, so an account that isolates an
agent's commands cannot read it. A program running as the same user can; that is accepted.

**Why the option list is closed.** Checked on 22 December 2026 in the server's documentation
and source: it can run shell commands and edit files (`--tools`, `--agent`), start other
programs (MCP), fetch web addresses named in a request when an image model is loaded, keep
prompts on disk, and take nearly every option from an environment variable. Its default CORS
setting reflects any origin. Upstream's security policy does not cover the router, MCP, the
built-in page, or features marked experimental. So the app passes a fixed list and an empty
environment.

**Why the runtime needs its own advisory check.** The scan of §7.2 reads lockfiles, and this
is a binary. In 2026 the server had a use-after-free reachable by a request
(CVE-2026-107183, fixed in build b11393) and one in the idle-sleep option (CVE-2026-43631).
Later flaws were fixed in b11972 (a crafted GGUF file could run code, CVE-2026-126975) and
b12604 (CVE-2026-137057), so no build older than b12604 is acceptable, and the check is
repeated before every release.

**Why a hash is not enough for GGUF.** The chat template inside the file is a small program
that shapes every prompt. An altered template leaves the weights intact and passes a hash
check when the altered file is what was published. Hence three layers: the developer's own
file only, comparison with the developer's original template, and
`--chat-template-file` at run time, which replaces the template in the file. Recent
llama.cpp refuses repeated or NUL-bearing keys; the app checks anyway, so that an older or
different runtime makes no difference. A backdoor trained into the weights passes all
three; trial questions before a release and a PC with no network are what remains.

**Why `hf-xet` is off.** `huggingface_hub` installs it by default and transfers through it. It is
native code, so a network guard written in Python does not see its connections, and it uses
hosts of its own. With it off, downloads go through the library's Python HTTP client, which
reads the operating system's certificate store and lets the app check every request and
redirect. The cost is speed on very large files.

**Hosts.** The Hub publishes no fixed list of download hosts, and has changed them without
notice. The app records the ones it uses and says "update the app" when a new one appears.

**Download counts.** The Hub's `downloads` value covers 30 days and includes automatic requests,
`HEAD` among them. It can be shown for reference and says nothing about quality in Korean.

**Published hashes.** The Hub shows the SHA-256 of each large file on the file's page and
returns the same value through its API. The catalog copies it at a pinned commit when an
entry is written, so a later replacement no longer matches.

**OpenCode.** Its current documentation supports `{file:path}` in the configuration, so the key
stays in its own file, and it still reads the earlier configuration format. The switches,
read on 22 December 2026 from the published packages 1.19.6 and 2.6.6: sharing is
`"share": "disabled"` in both; the update check is `"autoupdate": false` in 1.x and
`"update": "disable"` in 2.x; the model list download is the environment variable
`OPENCODE_DISABLE_MODELS_FETCH=1` in both, and the 2.x documentation does not mention it.
The first project confirms them again for the version it tests.

### 7.4 Model Calling Module

Applies when a shipped product calls a model server over HTTP. Rule file:
`module-ai-api.md`. The server may be the model app of §7.3 on the same PC, an institution's
internal server, or a hosted service; the product changes between them by settings.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Archetypes | `web-python`, `web-ts`, `web-api`, `pc-app-python`, `pc-app-electron`; `agent-plugin` when its own server calls a model | — | `web-static`, `mobile`: no server to hold the key |
| API | OpenAI-compatible `chat/completions`, `embeddings`, `models`; `rerank` in `llama-server`'s format | A provider's native API behind the same port | — |
| Client — Python | `httpx2` | The `openai` package with its defaults overridden | `litellm` and other multi-provider wrappers; `requests`, `aiohttp` |
| Client — TypeScript | Node's built-in `fetch` | The `openai` package with its defaults overridden; `undici` for waits over 300 seconds | `axios`; the `ai` package; any client in browser or renderer code |
| Provider | None; chosen by the project's ADR | — | A paid service as a default; a plan that trains on inputs, for anything but public data |
| Connection, PC apps | Automatic, through the model app's two files | Entered by the user, key in the OS credential store | A copy of the model app's key |
| Tool protocol | Project-owned functions | A fixed list of MCP servers | Servers added by a user, a document or a model |
| Personal data | Patterns, a failed check digit never clearing a match; a Korean named-entity model on the same machine | — | A detection service over the network |
| Evaluation | Project-owned code | — | An evaluation framework or hosted service |
| Blocking the network in tests | `pytest-socket`; in Vitest, a setup file that patches Node's sockets | — | Tests that call a real model by default |

**Why no default provider.** Any choice of a paid service would break the free-first rule, and
which service an institution may use is the institution's decision. The address is a
setting, so the rule needs none.

**Why chat completions and not the newer Responses API.** Read on 23 December 2026: OpenAI
recommends Responses for new projects and says Chat Completions remains supported, with no end
date. `llama-server`, vLLM and Gemini's compatible endpoint all speak chat completions, and
it is what the connection to the model app promises (§7.3).

**Why "compatible" is not trusted.** Read on 23 December 2026. Anthropic calls its compatible
endpoint a means to test and compare, not a production solution for most uses; it ignores
the `strict` flag of tools and most unknown fields. Google's is marked beta. vLLM's `--api-key`
guards only some paths. So the app checks every answer itself, and a project that depends on
one provider's feature may use that provider's native API behind the same port.

**Why a plain HTTP client.** Four request shapes are needed, one of which — reranking — no
OpenAI library covers. Read in the source of `openai` 3.76.1 (Python) and 7.82.1 (npm): two
automatic retries, a ten-minute timeout, and an address, extra headers and a key taken from
environment variables; the Python client also follows redirects. Each is a problem for an
app that must bound cost and know where its text goes. The cost of the choice is a short
stream parser the project owns.

**Why `httpx2`.** It continues `httpx` under Pydantic's maintenance, BSD-3-Clause, because
`httpx` had slowed; `openai` and `huggingface_hub` have moved to it, and Starlette supports
it. It checks certificates against the operating system's store, which an institution's
HTTPS inspection needs; `httpx` 0.29 still depends on `certifi`. In a slim container the
operating system's certificate package has to be installed. Version read: 2.18.1.

**What a server does, tested.** `llama-server`, built from its main branch on 23 December 2026
with a random-weight model: an output schema is enforced, but an answer cut by the token limit
comes back with status 200, broken JSON and `finish_reason: "length"`; any model name is
accepted; `tool_choice: "required"` can return no tool call; a long prompt returns 400 with
the type `exceed_context_size_error`; usage arrives in the last stream piece when
`stream_options.include_usage` is set; closing the connection stops the generation. When
tools are present the server adds a hint of its own to the last user message unless
`prompt_hints` is off.

**Why the ledger reserves first.** Adding up usage after each call lets many requests at once
pass the limit together, and a call that times out may still be charged.

**Blocking tests.** Tested on 23 December 2026. `pytest-socket` 0.8.1 with `--disable-socket` breaks
FastAPI's `TestClient`; with `--allow-hosts=127.0.0.1,::1` the client works and an outside
address is refused, though a name lookup is not. In Vitest 5, replacing
`net.Socket.prototype.connect` stopped `fetch`, `undici`, `http`, `https`, `http2`, `tls` and
`net`.

### 7.5 Document Writing Module

Applies when a shipped product writes document files. Rule file: `module-docgen.md`, always
copied with `module-ai-api.md`, and with `module-rag.md` when material comes from files or a
search.

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Archetypes | `pc-app-python`, `web-python`, `web-api` | — | A second engine in TypeScript |
| Who writes the file | Code, from a typed manuscript the model wrote | — | A model that writes XML or layout |
| HWPX: write, fill, edit | python-hwpx (Apache-2.0) | Project code: `zipfile`, lxml | pyhwpxlib except for personal use (PolyForm Noncommercial); Hancom's automation of Hangul (free for personal non-commercial use only); python-hwpx-automation, korean-report-hwpx or kordoc as a dependency |
| `.hwp` output | None | python-hwpx's writer, experimental | — |
| `.hwp` input | The person saves it as HWPX | python-hwpx's conversion, losses shown | A silent conversion |
| DOCX | python-docx (MIT) | docxtpl (LGPL-2.1) with Jinja's sandbox | docxtpl without it |
| Markdown, ODT | Project code | odfdo for ODT (Apache-2.0) | odfpy (last release 2020) |
| PDF | Exported by the person | rhwp-python, marked as a preview | A PDF presented as the true pages |
| Page count | python-hwpx's estimate | rhwp-python | — |
| Preview | rhwp-python (MIT), optional | LibreOffice with a HWPX extension on the person's PC; an outside service where the document may leave | — |
| Charts | A table instead | A native Hangul chart; matplotlib; Qt Charts or Qt Graphs in a GPL app | — |
| Korean spelling | Project code with a word list | A model as proof-reader; a local checker whose licence allows the use; a website's checker where the document may leave | — |

**Why the model never touches the file.** Decided 20 December 2026 from a published talk: a 9B
model asked for whole HWPX files failed in all 18 trials, and succeeded once it wrote only the
text (not reproduced here). The format is the same every time, so code owns it.

**Why python-hwpx and not project code.** Read and run on 25 December 2026, version 7.4.0, Linux,
Python 3.12 and 3.13. Its licence is Apache-2.0 in its package and `lxml` is its only dependency. Hangul
refuses files for reasons no specification lists — stale line positions, definitions out of
order, a table higher than the page — and the library carries those lessons. Its author reports
opening 1,352 patched files in Hangul 2024 on Windows; that was not repeated here. On 26 December 2026
the three samples of `test/hangul/` were opened in Hangul 2020 by a person: all correct (12-column table, an
80-row table over several pages with its heading row repeated, a filled form), after a notice that they were made in
a newer version. The library's empty document is marked 5.1.1.0 (Hangul 2024); Hangul 2020 writes 5.1.0.1. Tried here:
slots split over runs, copying sample paragraphs and tables, 200-row tables that flow, filling
fields with the other parts unchanged, removing author and preview, and a PyInstaller build, for
which it brings its own hook. Two things to guard against were found. It asks pypi.org for a newer
version when imported, once a day, unless `HWPX_NO_UPDATE_CHECK=1` is set. And its validation passed
a table two and a half times as wide as the text area. It had 91 releases by that day and one main author,
so the version is pinned and the writer sits behind a port; the fallback is project code, or the
last version kept as a fork.

**Finished tools.** korean-report-hwpx (Upstage, MIT) and python-hwpx-automation (same author as the
engine) do much of this module's job. As dependencies they would take the decisions the app has to
prove, like kordoc in §7.1. Their documentation was read; nothing was copied. They are no measure of quality either:
a document is held against its own facts and the organization's form, never against another tool's output.

**Hancom's automation of Hangul** would give the exact page count and Hangul's own PDF. Hancom's developer page
(developer.hancom.com/hwpautomation, read 26 December 2026) allows free use to individuals for non-commercial purposes;
anything else needs a licence of its own, with no price shown. So it fails the rule on free parts for work and
public institutions, and it runs only on Windows with Hangul installed. The person does these two steps in Hangul.

**pyhwpxlib** changed its licence from BSL 1.1 to PolyForm Noncommercial (PyPI, version 0.20.1). Its text
permits use by a government institution, but a company that receives the app is not covered,
so it stays out of everything but personal use.

**Preview.** rhwp-python 0.8.1 drew a produced file and counted the same number of pages as python-hwpx's
estimate in two documents (8 and 2 pages). Neither was compared with Hangul. Its Linux wheel loads only with
the system's freetype preloaded (§7.1), and with no matching font it drew blanks where the Korean
text stood, with no error. So it is optional and checked before use.

**Figures filled in by code.** One study (arXiv 2608.25336) bound every number to a record and let the
model write only the prose: harmful invented statistics fell from 5.9% in free writing to none in
its second data set. The method fits official documents, where a wrong amount is the worst error. So
every figure is still held against a record by code. Letting the model write only slots was compared here with
three small models and lost: see "Measured with small models".

**Schema or free writing first.** One study found small models much better when they wrote freely and
converted afterwards (arXiv 2603.03305: 1B, arithmetic, 15% to 39%); another found that a forced schema raised
correct content too (arXiv 2609.23742, 14 small tasks). Neither is about long Korean text. Here writing freely
first took half as long again and left facts out.

**Measured with small models** (25 December 2026; 4 processor cores, no graphics card, llama.cpp; Qwen3.5 4B and 9B and
Gemma 4 E4B, 4-bit, all Apache-2.0; made-up Korean reports of 13 to 19 facts; read by an AI, so a direction and not a
statistic):

| Way | What happened |
|---|---|
| Raw notes, whole document in one call (4B, 4 documents) | 7 to 12 figures that did not belong in each; missing budget and end date marked in none |
| Fact list, whole document in one call | 4B: none of 6 usable. Gemma: one of 12 left a fact out, and missing values stood under a wrong name or were not marked |
| Free writing, then a schema (4B) | 160 seconds against about 90; facts left out |
| Part by part with slots, digits forbidden | Figures right, sentences broken: "243건년 고장 신고"; 9B wrote nonsense for a whole part |
| Part by part, compared by code, failed parts sent back | Every figure right and every gap marked in all 60 documents. Read closely, 4B put right figures into wrong sentences: a monthly average called a daily one, a rate called a share of the budget |
| The same, with checks for such words and a second look at the meaning | The look found most of the rest: causes the facts do not hold, one count called another. On 18 chosen sentences Gemma found 7 of 8 wrong ones and doubted none of 10 right ones; 4B found 5 and doubted 2. 9B passed two invented effects of its own |

Reading notes: asked for all facts, small models ran on until the limit; asked for the kind's own names, passage by passage, Gemma got 59 of 61
values from four made-up memos after empty names were asked once more (56 before), and two were incomplete.

Missing values: small models dropped the mark or wrote "[확인 필요: 이름]", so code writes that sentence. A page and a half took
Gemma 1 to 2 minutes to write and 1.5 to 2.5 to look over; 4B 4 to 7 in all; 9B 5 to 10. Of the small ones Gemma wrote and judged
best here. The rules name no model.

Larger Gemma 4 models, 26 December 2026, same processor, 15 GB of memory, one report each and 30 new sentences (14 wrong, 16
right); one run, so a direction:

| Model (4-bit, developer's QAT file) | Write one report | Look it over | Wrong sentences found | Right ones doubted |
|---|---|---|---|---|
| E4B, 5 GB | 68 s | 106 s | 14 of 14 | 1 of 16 |
| 12B, 6.7 GB | 133 s | 139 s | 14 of 14 | 1 of 16 |
| 26B A4B, 14 GB | 122 s | 125 s | 14 of 14 | 0 of 16 |

The larger ones wrote smoother, more connected sentences, and each made one that the facts do not hold ("후원금을 포함하여 집행"),
which its own look marked. 26B did not start with default settings on 15 GB (out of memory) and ran with
`--no-repack`, so 32 GB is the comfortable size. 31B was not run: 17.5 GB and dense. On this kind of PC the larger
models double the time for little; with a graphics card or more memory they are worth a try. Smaller steps and
checks by code did more than size.

**Style examples** help structured writing more than free prose, and more examples add little
(arXiv 2509.14543). Hence three to start with.

**Official form.** Read on 25 December 2026. Regulation on administrative work (in force 2 October 2026), as given by two
law sites: article 5 asks for an open format with summary and keywords; article 7 for Arabic numerals, dates with full stops and
24-hour time. The enforcement rule's articles 2 and 4 give the item marks, money in words, "붙임" and
"끝.". The Ministry's press release of 24 August 2026 (mois.go.kr) names two principles for its
reports: tables and pictures with title and number above and simple merges; and full sentences, item marks
Ⅰ., 1., 가., 1), 가), no decoration. News reports of May 2026 say that only open formats may be attached in the 온나라
document systems from 18 May. The ministry's full guideline was not found in public.

---

## 8. Cross-Cutting Architecture Requirements

Business logic MUST NOT directly import or reference:

- SQLite, PostgreSQL, D1, or any database driver
- sqlite-vec, or any vector store or its client
- `llama-server`, ONNX Runtime, or any model runtime or provider SDK
- Any hosting or cloud provider SDK
- Any web framework, GUI framework, or UI library

Each goes through an application-owned interface. Replacing any of them MUST be confined
to adapter code. If it is not, the boundary has failed, and fixing it is part of the
change rather than a follow-up task.

---

## 9. Installation Checklist

This section lists **what must exist** on a machine for each archetype. It does not explain
how to install anything — that belongs to `manuals/`. Treat it as the completeness check
for the archetypes: an item an archetype needs that this section does not list is a defect
in this document. A project that replaces an entry, or has no archetype, lists its own
prerequisites in `README.md` (`GLOBAL_RULES.md` §9).

Scope note: this is the target stack. Everything the archetype will ever need through its
final deployed state is listed, including items only needed at release time.

### 9.1 Base — required for every archetype

| Requirement | Scope | Note |
|---|---|---|
| Git | System | On Windows, Git for Windows: Claude Code and OpenCode run their commands in its Git Bash |
| GitHub account | Account | Free. Public repo required for GitHub Pages |
| GitHub CLI (`gh`) | System | Releases, PRs, workflow runs from the terminal |
| VS Code | System | — |
| Coding agent, one or more | System | One of the supported agents, at the version that passed (§4.3). Each carries its own account |
| Node.js LTS | System — Windows; Linux and macOS when a chosen agent needs it | Runs `srt`, the agents installed from npm, and Antigravity's hook. It is not a project's Node.js, which pnpm installs (§3) |
| `srt` | System — Claude Code on Windows, OpenCode on every OS | The fence (§4.3). On Windows its installation needs administrator rights once and creates a separate account and firewall filters |
| Shell wrapper | System — Windows, Claude Code and OpenCode | Compiled on the PC by the install script |
| PowerShell 7 | System — Windows, Copilot | From the release archive, SHA-256 checked. winget's package is MSIX, which a PC-wide install refused |
| bubblewrap | System — Linux | The fence of Claude Code, OpenCode, Codex and Copilot |
| socat | System — Linux, Claude Code and OpenCode | Carries the fence's network traffic |
| ripgrep | System — Linux, OpenCode | `srt` uses it |
| slirp4netns, iptables | System — Linux, Copilot | Its fence uses them when network access is allowed. `/dev/net/tun` must also be open to a standard user, or Copilot does not start |
| uv | System | Required even for TypeScript-only projects. Its Python goes in a PC-wide folder and its cache inside the project, or a fenced command cannot open them |
| pre-commit | Tool (`uv tool install`) | — |

**Why uv is in the base list.** pre-commit is a Python application. Even a project with no
Python code needs a Python tool runner to install the hooks, and uv provides that without
a separate Python installation.

**Windows: installed for the whole PC.** The fence cannot open the user's folder, so a tool a
fenced command runs MUST be installed for all users, not per user. VS Code and Antigravity
run outside the fence, so a per-user install of those works. Projects sit outside
`C:\Users` (§4.3).

**Windows: launching.** npm's `.ps1` launchers are blocked by the default execution policy.
Shortcuts and instructions call the `.cmd` or the executable.

**A network that inspects HTTPS.** Each tool is made to trust the operating system's
certificate store; verification is never turned off. uv does so by default on Windows and
macOS from 0.14, and so does pnpm 12; uv on Linux needs `UV_SYSTEM_CERTS=true`, and Node.js
programs need `--use-system-ca`.

### 9.2 PC App — Python

| Requirement | Scope | Note |
|---|---|---|
| Python 3.12+ | Managed by uv | No separate installer needed |
| PySide6 | Project dependency | Bundles the Qt runtime **and** the Qt tools (`pyside6-designer`, `pyside6-uic`, `pyside6-rcc`). No separate Qt installation |
| PyInstaller | Project `build` group, locked | Installed by `uv sync --group build`. Ships its launcher prebuilt, so no C compiler |
| binutils | System — Linux only | PyInstaller stops without `objdump` and `objcopy` |
| C toolchain | System — only with a dependency that has no prebuilt wheel for the target OS, or the Nuitka Alternative | Windows: MSVC Build Tools. macOS: Xcode Command Line Tools. Linux: build-essential |
| Inno Setup | System — Windows only | Installer packaging |
| Qt runtime libraries | System — Linux only | `libxcb-cursor0`, `libxcb-icccm4`, `libxcb-keysyms1`, `libxkbcommon-x11-0`, `libegl1`, `libgl1`; absent on minimal distros and server images. Qt does not open a window without them. PyInstaller copies the `xcb` and `xkb` ones from the build machine into the app, so they must be there **before** the build; `libegl1` and `libgl1` stay with the user's system |
| `appimagetool` and the AppImage runtime | System — Linux only | Tagged release of `appimagetool`, plus the runtime from a dated release passed with `--runtime-file`; versions and SHA-256 of both recorded in `DECISIONS.md`. Not needed if the project ships `.tar.gz` |

Nothing in `uv sync` reveals that a system item is missing. A missing Qt library only shows
as a `Library not found` warning in the build log, and then as an app that does not open on
another PC.

### 9.3 PC App — Electron

| Requirement | Scope | Note |
|---|---|---|
| pnpm | System — standalone | Installed first. Exact version in `packageManager` |
| Node.js LTS | Installed by pnpm | Version in `devEngines.runtime`. No separate Node installer |
| C toolchain | System — only when better-sqlite3 has no prebuilt binary for the platform | better-sqlite3 13+ ships N-API prebuilds. A source build needs Windows: MSVC Build Tools + Python. macOS: Xcode Command Line Tools. Linux: build-essential |
| Chromium for renderer tests | Project (`pnpm exec playwright install chromium`) | Downloaded once. Whole-app tests drive the Electron binary itself and need no browser |
| Code signing certificate | Account — paid, optional | Unsigned Windows builds trigger SmartScreen warnings; unsigned macOS builds require a Gatekeeper override. Defer until distribution matters |

Cross-building installers for another OS is **not** supported practice here. Use a GitHub
Actions matrix with real runners per OS instead of Wine or equivalents.

### 9.4 Web — Static

| Requirement | Scope | Note |
|---|---|---|
| pnpm | System — standalone | Installed first. Exact version in `packageManager` |
| Node.js LTS | Installed by pnpm | Version in `devEngines.runtime`. No separate Node installer |
| wrangler | Project dependency — Cloudflare hosting only | Cloudflare deploys and local preview |
| Chromium for tests | Project (`pnpm exec playwright install chromium`) | Downloaded once; tests then run offline |
| Cloudflare account | Account — Cloudflare hosting only | Free. GitHub Pages needs nothing beyond the GitHub account |

### 9.5 Web — Python

| Requirement | Scope | Note |
|---|---|---|
| Python 3.12+ | Managed by uv | — |
| Tailwind standalone CLI | System — Track B only | A single binary, pinned to a tagged v4 release. Keeps Node out of this archetype entirely |
| Docker or Podman | System — optional | Local parity with the deployed container |
| htmx | Vendored file — Track B only | Version and checksum recorded in `DECISIONS.md` |
| Render account | Account | Free tier sleeps after idle |
| Neon account | Account — only when the app keeps durable data | Free, no card. Region is fixed at creation (§6) |
| Streamlit Community Cloud account | Account — Track A, personal practice only | Free, non-commercial (§6) |
| OIDC client registration | Account — Track A with login | Google, Microsoft or another provider; client ID and secret kept out of Git |
| PostgreSQL client tools (`pg_dump`, `psql`) | System — PostgreSQL projects only | Major version the same as the server's: an older `pg_dump` refuses to run, and what a newer one writes may not restore into that server |

No Node.js in the project. If a project in this archetype reaches for npm, it has outgrown the archetype
and should move to `web-ts` or `web-api`.

### 9.6 Web — TypeScript

| Requirement | Scope | Note |
|---|---|---|
| pnpm | System — standalone | Installed first. Exact version in `packageManager` |
| Node.js LTS | Installed by pnpm | Version in `devEngines.runtime`. No separate Node installer |
| PGlite | Project dependency | The development and test database. No PostgreSQL install |
| Chromium for tests | Project (`pnpm exec playwright install chromium`) | Downloaded once; tests then run offline |
| Docker or Podman | System — optional | Local parity with the deployed container |
| Render account | Account — work or revenue use; Python web apps of any use | Free tier sleeps after idle |
| Vercel account | Account — personal or free public use | Hobby, non-commercial only (§6) |
| Neon account | Account — only when the app keeps durable data | Free, no card. Region is fixed at creation (§6) |
| PostgreSQL client tools (`pg_dump`, `psql`) | System — only when the app keeps durable data | Major version the same as the server's |

### 9.7 Web — Split

Everything in §9.5 except the Track A, Tailwind standalone CLI and htmx rows, plus the
pnpm, Node.js and Chromium rows of §9.6. One Render account hosts the whole app; no other
host account is needed.

### 9.8 Mobile

| Requirement | Scope | Note |
|---|---|---|
| pnpm | System — standalone | Installed first. Exact version in `packageManager` |
| Node.js LTS | Installed by pnpm | Version in `devEngines.runtime`, on a line the Expo SDK supports. No separate Node installer |
| Expo CLI | Project dependency (`expo`) | Run as `pnpm expo`. No global install |
| Android Studio + Android SDK + emulator image | **System — required** | Local builds and the emulator. SDK Platform 36 for current Expo SDKs. The only build path that survives a restricted network |
| JDK 17 | **System — required** | Gradle. Android Studio bundles a JDK, but set `JAVA_HOME` explicitly rather than relying on it |
| Maestro CLI | System | Requires Java 17+. Native Windows install supported |
| Upload keystore | Project-owned file, outside the repository | Created once, backed up off the machine. CI receives it and its passwords as secrets |
| Expo Go app | Phone — optional | Fast iteration convenience. Requires signing in to an Expo account, and the phone and the PC on the same reachable network |
| Expo account, EAS CLI | Account — only with an EAS alternative (§5.7) | Free plan excludes commercial projects |
| Google Play developer account | Account — one-time fee | Only at store release. New personal accounts face the 12-tester rule (§5.7) |
| Android developer verification | Account — distributing outside Play, from 2027 | Free limited-distribution account up to 50 devices |
| macOS + Xcode + Apple Developer membership | System + Account — deferred | iOS only. App Store submission requires the paid membership |

**Why the local toolchain is required rather than optional.** `pnpm expo run:android` runs
the whole Android build on the developer's machine, with no Expo account. It is the only
development path that works when outbound access to a build service is blocked, when a
personal phone may not join the network, or when client isolation prevents a phone from
reaching the PC's bundler. Gradle still fetches dependencies from Maven on a first build,
but once the cache is warm the loop is local. Releases are built by CI
(`GLOBAL_RULES.md` §12), never on this machine.

iOS is the exception and stays deferred: a local iOS build requires macOS and Xcode, and
the cloud route is EAS (§5.7).

### 9.9 Agent Plugin

| Requirement | Scope | Note |
|---|---|---|
| Base items in §9.1 | As listed | — |
| Each supported host tool | System, one per host | Needed to test the bundle, and each carries its own account or subscription for its model |
| pnpm | System — standalone; required for a TypeScript executable | As in §9.6. Also needed by the MCP Inspector regardless of the server's language |
| Node.js LTS | Installed by pnpm | Version in `devEngines.runtime`. No separate Node installer |
| npm account | Account — publishing a TypeScript executable | Free |
| PyPI account | Account — publishing a Python executable | Free |
| MCP Inspector | Run via `pnpm dlx` at an exact version, not installed | Manual tool checks against a local server |
| `mcp-publisher` | CI only — publishing an MCP server | A tagged release, version and SHA-256 recorded in `DECISIONS.md` |
| PowerShell / POSIX `sh` | Included with the OS | Only for the pre-runtime bootstrap case |
| OS build toolchain | **None**, unless a dependency ships native code | Native modules fall back to §9.3's requirements |

Lightest archetype to set up, heaviest to test: verifying behaviour means running a real
session on every host the plugin claims to support.

### 9.10 Modules

| Requirement | Scope | Note |
|---|---|---|
| Parsers, kiwipiepy, sqlite-vec, RapidOCR, ONNX Runtime, watchdog, psutil | Project dependencies — Document search | Locked in `uv.lock`. No C compiler: kiwipiepy_model alone has no prebuilt wheel, and it is data |
| Korean recognition and layout models (ONNX) | Bundled by the build — Document search | From PaddlePaddle's own pages; commit, SHA-256 and licence recorded in `DECISIONS.md` |
| A model server: answers, embeddings, reranking | Running program — Document search | The model app on the same PC, or an address and key (§7.4) |
| `llama-server` release archive | Bundled by the build — Local model | Version, archive and file SHA-256, and advisory check recorded in `DECISIONS.md` |
| huggingface_hub, psutil | Project dependencies — Local model | Locked in `uv.lock` |
| httpx2, pytest-socket | Project dependencies — Calling a model, Python | Locked in `uv.lock`. A slim container image also needs the OS certificate package |
| python-hwpx; python-docx, rhwp-python when used | Project dependencies — Document writing | Locked in `uv.lock`, python-hwpx pinned exactly. No C compiler |
| Hangul (한글) on one PC | The human's, for approval — Document writing | Not needed by the app, its tests or its users |
| Named-entity model for Korean names and addresses | Disk — Calling a model, where personal data may be sent to a remote server | Candidates in §7.1; the first project that needs one decides by ADR |
| zizmor | CI only — Deployment | Run with `uvx zizmor==<version>`; the version is pinned in the workflow |
| Gitleaks binary | CI only — Deployment | Tagged release, version and SHA-256 recorded in `DECISIONS.md` |
| age | System and CI — apps whose data users cannot recreate | Tagged release, 1.4 or newer; version and SHA-256 recorded in `DECISIONS.md`, the public key committed as `backup-key.pub`. The private key stays on the human's machine with one offline copy |

### 9.11 OS build toolchain summary

The items below are the OS-level prerequisites that package managers cannot install for
you. Everything else in this document installs through uv, pnpm, or a project dependency.

| OS | Install | Needed for |
|---|---|---|
| Windows | Visual Studio Build Tools (C++ workload) | A dependency without a prebuilt wheel or binary, `pc-app-electron`'s native modules included |
| Windows | Inno Setup | `pc-app-python` installers |
| macOS | Xcode Command Line Tools | Same as Visual Studio Build Tools |
| Linux | binutils | `pc-app-python` builds |
| Linux | build-essential (gcc) | Same as Visual Studio Build Tools |
| Linux | Qt runtime libraries | `pc-app-python` |
| Any | JDK 17 | `mobile` — Gradle builds and Maestro |
| Any | Android Studio + Android SDK | `mobile` — local builds and emulator |

### 9.12 Total cost at the target state

| Item | Cost | Triggered by |
|---|---|---|
| Everything in §9.1 through §9.11 not listed below | Free, commercial use permitted | — |
| The coding agent's model | Claude Code: paid subscription. OpenCode, Codex, Copilot, Antigravity: a free tier with small limits | Developing with that agent (§4.3) |
| Google Play developer account | One-time fee | Publishing an Android app to the store |
| Apple Developer membership | Yearly | Publishing an iOS app — deferred |
| Windows / macOS code signing certificate | Yearly, optional | Distributing desktop builds without OS warnings |
| Oracle Cloud Always Free | Free, card required for identity verification | Replacing a sleeping free-tier backend with an always-on one |
| A hosted model service | Paid per use | Only when a project's ADR chooses one (§7.4); a model on the user's own PC is free |

Nothing else in this stack requires payment at any stage, including the final deployed
state. Free tiers that forbid commercial use — Vercel Hobby, GitHub Pages, EAS — are
Defaults only for personal use, and Vercel Hobby also for free public use (§1), so the guarantee holds for every use the PRD records.
A change of use moves the project to the work Default before its next release.

### 9.13 Network dependence

Every archetype needs network access once, to install. What differs is what happens after
that. On a restricted or filtered network, the column that matters is the middle one.

| Archetype | First setup | Development loop | Release |
|---|---|---|---|
| `pc-app-python` | Network | **Fully offline** | CI build (`GLOBAL_RULES.md` §12) |
| `pc-app-electron` | Network | **Fully offline** | CI build (`GLOBAL_RULES.md` §12) |
| `web-static` | Network | **Fully offline** | Network — the platform is the product |
| `web-python` | Network | **Fully offline** | Network |
| `web-ts` | Network | **Fully offline** | Network |
| `web-api` | Network | **Fully offline** | Network |
| `mobile` | Network, including Gradle's first dependency fetch | **Offline once the Gradle cache is warm** | Android: CI. iOS: network, deferred |
| `agent-plugin` | Network | **Fully offline** for the executable's own tests and the Inspector; **network to test the bundle**, since the host's model is a cloud service | Network |
| Document search module | Network: packages, and the OCR and layout models | **Fully offline**: tests use stand-in servers. Evaluation needs a model server | As the archetype. The installed PC app needs no network while its models run on the same PC |
| Local model module | Network on the development machine: packages, the runtime archive, model files | **Fully offline** | CI build. The user's PC needs the network only while downloading a model; without it, a bundle from another PC |
| Model calling module | Network: packages | **Fully offline**: tests use a stand-in server. Evaluation needs a model server | As the archetype. At run time: nothing outside the PC with the model app; the network with any other server |
| Document writing module | Network: packages | **Fully offline**: tests use fixed manuscripts and a stand-in server. Evaluation needs a model server | As the archetype. No network of its own at run time |

Two rules follow from this table.

A project's test suite MUST run offline. Tests that reach the network are integration
tests, MUST be marked as such, and MUST be excluded from the default test run. CI is the
only place where network availability may be assumed.

Dependency caches are treated as assets, not scratch space. The uv cache, the pnpm store,
and the Gradle cache turn a one-time network requirement into permanent offline capability
and MUST NOT be cleared casually. Every package manager in this stack has an offline mode
(`uv sync --offline`, `pnpm install --offline`, `gradle --offline`), and a developer on a
restricted network should know they exist.

**The desktop archetypes are the safest choice under network restriction.** Nothing in
`pc-app-python` or `pc-app-electron` requires a network after setup, through to a signed,
shippable artifact. When a project could reasonably be either a desktop app or a web
service and the target environment is locked down, that is a real argument for desktop.

---

## 10. Changing This Document

Projects never edit this document or wait for it. A project replaces an entry by its own
ADR (§2), and that ADR stays in the project.

This document is edited only by its maintainer, with the reason in the commit message. The
archetype and module rules derived from it are brought into line before the next release.

Git history is the version record. This document carries no version number, and neither do
its filenames. A replaced selection is deleted here and survives in the ADR that replaced
it.
