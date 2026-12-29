# /// script
# requires-python = ">=3.12"
# ///
"""Installs, starts, updates and removes the file a release is about to publish, as a user would.

    python3 .aigenenv/scripts/try_installer.py <file> --title <title> --version <version> [--data <folder>] [--previous <file> --previous-version <version>]

For the clean computer of a CI job, never for a person's own: it answers every question of the installer.
<file> is an Inno Setup or NSIS installer on Windows, a .zip or .dmg on macOS, an .AppImage or .tar.gz on Linux.
--data is the folder the app keeps its data in; ~ and environment variables are filled in. --previous is the
same file of the release before: it is installed and started first, and the new one goes over it.
A window needs a screen: on Linux run this under "xvfb-run -a".
Exit code 0: everything worked. 1: something did not, and the release must not be published.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WINDOWS, MACOS = sys.platform == "win32", sys.platform == "darwin"
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
MARKER = "aigenenv-installer-check.txt"
WINDOW_WAIT, ALIVE, INSTALL_WAIT = 60, 15, 600


class Failed(Exception):
    """What a user would run into."""


def run(command: list[str] | str, what: str, seconds: int = INSTALL_WAIT) -> None:
    try:
        code = subprocess.run(command, timeout=seconds, check=False).returncode
    except subprocess.TimeoutExpired as error:
        raise Failed(f"{what}: not finished after {seconds} s; it may be waiting for an answer") from error
    if code != 0:
        raise Failed(f"{what}: exit code {code}")


def registered(title: str) -> dict[str, str] | None:
    """What Windows lists under Installed apps for this title. Some installers add the version to the name."""
    import winreg

    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL)
    except FileNotFoundError:
        return None
    with root:
        for index in range(winreg.QueryInfoKey(root)[0]):
            with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                values = {name: value for name, value, _ in (winreg.EnumValue(key, i) for i in range(winreg.QueryInfoKey(key)[1]))}
            name, version = str(values.get("DisplayName", "")), str(values.get("DisplayVersion", ""))
            if name in (title, f"{title} {version}", f"{title} version {version}"):
                return {"version": version, "uninstall": str(values.get("UninstallString", ""))}
    return None


def uninstaller(entry: dict[str, str]) -> Path:
    text = entry["uninstall"]
    return Path(text.split('"')[1] if text.startswith('"') else text[: text.lower().index(".exe") + 4])


class OnWindows:
    def __init__(self, title: str) -> None:
        self.title = title

    def install(self, file: Path, version: str) -> Path:
        content = file.read_bytes()
        if b"Inno Setup" in content:
            self.quiet = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
        elif b"Nullsoft" in content:
            self.quiet = ["/S"]
        else:
            raise Failed(f"{file.name}: not an Inno Setup or NSIS installer")
        run([str(file), *self.quiet], f"installing {file.name}")
        entry = registered(self.title)
        if not entry:
            raise Failed(f"{self.title} is not in this user's list of installed apps")
        if entry["version"] != version:
            raise Failed(f"the list of installed apps says version {entry['version']}, not {version}")
        program = uninstaller(entry).with_name(f"{self.title}.exe")
        if not program.is_file():
            raise Failed(f"not installed: {program}")
        return program

    def remove(self, program: Path) -> None:
        run([str(uninstaller(registered(self.title) or {"uninstall": ""})), *self.quiet], "removing")
        end = time.monotonic() + 60  # an uninstaller goes on in a copy of itself
        while time.monotonic() < end:
            if not registered(self.title) and not program.exists():
                return
            time.sleep(1)
        raise Failed("removing: the app is still there")


class Copied:
    """macOS and Linux: installing is putting the app into a folder."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.folder = Path(tempfile.mkdtemp(prefix="installed-"))

    def install(self, file: Path, version: str) -> Path:  # noqa: ARG002 - the app's self-check says its version
        self.remove(self.folder)
        self.folder.mkdir()
        app = self.folder / f"{self.title}.app"
        if file.suffix == ".zip":
            run(["ditto", "-x", "-k", str(file), str(self.folder)], f"unpacking {file.name}")
        elif file.suffix == ".dmg":
            mounted = Path(tempfile.mkdtemp(prefix="mounted-"))
            run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mounted), str(file)], f"opening {file.name}")
            try:
                run(["ditto", str(mounted / app.name), str(app)], f"copying from {file.name}")
            finally:
                run(["hdiutil", "detach", "-force", str(mounted)], f"closing {file.name}")
        elif file.suffix == ".AppImage":
            program = Path(shutil.copy(file, self.folder / file.name))
            program.chmod(0o755)
            return program
        elif file.name.endswith(".tar.gz"):
            run(["tar", "-xzf", str(file), "-C", str(self.folder)], f"unpacking {file.name}")
            return self.found(self.folder / self.title / self.title)
        else:
            raise Failed(f"{file.name}: not a kind this script knows")
        return self.found(app / "Contents" / "MacOS" / self.title)

    def found(self, program: Path) -> Path:
        if not program.is_file():
            raise Failed(f"not in the file: {program.relative_to(self.folder)}")
        return program

    def remove(self, _program: Path) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)


def environment() -> dict[str, str]:
    return {**os.environ, "APPIMAGE_EXTRACT_AND_RUN": "1"}  # CI computers often lack FUSE


def self_check(program: Path, version: str) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        report, output = Path(folder) / "report.txt", Path(folder) / "output.txt"
        with output.open("wb") as stream:
            try:
                code: int | None = subprocess.run(
                    [str(program), "--self-check", str(report)], cwd=folder, env=environment(), stdout=stream, stderr=stream, timeout=120, check=False,
                ).returncode
            except subprocess.TimeoutExpired:
                code = None
        said = "\n".join(file.read_text(encoding="utf-8", errors="replace").strip() for file in (report, output) if file.is_file())
    print(said)
    if code != 0:
        raise Failed("self-check: not finished after 120 s" if code is None else f"self-check: exit code {code}")
    if version not in said:
        raise Failed(f"self-check: does not say version {version}")


def windows_of(process: int) -> list[str]:
    """Titles of the visible windows of a process and its children. An error box has the same process, so its title shows."""
    import ctypes
    from ctypes import wintypes

    listing = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId)\" }"],
        capture_output=True, text=True, check=False,
    ).stdout.split()
    parents = dict(zip(map(int, listing[::2]), map(int, listing[1::2]), strict=False))
    family = {process}
    while more := {child for child, parent in parents.items() if parent in family} - family:
        family |= more
    user32, titles = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(window, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value in family and user32.IsWindowVisible(window):
            text = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(window, text, 512)
            if text.value:
                titles.append(text.value)
        return True

    user32.EnumWindows(each, 0)
    return titles


def start(program: Path) -> None:
    """Opened as from its icon, with the real data folder: it has to stay open, and on Windows show a window."""
    process = subprocess.Popen([str(program)], cwd=Path.home(), env=environment(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if WINDOWS:
            end, titles = time.monotonic() + WINDOW_WAIT, []
            while not titles and process.poll() is None and time.monotonic() < end:
                time.sleep(1)
                titles = windows_of(process.pid)
            if process.poll() is None and not titles:
                raise Failed(f"starting: no window after {WINDOW_WAIT} s")
            print("windows:", titles)
        time.sleep(ALIVE)
        if process.poll() is not None:
            raise Failed(f"starting: it closed by itself, exit code {process.returncode}")
        if WINDOWS and any(title in ("Error", "Unhandled exception in script") for title in windows_of(process.pid)):
            raise Failed("starting: an error box is open")
    finally:
        close(process)


def close(process: subprocess.Popen) -> None:
    if process.poll() is None:
        if WINDOWS:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T"], capture_output=True, check=False)  # as the window's X
        else:
            process.terminate()
        try:
            process.wait(20)
        except subprocess.TimeoutExpired:
            pass
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False)
    elif process.poll() is None:
        process.kill()
    process.wait(20)
    time.sleep(2)


def data_kept(data: Path | None, before: set[Path], when: str) -> None:
    if not data:
        return
    lost = sorted(str(file.relative_to(data)) for file in before if not file.exists())
    if lost:
        raise Failed(f"{when}: deleted from the data folder: {', '.join(lost)}")


def try_it(arguments: argparse.Namespace) -> None:
    place = OnWindows(arguments.title) if WINDOWS else Copied(arguments.title)
    data = Path(os.path.expandvars(arguments.data)).expanduser() if arguments.data else None
    kept: set[Path] = set()

    def step(text: str) -> None:
        print(f"--- {text}", flush=True)

    def used() -> set[Path]:
        """What the app wrote, and one file of ours, which no app deletes for a reason of its own."""
        if not data:
            return set()
        if not data.is_dir():
            raise Failed(f"the app ran and made no data folder: {data}")
        (data / MARKER).write_text("kept", encoding="utf-8")
        return {data, data / MARKER}

    if arguments.previous:
        step(f"install the previous release, {arguments.previous.name}, and start it")
        previous = place.install(arguments.previous, arguments.previous_version)
        start(previous)
        kept = used()
    step(f"install {arguments.file.name}{' over it' if arguments.previous else ''}")
    program = place.install(arguments.file, arguments.version)
    data_kept(data, kept, "updating")
    step("self-check of the installed app")
    self_check(program, arguments.version)
    for time_ in ("start it", "start it again"):
        step(time_)
        start(program)
        data_kept(data, kept, "starting")
        kept = used()
    step("remove it")
    place.remove(program)
    data_kept(data, kept, "removing")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=lambda text: Path(text).resolve(strict=True))
    parser.add_argument("--title", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--data")
    parser.add_argument("--previous", type=lambda text: Path(text).resolve(strict=True))
    parser.add_argument("--previous-version")
    arguments = parser.parse_args(argv)
    if bool(arguments.previous) != bool(arguments.previous_version):
        parser.error("--previous and --previous-version go together")
    try:
        try_it(arguments)
    except Failed as error:
        print(f"FAILED: {error}", flush=True)
        return 1
    print("OK: installed, started twice" + (", updated" if arguments.previous else "") + " and removed" + (", data kept" if arguments.data else ""))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
