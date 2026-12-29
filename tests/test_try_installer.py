"""try_installer.py with a made-up app in a .tar.gz. The real installers are tried in tests/pc/try_installers.py."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "try_installer.py"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows installs with an installer, not a .tar.gz")

GOOD = 'mkdir -p "$HOME/data"; touch "$HOME/data/notes"; exec sleep 30'


@pytest.fixture
def script(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("try_installer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ALIVE", 1)
    monkeypatch.setenv("HOME", str(tmp_path))
    return module


def package(folder, version, body=GOOD):
    program = folder / version / "Memo" / "Memo"
    program.parent.mkdir(parents=True)
    program.write_text(f'#!/bin/sh\nif [ "$1" = --self-check ]; then echo "Memo {version}" > "$2"; exit 0; fi\n{body}\n', encoding="utf-8")
    program.chmod(0o755)
    file = folder / f"memo-{version}.tar.gz"
    subprocess.run(["tar", "-czf", file, "-C", folder / version, "Memo"], check=True)
    return str(file)


def call(script, file, *more, version="0.2.0"):
    return script.main([file, "--title", "Memo", "--version", version, "--data", "~/data", *more])


def test_an_app_that_works_and_updates(script, tmp_path, capsys):
    old, new = package(tmp_path, "0.1.0"), package(tmp_path, "0.2.0")
    assert call(script, new, "--previous", old, "--previous-version", "0.1.0") == 0
    assert "OK: installed, started twice, updated and removed, data kept" in capsys.readouterr().out


@pytest.mark.parametrize(("body", "said"), [
    ("exit 3", "it closed by itself, exit code 3"),
    ("exec sleep 30", "made no data folder"),
    (f'rm -f "$HOME/data/aigenenv-installer-check.txt"; {GOOD}', "deleted from the data folder"),
])
def test_what_a_user_would_run_into_stops_the_release(script, tmp_path, capsys, body, said):
    assert call(script, package(tmp_path, "0.2.0", body)) == 1
    assert said in capsys.readouterr().out


def test_another_version_in_the_file(script, tmp_path, capsys):
    assert call(script, package(tmp_path, "0.2.0"), version="0.3.0") == 1
    assert "does not say version 0.3.0" in capsys.readouterr().out
