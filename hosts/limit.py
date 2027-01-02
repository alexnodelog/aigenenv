"""Whether a coding agent's last answer was that the account has used up what it may use.

Read from the records the agents keep of their conversations, so nothing has to run beside them. Antigravity's are not known.
"""

import contextlib
import json
import os
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pc
from set_up_project import HOSTS

RECENT = 24 * 60 * 60  # seconds: a daily limit is open again after that
TAIL = 400_000  # bytes read from the end of a conversation


def newest(folder: Path, pattern: str) -> Path | None:
    files = [(file.stat().st_mtime, file) for file in folder.glob(pattern)]
    when, file = max(files, default=(0, None))
    return file if time.time() - when < RECENT else None


def last_first(file: Path) -> Iterator[dict]:
    with file.open("rb") as opened:
        opened.seek(max(0, file.stat().st_size - TAIL))
        lines = opened.read().splitlines()
    for line in reversed(lines):
        with contextlib.suppress(ValueError):
            found = json.loads(line)
            if isinstance(found, dict):
                yield found


def claude() -> bool:
    file = newest(Path(os.environ.get("CLAUDE_CONFIG_DIR") or pc.HOME / ".claude") / "projects", "*/*.jsonl")
    last = next((each for each in last_first(file) if each.get("type") == "assistant"), {}) if file else {}
    return last.get("error") == "rate_limit"


def codex() -> bool:
    file = newest(Path(os.environ.get("CODEX_HOME") or pc.HOME / ".codex") / "sessions", "*/*/*/rollout-*.jsonl")
    said = (each["payload"] for each in last_first(file) if isinstance(each.get("payload"), dict)) if file else iter(())
    last = next((each for each in said if each.get("type") == "task_complete"), {})
    return (last.get("error") or {}).get("codex_error_info") == "usage_limit_exceeded"


def copilot() -> bool:
    host = HOSTS["copilot"]
    files = [file for folder in {host.project_folder(), host.user_folder()} if (file := newest(folder / "session-state", "*/events.jsonl"))]
    if not files:
        return False
    file = max(files, key=lambda each: each.stat().st_mtime)
    last = next((each for each in last_first(file) if each.get("type") in ("session.error", "assistant.message")), {})
    said = last.get("data") or {}
    return last.get("type") == "session.error" and (said.get("errorType") == "quota" or said.get("statusCode") == 402 or said.get("providerErrorCode") == "quota_exceeded")


def opencode() -> bool:
    file = Path(os.environ.get("XDG_DATA_HOME") or pc.HOME / ".local" / "share") / "opencode" / "opencode.db"
    if not file.is_file():
        return False
    with contextlib.closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=2)) as records:
        row = records.execute("select data from session_message where type = 'idle' and time_created > ? order by time_created desc limit 1",
                              [int((time.time() - RECENT) * 1000)]).fetchone()
    return bool(row) and (json.loads(row[0]).get("error") or {}).get("type") == "provider.free-limit"


LOOKS = {"claude": claude, "codex": codex, "copilot": copilot, "opencode": opencode}


def reached(project: pc.Project) -> bool:
    """The records are the agents' own and may change with any version. Then there is nothing to tell."""
    if project.local or project.agent not in LOOKS:
        return False
    try:
        return LOOKS[project.agent]()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
        return False
