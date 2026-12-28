---
name: pyside-release
description: Set up PyInstaller, write the spec file and the start-up code it needs, build a pc-app-python app, run --self-check on the built app, package it (Inno Setup, macOS zip, AppImage) and configure CI. Use when creating or changing installer/<app>.spec, src/<app>/startup.py, the build dependency group or [tool.uv] required-environments in pyproject.toml, installer/windows.iss, scripts/package.py, CI workflows; when adding a dependency that has a native library or data files; when a build or packaging step fails; when the app works with uv run but the built app does not start or misses a file; or when cutting a release.
---

# pyside-release

Procedures for `rules/pc-app-python.md` §2 and §5. `<app>` is the package name under
`src/`, `<title>` the name users see, which also names the executable.

## 1. Check the prerequisites (rule §2)

Run the check for the OS before the first test run and before any build: without `libegl1` pytest does not even start. A failing check stops the build; install the
item, then check again.

| OS | Install | Check |
|---|---|---|
| Windows | Inno Setup | `where.exe iscc` prints a path. If not, add the Inno Setup install directory to `PATH` |
| Linux | `sudo apt-get install binutils libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxkbcommon-x11-0 libegl1 libgl1` (Debian/Ubuntu names) | `objdump --version`; the build log check in §4 covers the libraries |
| Linux | `appimagetool` and the AppImage runtime, §6.3 | `sha256sum` matches `DECISIONS.md` |

macOS needs nothing extra. No OS needs a C compiler for PyInstaller; a module that adds a
dependency compiled from source lists it in its own rule.

## 2. Lock the toolchain (rule §5.1)

1. `uv add --group build "pyinstaller==<v>"`. `uv.lock` pins the rest, including
   `pyinstaller-hooks-contrib`, which holds the bundling recipes for other packages.
2. `pyproject.toml`, one line per OS that `README.md` lists as a target:

   ```toml
   [tool.uv]
   required-environments = [
       "sys_platform == 'win32' and platform_machine == 'AMD64'",
       "sys_platform == 'darwin' and platform_machine == 'arm64'",
       "sys_platform == 'linux' and platform_machine == 'x86_64'",
   ]
   ```

   Then `uv lock`. A failure names the package with no build for an OS. Report it; do not
   drop the OS from the list.

## 3. Spec file and start-up code (rule §5.2)

### 3.1 `installer/<app>.spec`

Write it from this template and commit it. It is Python that PyInstaller runs, so one file
serves every OS.

```python
import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

APP = "<app>"
TITLE = "<title>"
ROOT = Path(SPECPATH).parent
SRC = ROOT / "src"

datas = [(str(SRC / APP / "resources"), f"{APP}/resources")]
datas += copy_metadata(APP)  # importlib.metadata.version(APP) works in the build
binaries = []
hiddenimports = []

a = Analysis(
    [str(SRC / APP / "main.py")],
    pathex=[str(SRC)],
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,  # one-folder build
    name=TITLE,
    console=False,
    upx=False,
    icon=None,  # Windows: str(SRC / APP / "resources" / "<icon>.ico")
)
coll = COLLECT(exe, a.binaries, a.datas, name=TITLE, upx=False)
if sys.platform == "darwin":
    app = BUNDLE(coll, name=f"{TITLE}.app", icon=None, bundle_identifier="<id>")
```

- The argument of `copy_metadata` is the `name` in `pyproject.toml`, when it differs from
  `<app>`. The project needs a `[build-system]`, so that `uv sync` installs it as a package: `uv_build`, with the
  version range `uv init --package` writes.
- `.gitignore` has `build/` and `dist/`, and MUST NOT match `installer/<app>.spec`: check with
  `git check-ignore -v installer/<app>.spec`, which prints nothing.

### 3.2 A dependency the build misses

The build succeeds and the app fails when it reaches the dependency. Add the matching line
to the spec file, never to the command line:

| Error in the built app | Line |
|---|---|
| `ModuleNotFoundError` for a module that is installed | `hiddenimports += ["<module>"]` |
| A data file (`.yaml`, `.json`, a model) not found inside a package | `datas += collect_data_files("<package>")` |
| A `.dll`, `.so` or `.dylib` not found inside a package | `binaries += collect_dynamic_libs("<package>")`. For a library whose name does not start with `lib`, add `search_patterns=["<name>.*"]` |
| `PackageNotFoundError` | `datas += copy_metadata("<package>")` |

All four functions come from `PyInstaller.utils.hooks`. `collect_all` is the last resort: it
also packs the package's tests and unused parts. Then add one real use of that dependency to
the self-check (rule §5.3) and build again.

### 3.3 `src/<app>/startup.py`

```python
import os
import sys


def prepare_process() -> None:
    """Undo what the built app's launcher changes. Does nothing under `uv run`."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 — open for the whole run
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115 — open for the whole run
    if sys.platform == "linux" and getattr(sys, "frozen", False):
        original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            os.environ.pop("LD_LIBRARY_PATH", None)
        else:
            os.environ["LD_LIBRARY_PATH"] = original
```

`main.py` begins with these lines, a network guard before them if a module requires one:

```python
import multiprocessing

from <app>.startup import prepare_process

prepare_process()
multiprocessing.freeze_support()
```

- Every other import follows them, so Ruff needs
  `[tool.ruff.lint.per-file-ignores] "src/<app>/main.py" = ["E402"]`.
- The rest of `main.py` runs under `if __name__ == "__main__":`. A `spawn` child runs the lines
  above and stops at `freeze_support()` in the build.
- A function run in a child process lives in its own module, never in `main.py`: in the build
  the child cannot find it there (`Can't get attribute`).
- On Windows the launcher changes the DLL search path of every program the app starts. An
  adapter that starts a program other than the app itself calls
  `ctypes.windll.kernel32.SetDllDirectoryW(None)` just before starting it.

## 4. Build (rule §5.2)

1. `uv sync --locked --group build`
2. `uv run pyinstaller --noconfirm --clean installer/<app>.spec`, from the repository root.
   Expect well under a minute for a small app.
3. Read the log. On Linux, `Library not found: could not resolve '<name>'` for a file under
   `PySide6/Qt/plugins/platforms` means the app will not open a window on another PC: install
   the missing package (§1) and build again. `Hidden import "<name>" not found` for a database
   driver or another package the project does not use is harmless.

Output: `dist/<title>/`, with the executable `<title>` (`<title>.exe` on Windows) and `_internal/`;
the two only work together. macOS also gets `dist/<title>.app`, which is the one to package.

## 5. Self-check of the build (rule §5.3)

`uv run python scripts/package.py --check-only` runs the built executable with `--self-check`
and prints its report. Exit code 0 passes. Anything else is a failed build; report the
printed reason, and see §3.2 for a missing module or file. The part of `scripts/package.py`
that does it:

```python
def built_executable() -> Path:
    if sys.platform == "win32":
        return DIST / TITLE / f"{TITLE}.exe"
    if sys.platform == "darwin":
        return DIST / f"{TITLE}.app" / "Contents" / "MacOS" / TITLE
    return DIST / TITLE / TITLE


def self_check(executable: Path) -> None:
    env = dict(os.environ)
    if sys.platform == "linux" and not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        env["QT_QPA_PLATFORM"] = "offscreen"
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.txt"
        command = [str(executable), "--self-check", str(report)]
        code: int | None
        try:
            code = subprocess.run(command, env=env, cwd=tmp, timeout=90).returncode
        except subprocess.TimeoutExpired:
            code = None
        print(report.read_text(encoding="utf-8") if report.exists() else "no report written")
    if code != 0:
        sys.exit("self-check timed out" if code is None else f"self-check exit code {code}")
```

- `DIST` is an absolute path. The app runs in a temp directory, so a path relative to the
  repository fails here and not on a user's PC.
- An error before the self-check starts shows a dialog on Windows and waits; the timeout
  ends it. Run the app by hand to read the dialog.
- `offscreen` does not load the Qt libraries a real window needs. §4 step 3 covers that.

## 6. Package (rule §5.4)

`uv run python scripts/package.py` does all of it. It reads `version` from `pyproject.toml`
with `tomllib`, fails unless the executable of §5 exists, runs the self-check, runs the step
for the current OS, and fails if the expected output file is missing.

### 6.1 Windows

`iscc /DAppVersion=<version> installer/windows.iss`. The `.iss` file takes `AppVersion`
from that define, installs per user, and sets `OutputBaseFilename=<app>-<version>-setup`.
Its uninstall section MUST NOT delete the data directory without asking, and asks with
`SuppressibleMsgBox(…, mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO)`: `MsgBox` would stop
CI's silent removal, which answers no.

### 6.2 macOS

`ditto -c -k --keepParent dist/<title>.app dist/<app>-<version>-macos.zip`. `ditto` keeps
the symlinks and attributes inside the bundle; a plain `zip` can break them.

### 6.3 Linux AppImage

`appimagetool` downloads the AppImage runtime from a changing `continuous` release unless
given one. Both files are pinned:

1. Once per project: download `appimagetool-x86_64.AppImage` from a tagged release of
   `AppImage/appimagetool` and `runtime-x86_64` from a dated release of
   `AppImage/type2-runtime`. Record both release names and SHA-256 values in
   `DECISIONS.md` (skill `adr`). Store them outside the repository, or fetch them in CI by
   that release name and check the SHA-256 before use.
2. AppDir: copy the contents of `dist/<title>/`, symlinks kept, to `build/AppDir/`, then in it create the symlink
   `AppRun → <title>`, `<app>.desktop` (`Type=Application`, `Name`, `Exec=<title>`,
   `Icon=<app>`, `Categories=`) and `<app>.png`.
3. `ARCH=x86_64 appimagetool --runtime-file runtime-x86_64 build/AppDir dist/<app>-<version>-x86_64.AppImage`.
   The output MUST NOT contain "Downloading runtime".
4. Without FUSE (containers, some CI runners), run either tool with
   `--appimage-extract-and-run` as its first argument.
5. Check: `dist/<app>-<version>-x86_64.AppImage --self-check <report file>`, with the §5 environment.

If the ADR chose a tarball: `tar -czf dist/<app>-<version>-linux-x86_64.tar.gz -C dist <title>`.

## 7. CI (rule §5.5)

- Push / PR, one Linux job: install the Qt libraries of §1 → `uv sync --locked` → Ruff →
  mypy → pytest with `QT_QPA_PLATFORM=offscreen` (includes the boundary check).
- Version tag, one job per target OS in `README.md`: §1 check → `uv sync --locked --group
  build` → tests → §4 build → `uv run python scripts/package.py` (self-check, then package) →
  upload the artifact. Another job per OS installs and starts that file (skill `ci-setup`
  §5b). A last job, which needs all of them, makes and publishes the GitHub Release with
  every artifact (skill `ci-setup` §5). No OS job makes one on its own. Then: skill `ci-setup` §10.
- A job whose §1 check fails stops there and reports the missing item.
