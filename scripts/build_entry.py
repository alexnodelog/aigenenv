# /// script
# requires-python = ">=3.12"
# ///
"""Writes the entry file the coding agent reads, from .aigenenv/entry.md and the rule files.

Run after changing .aigenenv/entry.md or a rule:  uv run .aigenenv/scripts/build_entry.py
With --check nothing is written; it says whether the entry file is up to date.
"""

import json
import sys
from pathlib import Path

NOTICE = "<!-- Made by .aigenenv/scripts/build_entry.py from .aigenenv/entry.md. Change that file, not this one. -->\n\n"


def entry_files(texts: dict[str, str], agent: str, rules: list[str]) -> dict[str, str]:
    """Repository path → text, from the texts of .aigenenv/entry.md and the rules.

    How the rules arrive is the only difference between coding agents.
    """
    own = NOTICE + texts[".aigenenv/entry.md"].rstrip() + "\n"
    imports = "\n" + "".join(f"@{rule}\n" for rule in rules)
    if agent == "claude":
        return {"CLAUDE.md": own + imports}
    if agent == "copilot":
        return {"AGENTS.md": own + imports}
    if agent == "opencode":
        return {"AGENTS.md": own}  # opencode.json names the rule files
    if agent == "codex":
        return {"AGENTS.md": "\n".join([own, *(texts[rule] for rule in rules)])}
    if agent == "antigravity":
        return {"AGENTS.md": own, **{f".agents/rules/{Path(rule).name}": texts[rule] for rule in rules}}
    raise ValueError(f"unknown coding agent: {agent}")


def main(arguments: list[str]) -> int:
    repo = Path(__file__).resolve().parents[2]
    try:
        project = json.loads((repo / ".aigenenv" / "project.json").read_text(encoding="utf-8"))
        names = [".aigenenv/entry.md", *project["rules"]]
        texts = {name: (repo / name).read_text(encoding="utf-8") for name in names}
        wanted = entry_files(texts, project["agent"], project["rules"])
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}")
        return 2
    different = [
        name for name, text in wanted.items()
        if not (repo / name).is_file() or (repo / name).read_text(encoding="utf-8") != text
    ]
    if arguments == ["--check"]:
        print(f"DIFF: {', '.join(different)}" if different else "OK")
        return 1 if different else 0
    for name in different:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(wanted[name], encoding="utf-8", newline="\n")
    print(f"OK {', '.join(different) or 'nothing to change'}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which may not have Hangul
    sys.exit(main(sys.argv[1:]))
