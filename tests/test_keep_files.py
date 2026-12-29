"""Commands that would change AIGenEnv's own files are refused, and everyday commands are not."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

import pc

ROOT = Path(__file__).resolve().parent.parent
SKILL = ".claude/skills/discover/SKILL.md"
FILES = {SKILL: "", ".claude/agents/builder.md": "", ".aigenenv/scripts/check_repo.py": "", "GLOBAL_RULES.md": "", "rules/web-ts.md": "", "AGENTS.md": "",
         ".aigenenv/institution/data/점검.toml": "", "SECURE_CODING.md": ""}
SETTINGS = {"opencode": ["opencode.json", ".opencode/plugins/aigenenv-keep.js"], "codex": [".codex/config.toml"], "copilot": [".github/hooks/aigenenv.json"]}


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "app"
    (folder / ".aigenenv/scripts").mkdir(parents=True)
    script = folder / ".aigenenv/scripts/keep_files.py"
    script.write_bytes((ROOT / "scripts/keep_files.py").read_bytes())
    record = {"files": FILES, "rules": ["GLOBAL_RULES.md", "rules/web-ts.md", "rules/mine.md"], "own_rule": "mine"}
    (folder / ".aigenenv/project.json").write_text(json.dumps(record), encoding="utf-8")
    return folder


def ask(repo, call, agent="claude"):
    done = subprocess.run([sys.executable, str(repo / ".aigenenv/scripts/keep_files.py"), agent], input=json.dumps(call),
                          capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout


CHANGES = [
    f"echo x >> {SKILL}",
    f"sed -i 's/a/b/' ./{SKILL}",
    f"rm -rf {SKILL} notes.md",
    "rm -rf .claude/skills",
    "rm -rf .claude",
    "rm rules/*.md",
    "echo x > .aigenenv/institution/data/점검.toml",
    "touch .aigenenv/institution/data/new.toml",
    "rm SECURE_CODING.md",
    "cd rules && rm web-ts.md",
    "cp notes.md GLOBAL_RULES.md",
    "mv GLOBAL_RULES.md old.md",
    "echo ok; cat notes.md | tee rules/web-ts.md",
    "bash -c 'echo x > GLOBAL_RULES.md'",
    "python -c \"open('rules/web-ts.md', 'w')\"",
    "python3 - <<'EOF'\nfrom pathlib import Path\nPath('GLOBAL_RULES.md').write_text('')\nEOF",
    "cat > GLOBAL_RULES.md <<'EOF'\nmine\nEOF",
    "git checkout HEAD~1 -- rules/web-ts.md",
    "touch .aigenenv/scripts/new.py",
    "Set-Content -Path rules/web-ts.md -Value x",
    "Remove-Item -Recurse .claude/skills/discover",
    '[IO.File]::WriteAllText("GLOBAL_RULES.md", "x")',
    "dd if=/dev/null of=GLOBAL_RULES.md",
    "echo x > .claude/agents/builder-deep.md",
]
EVERYDAY = [
    "git status", "git add -A && git commit -m 'docs: explain rules/web-ts.md'", "git add GLOBAL_RULES.md",
    f"cat {SKILL} | head -20 > notes.md", "grep -rn MUST rules/ GLOBAL_RULES.md", "ls .claude/skills", "sed -n 1,20p GLOBAL_RULES.md",
    "uv run .aigenenv/scripts/check_repo.py", "uv run --no-project .aigenenv/scripts/check_scope.py --base HEAD --scope src/ rules/web-ts.md",
    "uv run pytest -q 2>&1", "pnpm install", "rm -rf dist src/old.py", "cp GLOBAL_RULES.md notes.md", "echo x > .claude/skills/mine/SKILL.md",
    "cp .aigenenv/institution/data/점검.toml adoption/점검.toml", "echo x > adoption/점검.toml",
    "echo x > rules/mine.md", "echo x > .claude/agents/mine.md",
    "git commit -F - <<'EOF'\nchange GLOBAL_RULES.md > rules/web-ts.md\nEOF", "cat > notes.md <<'EOF'\nrm GLOBAL_RULES.md\nEOF",
    "echo 'unfinished", "cat > rules/../notes.md", "rm ../other/GLOBAL_RULES.md",
]


@pytest.mark.parametrize("command", CHANGES)
def test_a_command_that_changes_our_file_is_refused(repo, command):
    assert '"deny"' in ask(repo, {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)})


@pytest.mark.parametrize("command", EVERYDAY)
def test_an_everyday_command_is_left_alone(repo, command):
    assert ask(repo, {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}) == ""


@pytest.mark.parametrize("agent", ["claude", *SETTINGS])
def test_the_settings_that_refuse_are_kept_and_the_humans_own_are_not(repo, agent):
    record = repo / ".aigenenv/project.json"
    record.write_text(json.dumps(json.loads(record.read_text(encoding="utf-8")) | {"agent": agent}), encoding="utf-8")

    def refused(command):
        return "deny" in ask(repo, {"tool_input": {"command": command}, "cwd": str(repo)}, agent)

    for name in [".aigenenv/project.json", *SETTINGS.get(agent, [])]:
        assert refused(f"echo x > {name}") and refused(f"rm {name}") and refused(f"python -c \"open('{name}', 'w')\"") and not refused(f"cat {name}")
    for other in [name for key, names in SETTINGS.items() if key != agent for name in names]:
        assert not refused(f"rm {other}")
    for own in [".claude/settings.local.json", "opencode-notes.md", "~/.codex/config.toml", "/home/me/.config/opencode/opencode.json"]:
        assert not refused(f"rm {own}") and not refused(f"python -c \"open('{own}', 'w')\"")


def test_the_folder_where_the_command_starts_counts(repo):
    call = {"tool_input": {"command": "rm web-ts.md"}}
    assert "deny" in ask(repo, {**call, "cwd": str(repo / "rules")}) and not ask(repo, {**call, "cwd": str(repo)})
    copy = repo.with_name("app.worktrees") / "task" / "rules"
    copy.mkdir(parents=True)
    assert "deny" in ask(repo, {**call, "cwd": str(copy)})


def test_each_agents_own_form_is_read(repo):
    file = str(repo / "GLOBAL_RULES.md")
    copilot = {"toolName": "edit", "toolArgs": json.dumps({"path": file}), "cwd": str(repo)}
    assert json.loads(ask(repo, copilot, "copilot"))["permissionDecision"] == "deny"
    assert ask(repo, {**copilot, "toolName": "view"}, "copilot") == ""
    patch = {"toolName": "apply_patch", "toolArgs": "*** Begin Patch\n*** Update File: GLOBAL_RULES.md\n@@\n-a\n+b\n*** End Patch", "cwd": str(repo)}
    assert "deny" in ask(repo, patch, "copilot")
    patch = {"tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: notes.md\n+GLOBAL_RULES.md\n*** End Patch"}, "cwd": str(repo)}
    assert ask(repo, patch, "codex") == ""
    patch["tool_input"]["command"] = patch["tool_input"]["command"].replace("notes.md", ".aigenenv/scripts/check_repo.py")
    assert "deny" in ask(repo, patch, "codex")
    call = {"toolCall": {"name": "write_file", "args": {"Path": file}}, "cwd": str(repo)}
    assert json.loads(ask(repo, call, "antigravity"))["decision"] == "deny"
    call["toolCall"] = {"name": "run_command", "args": {"CommandLine": "rm GLOBAL_RULES.md", "Cwd": str(repo)}}
    assert "deny" in ask(repo, call, "antigravity")
    call["toolCall"] = {"name": "read_file", "args": {"Path": file}}
    assert ask(repo, call, "antigravity") == ""


def test_a_project_folder_that_was_moved_stops_no_command(repo):
    program, arguments = pc.keep_files(pc.Project(repo, "claude", "web-ts", isolated=False))
    call = json.dumps({"tool_input": {"command": "rm GLOBAL_RULES.md"}, "cwd": str(repo)})
    assert '"deny"' in subprocess.run([program, *arguments], input=call, capture_output=True, text=True, check=True).stdout
    repo.rename(repo.with_name("moved"))
    assert subprocess.run([program, *arguments], input=call, capture_output=True, text=True, check=True).stdout == ""


def test_an_unknown_call_or_a_missing_record_stops_nothing(repo):
    assert ask(repo, []) == "" and ask(repo, {}) == ""
    (repo / ".aigenenv/project.json").unlink()
    assert ask(repo, {"tool_input": {"command": "rm GLOBAL_RULES.md"}, "cwd": str(repo)}) == ""
