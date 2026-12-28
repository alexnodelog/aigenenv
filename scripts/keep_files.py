# /// script
# requires-python = ">=3.12"
# ///
"""Refuses an agent's change of the files that AIGenEnv put in this project. Runs before each of its commands and file tools.

    uv run --no-project .aigenenv/scripts/keep_files.py <claude|opencode|codex|copilot|antigravity>    (the call comes on stdin, as JSON)

Only in a project without the fence, which closes these files by itself. Commands that read them stay allowed. It reads
the command's words, so a program that builds the path by itself passes; hosts/changed.py tells the human of that.
"""

import fnmatch
import json
import os
import re
import shlex
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent.parent
FOLDERS = (".claude/skills/", ".agents/skills/", ".claude/agents/", ".opencode/agents/", ".codex/agents/", ".github/agents/", ".agents/agents/", ".agents/rules/", ".aigenenv/scripts/", ".aigenenv/institution/", "SECURE_CODING.md")
# What only AIGenEnv writes for an agent, its refusal among it. Files that also hold the human's own settings are not here.
SETTINGS = {
    "opencode": ("opencode.json", ".opencode/plugins/aigenenv-keep.js"), "codex": (".codex/config.toml",), "copilot": (".github/hooks/aigenenv.json",),
}
READERS = {
    "cat", "head", "tail", "less", "more", "ls", "dir", "tree", "type", "grep", "egrep", "rg", "wc", "diff", "cmp", "stat", "file", "test", "[", "echo",
    "printf", "awk", "sort", "cut", "uniq", "cd", "chdir", "pushd", "set-location", "sl", "get-content", "gc", "get-childitem", "gci", "get-item", "gi",
    "select-string", "sls", "test-path", "resolve-path", "get-filehash", "write-output", "write-host", "md5sum", "sha256sum",
}
GIT_READERS = {"status", "diff", "log", "show", "add", "commit", "blame", "ls-files", "ls-tree", "grep", "check-ignore", "hash-object", "push", "rev-parse"}
SHELLS = {"sh", "bash", "zsh", "dash", "cmd", "powershell", "pwsh"}
RUNNERS = {*SHELLS, "python", "python3", "py", "node", "deno", "bun", "perl", "ruby", "php", "uv", "uvx", "eval", "xargs"}
COPIERS = {"cp", "copy", "copy-item", "cpi", "scp", "rsync", "install"}
REASON = ("{path} belongs to AIGenEnv and no agent changes it: the project's security checks and documents depend on these files. "
          "Do not look for another way. If the user wants it changed, tell the user to edit the file themselves.")


def ours() -> list[str]:
    """Only what the last set-up wrote. The human's own skills, roles and rules are not in the record."""
    record = json.loads((REPO / ".aigenenv" / "project.json").read_text(encoding="utf-8"))
    names = [*record.get("files", {}), *record.get("made_from_entry", [])]
    kept = [name for name in names if name.startswith(FOLDERS) or name in record.get("rules", []) and name != f"rules/{record.get('own_rule')}.md"]
    return [*kept, ".aigenenv/project.json", *SETTINGS.get(record.get("agent"), ())]


def touched(word: str, folder: PurePosixPath, files: list[str]) -> str:
    """The file of ours that a word of a command names: itself, a folder above it, or a pattern."""
    word = word.replace("\\", "/")
    if not word or len(word) > 1000 or "\n" in word:
        return ""
    repo = REPO.as_posix()
    word = re.sub(r"^\$(\(pwd\)|\{?PWD\}?|\{?CLAUDE_PROJECT_DIR\}?)", repo, word)
    drive = re.match(r"^/([a-zA-Z])/", word)  # Git Bash
    if drive and os.name == "nt":
        word = f"{drive[1]}:/{word[3:]}"
    path = os.path.normpath(word if os.path.isabs(word) else f"{repo}/{folder}/{word}").replace("\\", "/")
    copies = re.match(re.escape(repo) + r"\.worktrees/[^/]+/", path, re.IGNORECASE)
    root = copies[0] if copies else f"{repo}/"
    if not path.casefold().startswith(root.casefold()):
        return ""
    path = path[len(root):].casefold()

    def named(name: str) -> bool:
        own = PurePosixPath(name.casefold())
        if fnmatch.fnmatchcase(str(own), path) or fnmatch.fnmatchcase(str(own), f"{path}/*"):
            return True
        # A new file among ours: in a skill's folder, beside the scripts, or a role for another model (builder-deep.md).
        within = name.startswith((".claude/skills/", ".agents/skills/", ".aigenenv/scripts/", ".aigenenv/institution/"))
        return path.startswith(f"{own.parent}/") if within else "/agents/" in name and path.startswith(f"{own.with_suffix('')}-")

    return next((name for name in files if name.casefold() == path), "") or next(filter(named, files), "")


def split(command: str) -> list[list[str]]:
    """The words of each simple command. What the shell itself could not read is taken apart at spaces."""
    if os.name == "nt":
        command = re.sub(r"\\(?=[\w.*])", "/", command)
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>()\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:
        words = re.findall(r"[;&|<>()\n]+|[^\s;&|<>()\"'`]+", command)
    parts: list[list[str]] = [[]]
    for word in words:
        if re.fullmatch(r"[;&|()\n]+", word):
            parts.append([])
        else:
            parts[-1].append(word)
    return [part for part in parts if part]


def without_texts(command: str) -> str:
    """Without the texts fed to a program that only stores them, such as a commit message. A shell or Python may act on them."""
    def shorten(found: re.Match[str]) -> str:
        words = found["line"].split()
        return found[0] if any(PurePosixPath(word).name in RUNNERS for word in words) else f"{found['line']}\n"
    return re.sub(r"(?P<line>[^\n]*<<-?\s*(['\"]?)(?P<end>\w+)\2[^\n]*)\n.*?\n\s*(?P=end)\b", shorten, command, flags=re.DOTALL)


def changed_by(command: str, files: list[str], start: str = "") -> str:
    folder = PurePosixPath(start)
    for words in split(without_texts(command)):
        while words and re.fullmatch(r"\w+=.*|sudo|env|time|command|&", words[0]):
            words = words[1:]
        if not words:
            continue
        for number, word in enumerate(words[:-1]):
            if ">" in word and (found := touched(words[number + 1], folder, files)):
                return found
        ran = words[0].strip(",").replace("\\", "/").removeprefix("./")
        if not ran.startswith(".aigenenv/scripts/") and (found := touched(ran, folder, files)):
            return found  # an argument of a function in PowerShell: [IO.File]::WriteAllText("rules/web-ts.md", "")
        program, rest = PurePosixPath(words[0].replace("\\", "/")).name.casefold().removesuffix(".exe"), words[1:]
        if program in ("cd", "chdir", "pushd", "set-location", "sl") and rest:
            folder = folder / rest[-1].replace("\\", "/")
            continue
        if program in READERS or program == "sed" and not any(re.match(r"-\w*i|--in-place", word) for word in rest):
            continue
        if program == "find" and not {"-delete", "-exec", "-execdir", "-ok"} & set(rest):
            continue
        if program == "git":
            action = next((word for number, word in enumerate(rest) if not word.startswith("-") and rest[number - 1] not in ("-C", "-c")), "")
            if action in GIT_READERS and not any(word.startswith("--output") for word in rest):
                continue
        if program == "uv" and rest[:1] == ["run"]:
            # The project's scripts are there to be run. Their options may name files too, but they write none of ours.
            script = next((word for word in rest[1:] if not word.startswith("-")), "")
            if script.replace("\\", "/").removeprefix("./").startswith(".aigenenv/scripts/"):
                continue
        if program in SHELLS and len(rest) > 1 and re.fullmatch(r"-\w*c|/c|-command", rest[-2], re.IGNORECASE):
            if found := changed_by(rest[-1], files, str(folder)):
                return found
            continue
        if program in COPIERS:
            rest = rest[-1:]
        for word in rest:
            for piece in [word, word.partition("=")[2]]:
                if found := touched(piece.strip(","), folder, files):
                    return found
        if program in RUNNERS:
            text = " ".join(rest).replace("\\\\", "/").replace("\\", "/").casefold()
            # The user's folder has an opencode.json and a .codex/config.toml too, and those are the human's.
            elsewhere = re.compile(r"[^\s\"'()=,]*/(?:opencode\.json|\.codex/config\.toml)")
            text = elsewhere.sub(lambda path: path[0] if path[0].startswith(("./", REPO.as_posix().casefold())) else "", text)
            if found := next((name for name in files if name.casefold() in text), ""):
                return found
    return ""


def called(call: dict) -> tuple[str, list[str], str]:
    """The command, the files and the folder of a call. Every agent names them in its own way."""
    given = call.get("tool_input") or call.get("toolArgs") or (call.get("toolCall") or {}).get("args") or call
    if isinstance(given, str):
        try:
            given = json.loads(given)
        except ValueError:
            given = {"patch": given}
    given = given if isinstance(given, dict) else {}
    tool = str(call.get("tool_name") or call.get("toolName") or (call.get("toolCall") or {}).get("name") or "")
    command = given.get("command") or given.get("CommandLine") or ""
    reads = re.search(r"read|view|grep|glob|rg|search|list", tool, re.IGNORECASE)
    paths = [] if reads or command else [given.get(name) for name in ("path", "file_path", "Path")]
    patch = next((given[name] for name in ("patch", "input") if isinstance(given.get(name), str)), command if "*** Begin Patch" in command else "")
    paths += re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$", patch, re.MULTILINE) and [
        line.partition(": ")[2] for line in patch.splitlines() if line.startswith("*** ") and ": " in line]
    if "*** Begin Patch" in command:
        command = ""  # its text is no command; the files it names are in paths
    return str(command), [path for path in paths if isinstance(path, str)], str(given.get("Cwd") or call.get("cwd") or "")


def answer(agent: str, path: str) -> str:
    reason = REASON.format(path=path)
    if agent in ("claude", "codex"):
        return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}})
    if agent == "copilot":
        return json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason})
    return json.dumps({"decision": "deny", "reason": reason})


def main(agent: str) -> int:
    try:
        command, paths, folder = called(json.loads(sys.stdin.buffer.read().decode("utf-8")))
        files = ours()
        try:
            start = Path(folder).resolve().relative_to(REPO).as_posix() if folder else ""
        except ValueError:
            start = os.path.relpath(folder, REPO).replace("\\", "/") if Path(folder).drive == REPO.drive else ""
        found = changed_by(command, files, start) or next((name for path in paths if (name := touched(path, PurePosixPath(start), files))), "")
    except (OSError, ValueError, AttributeError, TypeError) as error:
        # This keeps a few files. It must not stop the human's work when a call looks different from what it knows.
        print(f"keep_files.py: {error}", file=sys.stderr)
        return 0
    if found:
        print(answer(agent, found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
