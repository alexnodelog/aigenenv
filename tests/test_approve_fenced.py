"""The hook that answers for the human on Windows: which commands it says yes to."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "hosts/claude/approve-fenced.mjs"
COPY = "/c/projects/app.worktrees/first"


def says_yes(command: str, cwd: str = r"C:\projects\app", **changed: str) -> bool:
    environment = {**os.environ, "AIGENENV_AGENT": "claude", "CLAUDE_PROJECT_DIR": r"C:\projects\app", "CLAUDE_CODE_GIT_BASH_PATH": str(HOOK), **changed}
    asked = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd})
    ended = subprocess.run([shutil.which("node") or "node", str(HOOK)], input=asked, env=environment, capture_output=True, text=True, encoding="utf-8", check=True)
    return '"allow"' in ended.stdout


@pytest.mark.parametrize("command", [
    f"cd {COPY} && git commit -m x",
    f"cd {COPY} && rm uv.lock && cat >> pyproject.toml <<'EOF'\n[build-system]\nEOF\nuv add pyside6 2>&1 | tail -15",
    f"cd {COPY} && rm -rf build dist; uv sync",
    "rm ../app.worktrees/.tmp/base.txt",
    "BASE=$(cat ../app.worktrees/.tmp/base.txt); rm ../app.worktrees/.tmp/base.txt\nuv run x.py --at $BASE",
    f"rm -r '{COPY}/build'",
    f"S={COPY}/tmp\nrm -rf $S/mut && mkdir -p $S/mut\ncat > $S/m.py <<'E'\nx = {{\"a\"}}\nE",
    f"cd {COPY} && S={COPY}/tmp && rm -rf $S/mut",
    f"cd {COPY}\nS=../.tmp/review; rm -rf \"$S\" ${{S}}x",
    r'cd "C:\Projects\App.worktrees\first" && rm a.txt',
])
def test_yes_inside_the_copies(command):
    assert says_yes(command)


@pytest.mark.parametrize("command", [
    "rm state.md",
    "rm -rf .",
    "rm -rf ../app.worktrees",
    "rm -rf ../app.worktrees/",
    "rm -rf ../app.worktrees/../app",
    "rm -rf /tmp/x",
    "rm",
    f"cd {COPY} && rm a ../../app/PRD.md",
    f"cd {COPY} && cd ../../app && rm PRD.md",
    f"cd {COPY} && rm $FILE",
    "S=/c/projects/app; rm -rf $S/src",
    f"S={COPY}/x\nS=/c/projects/app\nrm -rf $S/src",
    f"S={COPY}/x; for S in /c/projects/app; do rm -rf $S/src; done",
    f"rm -rf $S/src; S={COPY}/x",
    f"S={COPY}/x; rm -rf $S/../../../app",
    f"S=$(mktemp -d); rm -rf $S",
    f"S={COPY}/x; rm -rf $SRC",
    f"S={COPY}/x; read -r S < f; rm -rf $S",
    f"cd {COPY} && rm {{a,../../app/PRD.md}}",
    f"cd {COPY} && rm \"a b\" c",
    f"cd {COPY}/../../app && rm PRD.md",
    f"cd {COPY}; rm a",
    f"cd {COPY} || rm PRD.md",
    f"cd {COPY} && ls | xargs rm",
    f"cd {COPY} && find . -exec rm x +",
    "cd /c/projects/app.worktreesx && rm a",
])
def test_the_human_is_asked_about_other_removals(command):
    assert not says_yes(command)


def test_nothing_is_answered_without_the_fence():
    assert not says_yes("ls", AIGENENV_AGENT="")
    assert not says_yes("ls", CLAUDE_CODE_GIT_BASH_PATH="/not/there")
    assert not says_yes(f"cd {COPY} && rm a", CLAUDE_PROJECT_DIR="")
