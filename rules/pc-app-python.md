# rules/pc-app-python.md

Desktop app, Python only, Qt UI, single user, local data.

`GLOBAL_RULES.md` → this file → `CLAUDE.md` → current task. This file holds only what
differs from, narrows, or adds to `GLOBAL_RULES.md`. **Default** = use it; **Alternative** = allowed with an ADR; 
**Prohibited** = never chosen or proposed by the agent on its own; adopted only by an ADR the human approved (`GLOBAL_RULES.md` §12). 
The §1 Prohibited column covers technology choices only; every other prohibition sits with the rule it belongs to.

Wrong archetype if the UI is HTML (`pc-app-electron`), if two people share the data (a web archetype), or if there is no window (a script).

---

## 1. Stack

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Python | 3.12+, `.python-version`, uv-managed | — | 3.11 and below, system Python |
| Packaging | uv (`pyproject.toml`, `uv.lock`) | — | Poetry, pipenv, conda, bare pip |
| GUI | PySide6 | — | PyQt5/PyQt6 anywhere, including tests and scripts; Tkinter, wxPython, Kivy, Flet |
| UI construction | Qt Widgets in Python | Qt Designer `.ui` + `pyside6-uic` (generated `ui_*.py` committed, never hand-edited), QML | QtWebEngine as the UI |
| Persistence | SQLite via SQLAlchemy 2.0 (`Mapped[]`) | stdlib `sqlite3` for 1–2 tables | QtSql, pickle, shelve |
| Migrations | Ordered functions on `PRAGMA user_version` (§4.3) | — | `create_all()` on an existing DB; editing a shipped migration |
| Paths | `platformdirs` | — | Paths beside the executable or relative to cwd; writing into the install dir at runtime |
| Settings | TOML in `user_config_dir`, read at startup only | JSON, only if the app writes settings back | INI, pickle, `QSettings` |
| User credentials | `keyring`, declared as a runtime dependency | — | Credentials in the settings file, the DB, or a log line |
| Background work | `QThread` + worker `QObject` | `concurrent.futures`, results by signal | Blocking the GUI thread; touching widgets off it; killing a running `QThread` |
| Lint / format | Ruff, with `extend-select = ["S"]` | — | Black + isort + flake8 |
| Type check | mypy strict on `domain/`, `application/` | pyright | — |
| Tests | pytest + pytest-qt + pytest-cov | — | unittest-only |
| Build | PyInstaller, one-folder, from a committed spec file | Nuitka `standalone`, when the code must be hard to read or a dependency cannot be made to work in PyInstaller; the ADR names the C compiler and its licence | One-file builds; UPX; cx_Freeze, py2exe, Briefcase; distributing a dev-machine build |
| Windows package | Inno Setup | — | — |
| macOS package | `.app` from the same spec file | — | — |
| Linux package | AppImage via `appimagetool` | `.tar.gz` of the build directory | — |

Ruff's `S` rules ignore `S101` under `tests/` only, and `S603` and `S607` everywhere. `S603`
flags every `subprocess` call without a shell, which `GLOBAL_RULES.md` §11 already requires;
what makes such a call unsafe is an unparsed argument, which §11 covers. `S607` asks for a
full executable path, which differs per OS. `S602`, `S604` and `S605` stay on: they catch
a shell. Any other `S` finding is fixed, or silenced inline with `# noqa: S<code>` and the
reason on the same line.

Ruff's `extend-exclude` lists the folders `project-setup` copies, `.aigenenv` and the coding agent's own such as `.claude`: their files are not the project's code.

---

## 2. Prerequisites

`uv sync` neither installs nor reveals these. Procedure: skill `pyside-release`.

| Item | Scope |
|---|---|
| PyInstaller | Project `build` dependency group, locked (§5.1). It needs no C compiler |
| binutils | System, Linux only |
| Inno Setup (`iscc`) | System, Windows only |
| `appimagetool` and the AppImage runtime | System, Linux only, unless the ADR chose `.tar.gz`. A tagged release of `appimagetool`, never `continuous`, plus the runtime from a dated release passed with `--runtime-file`; versions and SHA-256 of both recorded in `DECISIONS.md` |
| Qt system libraries: `libxcb-cursor0`, `libxcb-icccm4`, `libxcb-keysyms1`, `libxkbcommon-x11-0`, `libegl1`, `libgl1` | System, Linux only. Installed before the first test run, which does not start without them, and before the build: PyInstaller copies the `xcb` and `xkb` ones into the app |

---

## 3. Layout

```
<repo>/
├── pyproject.toml          deps, tool config, [tool.uv] required-environments
├── uv.lock
├── .python-version
├── src/<app>/
│   ├── main.py             entry point + composition root; the PyInstaller entry script
│   ├── domain/             pure Python
│   ├── application/        use cases + ports.py (typing.Protocol)
│   ├── adapters/           SQLite, settings, credentials, filesystem, clock
│   │   └── migrations.py
│   ├── ui/                 windows, dialogs, widgets, item models
│   │   └── workers/
│   └── resources/          icons, licence texts
├── installer/
│   ├── <app>.spec          PyInstaller build, committed
│   └── windows.iss
├── scripts/package.py      self-check of the build, then packaging
├── tests/                  conftest.py, test_boundaries.py, domain/, application/, adapters/, ui/
├── build/                  gitignored
└── dist/                   gitignored
```

- `main.py` is the only place that creates `QApplication` and constructs adapters.
- An app with no business rules MAY omit `domain/` and `application/`, and MUST NOT add them
  to match this layout. A new top-level dir needs an ADR only if it changes the boundaries
  below.

| Directory | MAY import | MUST NOT import |
|---|---|---|
| `domain/` | stdlib, `domain/` | PySide6, SQLAlchemy, `platformdirs`, `adapters/`, `ui/` |
| `application/` | `domain/`, own `ports.py` | PySide6, SQLAlchemy, `adapters/`, `ui/` |
| `adapters/` | `application/ports.py`, `domain/`, SQLAlchemy | PySide6, `ui/`, `platformdirs` |
| `ui/` | `application/`, `domain/` types, PySide6 | SQLAlchemy, `adapters/` |

- No Qt type (`Signal`, `QObject`, `QDate`, `QModelIndex`) outside `ui/` and `main.py`.
- A slot calls one use case and renders the result. A decision about *what the application
  does*, taken inside a slot, is a defect.
- `tests/test_boundaries.py` walks the imports of `domain/` and `application/` and fails on
  `PySide6` or `sqlalchemy`. That test is the boundary check CI and §8 refer to.

---

## 4. Runtime

### 4.1 GUI thread

- Work that waits on I/O — a file, the database, the network, a subprocess — always runs on
  a worker, and so does work that goes through all of the user's records. Widgets are touched only from the GUI
  thread; workers report by signal.
- Pattern: `QThread` + worker `QObject`, `moveToThread`, start from `thread.started`,
  `finished` → `thread.quit` → `deleteLater`. Hold a reference to both until `finished`.
- Every blocking call inside a worker — socket, subprocess, lock, queue — takes its own
  timeout. A worker that cannot guarantee it terminates MUST NOT be written; a running
  `QThread` MUST NOT be killed or destroyed.
- On close, signal workers to stop and wait with a timeout. If it expires, the close is
  **cancelled**: ignore the close event, keep the window alive, tell the user the app is
  finishing, close for real when the last worker reports `finished`.
- A single file write replaces the target atomically: temp file on the **same filesystem**,
  then rename, original left intact if the rename fails. A single DB write is one
  transaction. Work spanning both writes the new file under a fresh name first, then
  commits the transaction that references it, then deletes the file it replaced. Files
  the DB references live in one directory the app reserves for them, and nothing else is
  written there. At startup, files in that directory that no row references are deleted,
  so a crash at any step leaves either the old state or the new one; the sweep never
  touches anything outside it.
- `processEvents()` loops and `time.sleep()` on the GUI thread are PROHIBITED.

### 4.2 Paths

- `main.py` is the only caller of `platformdirs`. It resolves `user_data_dir`,
  `user_config_dir` and `user_log_dir`, creates them if missing, and passes them to the
  adapters as one frozen `Paths` dataclass. An adapter that resolves its own path cannot be
  redirected, and `--self-check` (§5.3) depends on redirecting it.
- The install directory is read-only at runtime.
- Bundled resources are located relative to the package (`importlib.resources`), never cwd.

### 4.3 Persistence

- One `Engine` per process, created in `main.py`. A `Session` MUST NOT cross threads; each
  worker opens and closes its own.
- `PRAGMA foreign_keys=ON` and a non-zero `busy_timeout` on every connection. A write that
  still hits `SQLITE_BUSY` fails as an error; it MUST NOT be retried by re-running the use
  case.
- Each migration and its `user_version` write run in the **same** transaction.
- Before migrating an existing file, back it up beside the DB with
  `sqlite3.Connection.backup`; a file copy is PROHIBITED. Verify the backup opens and
  reports the old version before migrating.
- A failed migration: roll back, keep original and backup, do not advance `user_version`,
  refuse to open, and offer the user a way to open the backup's folder.
- `user_version` higher than the app supports → refuse to open, tell the user to update.
- An app holding data its users cannot recreate offers export to a file and import from
  one, or keeps dated backups made with `sqlite3.Connection.backup`. Either holds the rows
  and every file they reference, as one unit. Which, where, and how many is recorded in `DECISIONS.md` before the app holds real data.
- Shipped migrations are append-only. Fixes are new migrations. A test records a checksum
  of every shipped migration and fails if one changes; a new migration adds its checksum in
  the release that ships it.

- When `PRD.md` Constraints says institution adoption is possible, every table and column
  carries its Korean name and a one-line description in `comment=`, and every column
  carries `info={"personal": bool, "encrypted": bool, "public": bool}`. An institution's
  data-standard review reads these; adding them later means reading every column again.
  A migration test fails on a table or column without them.

### 4.4 Settings, credentials, errors

- Settings: typed dataclass, read once at startup, passed explicitly. Wrong types, values
  outside the bounds declared on the dataclass, and unknown or missing keys take defaults
  with a logged warning.
- A malformed file is renamed aside (never deleted) and replaced. If the rename or write
  fails, the app runs on in-memory defaults and tells the user settings cannot be saved. The
  app MUST start either way.
- A desktop app has no deployment secrets and ships no `.env.example`. Every secret it holds
  is an end-user credential and goes to `keyring`. Anyone can extract the code and every
  constant from a build, so nothing in it is secret.
- Released builds have no console: log to a rotating file in `user_log_dir`.
- `main.py` installs `sys.excepthook` before the window opens. It logs the traceback and
  shows the user what failed and what to do, with a control that opens the log directory.
- A failed slot MUST leave no partial write in the DB, and no file a row references that
  the slot changed. The window MAY show stale data as long as the user is told the action
  failed.

---

## 5. Build and package

Procedure: skill `pyside-release`.

### 5.1 Lock the toolchain

- PyInstaller is declared, exact version, in the locked `build` dependency group. A build
  MUST NOT install packages.
- `[tool.uv] required-environments` MUST list every declared target OS.

### 5.2 Build

- The build is described only by `installer/<app>.spec`. Build options given on the command
  line are PROHIBITED: CI and the next build would miss them.
- PyInstaller does not see an import made by name at run time, or a data file or native library
  a package loads itself. Each one is listed in the spec file. The task that adds a
  dependency carrying any of these also builds the app and passes `--self-check` on the build.
- `main.py` prepares the process before any other import: it replaces `sys.stdout` and
  `sys.stderr` when they are `None`, as they are in a Windows build without a console; on Linux
  it restores the library path the launcher changed, so programs the app starts do not load
  the app's libraries; then it calls `multiprocessing.freeze_support()`. Without that call, an
  app that starts a child process starts itself again and again. A network guard, when a
  module requires one, goes before all of these.
- Child processes come from the standard `multiprocessing` with `spawn`, or from the app's own
  executable started with a fixed argument. joblib, loky and similar are PROHIBITED:
  PyInstaller does not support them.
- PySide6 is imported by submodule (`from PySide6.QtWidgets import ...`). A bare
  `import PySide6` is PROHIBITED: the build ships the wrong Qt libraries.
- **Declared target OSes** are the ones `README.md` lists under its install section. That
  list is the single source for `required-environments`, the walking-skeleton builds, and the CI
  matrix; adding or dropping an OS means editing it there first.
- Before any feature beyond it is built, a walking skeleton — one window, the database
  with its first migration — is built, packaged and passes `--self-check` on every
  declared target OS, on CI where the developer has no such machine.

### 5.3 Self-check

`main.py --self-check <report file>` starts the app, applies all migrations, runs the event
loop until the window reports ready, closes it, exits 0 — or non-zero. The result, or the
reason, is written to the report file: a Windows build has no console to print to.

- It MUST NOT touch the user's environment: it builds the `Paths` of §4.2 from
  subdirectories of one temp dir and disables credential-store access. A test asserts that
  a `--self-check` run creates nothing under the real directories.
- Timeouts: ready within 30 s, shutdown within 10 s, whole run within 60 s. A timeout
  exits non-zero.
- It reports the app version.
- It uses once every dependency that carries a native library or data files, and opens one
  file from `resources/`. A missing file is found here, not by a user.
- The built app is checked through `scripts/package.py`, never by typing its path: a shell on
  Windows does not wait for a windowed program or see its exit code.

### 5.4 Package

- Packaging is done only by `scripts/package.py`, run after the build on each OS. It runs the
  self-check on the build first and stops if that fails. CI's
  package step calls that script; inline packaging commands are PROHIBITED.
- `version` in `pyproject.toml` is the single source; installer, About dialog and artifact
  names read it.
- Per-user install by default. Uninstall MUST NOT delete the data directory without asking.
- Builds are unsigned. `README.md` tells users to expect SmartScreen and Gatekeeper
  warnings.

### 5.5 CI

- Push / PR: one Linux job — `uv sync --locked`, Ruff, mypy, pytest offscreen including the
  boundary check.
- Version tag: one job per declared target OS — test, build, `--self-check`, package. The
  draft release is made only if every OS job succeeds; the human tries its installer and
  publishes it (`rules/module-deployment.md` §5.4).

---

## 6. Testing

| Layer | Tool | Qt |
|---|---|---|
| `domain/`, `application/` | pytest with fake ports | MUST NOT import PySide6 |
| `adapters/` | pytest against a real SQLite file in `tmp_path` | no |
| `ui/` | pytest-qt `qtbot` | yes |
| Built artifact | `--self-check` | yes |

Most tests are in the first two rows. A UI test proves a click reaches the right use case
and the result is displayed — not the rule itself.

- pytest-qt runs with `qt_api = "pyside6"`, and `QT_QPA_PLATFORM=offscreen` is set before
  any `QApplication` exists.
- Every widget created in a test gets `qtbot.addWidget`. Tests never create their own
  `QApplication`.
- Wait with `qtbot.waitSignal`, `waitSignals`, or `waitUntil`, always with a timeout.
  `time.sleep()` and `qtbot.wait(ms)` to "let things settle" are PROHIBITED.
- Assert what the user sees: text, enabled state, row count, visibility.
- Every `QMessageBox` / `QFileDialog` static call a test reaches MUST be monkeypatched.
- Worker logic is tested as a plain function on the test thread; only the signal wiring is
  tested across threads.
- Qt warnings captured during a test are investigated, not ignored.

---

## 7. Where agents go wrong

Only what the sections above do not already say: idioms from older versions, and ways
around a prohibition when something does not work.

1. PyQt idioms in PySide6: `pyqtSignal`, `pyqtSlot`, `exec_()`, short-form enums. PySide6
   uses `Signal`, `Slot`, `exec()`, `Qt.AlignmentFlag.AlignLeft`.
2. Switching to Nuitka or `pyside6-deploy` because the built app misses a file. The fix is a
   line in the spec file; that error is not grounds for the Alternative's ADR.
3. Recreating the spec file with `pyi-makespec` or `pyinstaller main.py`, which drops every
   line added to it.
4. A `.gitignore` template that ignores `*.spec`. The spec file is source.
5. `sys._MEIPASS` to find a bundled file. `importlib.resources` works in both the source tree and
   the build.

---

## 8. Definition of Done — additions

Every task here:

- [ ] Boundary check (§3) passes
- [ ] No new GUI-thread blocking; long work on a worker, results by signal
- [ ] UI tests use `addWidget`, timed waits, no unpatched modal

Schema change:

- [ ] New migration appended, none edited; tested from the previous version, and tested
      failing mid-migration — original schema and rows unchanged, version unchanged, backup
      opens

Work that writes both a file and the DB:

- [ ] Tested failing after the file write and after the commit; the next start shows the
      old state or the new one, with no unreferenced file left

Backup, export, or import change:

- [ ] Tested restoring into an empty data directory; the rows match the source and every
      file reference resolves

Packaging, dependencies, resources, or `main.py` change:

- [ ] `--self-check` passes on the build, on the developer's OS, during the task; anything handed to
      another person goes through §5.5
