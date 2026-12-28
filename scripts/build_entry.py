# /// script
# requires-python = ">=3.12"
# ///
"""Writes the entry file the coding agent reads, from .aigenenv/entry.md and the rule files.

Run after changing .aigenenv/entry.md or a rule:  uv run .aigenenv/scripts/build_entry.py
With --check nothing is written; it says whether the entry file is up to date.
"""

import json
import re
import sys
from pathlib import Path

NOTICE = "<!-- Made by .aigenenv/scripts/build_entry.py from .aigenenv/entry.md. Change that file, not this one. -->\n\n"

ANTIGRAVITY_RULES = ".agents/rules"


def antigravity_parts(rule: str) -> list[str]:
    """Where Antigravity finds a rule. It cuts a file at 24 KB and leaves out the largest files when all of them are
    too long together, so GLOBAL_RULES.md is in smaller parts than the others. Modules are not there: see rules_to_read.
    """
    if rule.startswith("rules/module-"):
        return []
    count = 3 if rule == "GLOBAL_RULES.md" else 2
    return [f"{ANTIGRAVITY_RULES}/{Path(rule).stem}-{number}.md" for number in range(1, count + 1)]


def in_parts(text: str, count: int) -> list[str]:
    """The text cut at headings into this many parts of about the same size."""
    headings = [match.start() for match in re.finditer(r"^##+ ", text, re.MULTILINE)] or [len(text)]
    cuts = [min(headings, key=lambda at: abs(at - len(text) * number // count)) for number in range(1, count)]
    return [text[start:end] for start, end in zip([0, *cuts], [*cuts, len(text)], strict=True)]


def rules_to_read(rules: list[str]) -> str:
    """For Antigravity, which does not load all the rules of a project by itself."""
    files = "".join(f"- `{rule}`\n" for rule in rules)
    return f"""
## Rule files to read first

These rules MUST be followed. Before any other work in a session, read each of these files to its end with
`read_file`, except one whose whole text you already have:

{files}"""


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
        # Without a trigger in its frontmatter Antigravity leaves a rule file out and says nothing.
        parts = {name: f"---\ntrigger: always_on\n---\n\n{text}" for rule in rules if (names := antigravity_parts(rule))
                 for name, text in zip(names, in_parts(texts[rule], len(names)), strict=True)}
        return {"AGENTS.md": own + rules_to_read(rules), **parts}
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
