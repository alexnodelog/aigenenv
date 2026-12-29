"""Runs set_up_project against temporary folders. The fence itself is tested on a real PC (test/)."""

import json
import re
import subprocess
import sys
import tomllib

import fence
import pc
import pytest
import set_up_project as setup
import start
from build_entry import antigravity_parts, in_parts

AGENTS = list(setup.HOSTS)


@pytest.fixture
def home(tmp_path, monkeypatch):
    folder = tmp_path / "users" / "home"  # Windows refuses a project beside a user folder
    folder.mkdir(parents=True)
    monkeypatch.setattr(pc, "HOME", folder)
    monkeypatch.setattr(pc, "PRIVATE", folder / ".aigenenv")
    monkeypatch.setattr(pc, "COMMAND_LOG", folder / ".aigenenv" / "logs")
    monkeypatch.setattr(pc, "GIVEN", folder / ".aigenenv" / "added-settings.json")
    monkeypatch.setattr(fence, "problem", lambda agent: "")
    for name, value in {"user.name": "Tester", "user.email": "tester@example.invalid"}.items():
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{name == 'user.email':d}", name)
        monkeypatch.setenv(f"GIT_CONFIG_VALUE_{name == 'user.email':d}", value)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    return folder


@pytest.fixture
def repo(tmp_path, home):
    return tmp_path / "projects" / "app"


def set_up(repo, *arguments):
    setup.run(setup.parse([str(repo), "--yes", "--no-shortcut", *arguments]))


def status(repo):
    return subprocess.run(["git", "-C", repo, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout


def files_of(repo):
    return {path.relative_to(repo).as_posix() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts}


@pytest.mark.parametrize("agent", AGENTS)
def test_new_project_is_committed_and_running_again_changes_nothing(repo, agent, capsys):
    set_up(repo, "--agent", agent, "--archetype", "web-python", "--modules", "ai-api")
    assert status(repo) == ""
    head = setup.git(repo, "rev-parse", "HEAD")
    set_up(repo)
    assert setup.git(repo, "rev-parse", "HEAD") == head
    assert json.loads((repo / setup.RECORD).read_text())["rules"] == [
        "GLOBAL_RULES.md", "rules/web-python.md", "rules/module-ai-api.md", "rules/module-deployment.md",
    ]
    assert 'exclude-newer = "7 days"\ncache-dir = ".aigenenv/cache/uv"\n' in (repo / "pyproject.toml").read_text()


def test_antigravity_gets_the_rules_in_files_it_loads_and_a_list_to_read(repo):
    set_up(repo, "--agent", "antigravity", "--archetype", "web-api", "--modules", "ai-api")
    parts = {rule: [repo / part for part in antigravity_parts(rule)] for rule in ("GLOBAL_RULES.md", "rules/web-api.md")}
    front = "---\ntrigger: always_on\n---\n\n"
    for rule, files in parts.items():
        texts = [file.read_text(encoding="utf-8") for file in files]
        assert all(text.startswith(front) and len(text.encode()) < 24_000 for text in texts)
        assert "".join(text.removeprefix(front) for text in texts) == (repo / rule).read_text(encoding="utf-8")
    assert {file for files in parts.values() for file in files} == set((repo / ".agents/rules").iterdir())
    for file in ("AGENTS.md", ".agents/agents/builder/agent.md"):
        assert "- `rules/module-ai-api.md`\n" in (repo / file).read_text(encoding="utf-8")


def test_every_rule_fits_the_files_antigravity_loads():
    rules = [pc.AIGENENV / "GLOBAL_RULES.md", *(pc.AIGENENV / "rules").glob("*.md")]
    for file in rules:
        name = file.relative_to(pc.AIGENENV).as_posix()
        if parts := antigravity_parts(name):
            assert all(len(text.encode()) < 23_900 for text in in_parts(file.read_text(encoding="utf-8"), len(parts))), name


def test_the_place_of_the_icon_stays_when_the_agent_changes(repo):
    set_up(repo, "--agent", "claude", "--place", "vscode")
    set_up(repo, "--agent", "codex")
    project = setup.load_project(repo)
    assert (project.agent, project.place) == ("codex", "vscode")


@pytest.mark.parametrize(("own", "expected"), [
    (None, '{\n  "chat.disableAIFeatures": true\n}\n'),
    ("{}", '{\n  "chat.disableAIFeatures": true}'),
    ('// mine {\n{\n  "a": 1, // one\n}\n', '// mine {\n{\n  "chat.disableAIFeatures": true,\n  "a": 1, // one\n}\n'),
    ('{\n  // none yet\n}\n', '{\n  "chat.disableAIFeatures": true\n  // none yet\n}\n'),
    ('{ "chat.disableAIFeatures": false }', '{ "chat.disableAIFeatures": false }'),
])
@pytest.mark.parametrize("ignored", [False, True])
def test_the_editors_own_chat_is_off_in_a_project_and_other_settings_stay(repo, own, expected, ignored):
    file = repo / ".vscode" / "settings.json"
    if own is not None:
        file.parent.mkdir(parents=True)
        file.write_text(own, encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        if ignored:
            (repo / ".gitignore").write_text(".vscode/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "--all"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "own"], check=True)
    set_up(repo, "--agent", "claude")
    set_up(repo)
    assert file.read_text(encoding="utf-8") == expected


@pytest.mark.parametrize("agent", [name for name in AGENTS if name != "copilot"])  # Copilot has no settings in the project
def test_a_changed_protection_file_is_found_before_the_start(repo, agent):
    set_up(repo, "--agent", agent, "--archetype", "web-python")
    project = setup.load_project(repo)
    assert start.changed_settings(project) == []
    for path in [*(repo / name for name in setup.HOSTS[agent].files(project)), *setup.HOSTS[agent].private_files(project)]:
        own = path.read_text(encoding="utf-8")
        path.write_text(f"{own} ", encoding="utf-8")
        assert start.changed_settings(project) == [str(path)]
        path.write_text(own, encoding="utf-8")


def test_codex_without_the_fence_keeps_our_rules_unless_the_human_set_limits(repo, home):
    set_up(repo, "--agent", "codex", "--not-isolated")
    settings = tomllib.loads((repo / ".codex/config.toml").read_text(encoding="utf-8"))
    profile = settings["permissions"][settings["default_permissions"]]
    assert profile["extends"] == ":workspace" and str(repo / "GLOBAL_RULES.md") in profile["filesystem"]
    file = home / ".codex" / "config.toml"
    file.parent.mkdir(exist_ok=True)
    file.write_text("[sandbox_workspace_write]\nnetwork_access = true\n", encoding="utf-8")
    set_up(repo, "--not-isolated")
    settings = tomllib.loads((repo / ".codex/config.toml").read_text(encoding="utf-8"))
    assert "permissions" not in settings and "keep_files.py codex" in settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    host, project = setup.HOSTS["codex"], setup.load_project(repo)
    assert "Trust all" in host.notice(project)
    file.write_text(f"[hooks.state.{json.dumps(str(repo / '.codex/config.toml') + ':pre_tool_use:0:0')}]\ntrusted_hash = \"x\"\n", encoding="utf-8")
    assert host.notice(project) == ""


def test_codex_trusts_the_project_and_keeps_an_answer_already_given(repo, home):
    file = home / ".codex" / "config.toml"
    set_up(repo, "--agent", "codex")
    assert tomllib.loads(file.read_text(encoding="utf-8"))["projects"][str(repo)] == {"trust_level": "trusted"}
    text = file.read_text(encoding="utf-8").replace('"trusted"', '"untrusted"')
    file.write_text(text, encoding="utf-8")
    set_up(repo)
    assert file.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("previous", AGENTS)
@pytest.mark.parametrize("agent", AGENTS)
def test_switching_leaves_only_the_new_agents_files(tmp_path, home, previous, agent):
    switched, fresh = tmp_path / "a" / "app", tmp_path / "b" / "app"
    set_up(switched, "--agent", previous)
    set_up(switched, "--agent", agent)
    set_up(fresh, "--agent", agent)
    # Claude Code keeps this person's own answers in that file too, so it stays.
    assert files_of(switched) - {".claude/settings.local.json"} == files_of(fresh) - {".claude/settings.local.json"}
    assert status(switched) == ""


def test_a_file_of_the_humans_own_is_not_overwritten(repo):
    subprocess.run(["git", "init", "--quiet", repo], check=True)
    (repo / "CLAUDE.md").write_text("mine")
    with pytest.raises(pc.SetupError, match="CLAUDE.md"):
        set_up(repo, "--agent", "claude")
    assert (repo / "CLAUDE.md").read_text() == "mine"


def test_claude_gets_the_tasks_folder_from_its_file_for_one_pc(repo):
    local = repo / ".claude" / "settings.local.json"
    set_up(repo, "--agent", "claude")
    local.write_text('{"permissions": {"allow": ["WebSearch"]}}')
    set_up(repo)
    assert json.loads(local.read_text())["permissions"] == {"allow": ["WebSearch"], "additionalDirectories": [f"{repo}.worktrees"]}
    assert status(repo) == ""


def test_uncommitted_change_stops_the_run(repo):
    set_up(repo, "--agent", "claude")
    (repo / "GLOBAL_RULES.md").write_text("changed")
    with pytest.raises(pc.SetupError, match="커밋하지 않은"):
        set_up(repo, "--agent", "codex")


def test_the_humans_settings_are_kept_and_copied(repo, home):
    settings = home / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text('{"theme": "dark", "sandbox": {"network": {"allowedDomains": ["mine.example"]}}}')
    set_up(repo, "--agent", "claude")
    after = json.loads(settings.read_text())
    assert after["theme"] == "dark"
    assert "disableAutoMode" not in after  # The user settings apply to every folder; the project turns it off for itself.
    assert json.loads((repo / ".claude" / "settings.json").read_text())["disableAutoMode"] == "disable"
    assert "mine.example" in after["sandbox"]["network"]["allowedDomains"]
    assert "dark" in (settings.parent / "settings.json.before-aigenenv").read_text()


def test_a_model_in_the_tier_table_gets_its_own_definition(repo):
    set_up(repo, "--agent", "codex")
    with (repo / setup.TIERS).open("a") as table:
        table.write("deep: some-model\n")
    set_up(repo)
    text = (repo / ".codex/agents/planner-deep.toml").read_text()
    assert 'model = "some-model"' in text
    assert status(repo) == ""


def test_no_fence_stops_unless_the_human_chose_that(repo, monkeypatch):
    monkeypatch.setattr(fence, "problem", lambda agent: "no fence here")
    with pytest.raises(pc.SetupError, match="no fence here"):
        set_up(repo, "--agent", "claude")
    set_up(repo, "--agent", "claude", "--not-isolated")
    assert not (repo / ".claude/settings.json").exists()
    assert setup.load_project(repo).isolated is False


@pytest.mark.parametrize("agent", AGENTS)
def test_without_the_install_script_the_project_brings_what_it_needs(repo, home, tmp_path, monkeypatch, agent):
    monkeypatch.setattr(pc, "PROGRAMS", tmp_path / "missing")
    set_up(repo, "--agent", agent, "--not-isolated")
    skill = f"{setup.HOSTS[agent].SKILLS}/project-setup/SKILL.md"
    assert (repo / skill).is_file() and f"/{skill}" in (repo / ".gitignore").read_text(encoding="utf-8")
    assert "UV_PYTHON_DOWNLOADS" not in pc.start_environment(setup.load_project(repo))
    assert "--not-isolated" in (repo / setup.COMMAND).read_text(encoding="utf-8")
    monkeypatch.setattr(fence, "problem", lambda agent: "")
    set_up(repo, "--agent", agent)
    assert not (repo / skill).exists()


@pytest.mark.parametrize("agent", AGENTS)
def test_without_the_fence_approvals_and_limits_stay_the_humans(repo, home, agent):
    set_up(repo, "--agent", agent, "--not-isolated")
    project = setup.load_project(repo)
    host = setup.HOSTS[agent]
    allowed = {"claude": [], "opencode": ["opencode.json", ".opencode/plugins/aigenenv-keep.js"], "codex": [".codex/config.toml"],
               "copilot": [".github/hooks/aigenenv.json"], "antigravity": []}
    assert list(host.files(project)) == allowed[agent]
    assert not (repo / ".vscode/settings.json").exists()
    assert not any((home / folder).exists() for folder in (".claude", ".codex", ".copilot", ".gemini"))
    # The only refusals are for AIGenEnv's own files, and nothing asks.
    said = json.dumps([host.files(project), {str(path): value for path, value in host.private_files(project).items()},
                       {str(path): value for path, value in host.user_files(project).items()}, host.start(project)])
    assert not [word for word in ('"ask"', "approval", "sandbox", "disableAutoMode", "allowNonWorkspaceAccess", ".env") if word in said]
    assert ("skills/discover" in said.replace("\\\\", "/")) == (agent != "codex")
    start.check(project)


def test_without_the_fence_the_humans_own_permissions_in_the_project_stay(repo):
    set_up(repo, "--agent", "claude", "--not-isolated")
    file = repo / ".claude/settings.local.json"
    own = json.loads(file.read_text()) | {"permissions": {"allow": ["Bash(git status)"]}}
    file.write_text(json.dumps(own))
    set_up(repo, "--not-isolated")
    assert json.loads(file.read_text())["permissions"]["allow"] == ["Bash(git status)"]


@pytest.mark.parametrize("agent", AGENTS)
def test_windows_settings_are_made(repo, home, tmp_path, monkeypatch, agent):
    monkeypatch.setattr(pc, "WINDOWS", True)
    monkeypatch.setattr(pc, "SYSTEM_PROGRAMS", [tmp_path / "Program Files"])
    project = pc.Project(repo, agent, "web-ts")
    host = setup.HOSTS[agent]
    text = "".join(setup.as_text(value) for value in [*host.files(project).values(), *host.private_files(project).values(), *host.user_files(project).values()])
    expected = {"claude": "allowLocalBinding", "opencode": json.dumps(str(pc.WRAPPER)), "codex": 'sandbox = "mxc"', "copilot": "readwritePaths", "antigravity": "enableTerminalSandbox"}
    assert expected[agent] in text


def test_copilot_has_its_own_folder_in_a_project(repo, home):
    signed_in = home / ".copilot" / "config.json"
    signed_in.parent.mkdir(parents=True, exist_ok=True)
    signed_in.write_text("{}", encoding="utf-8")
    set_up(repo, "--agent", "copilot")
    own = home / ".aigenenv" / "copilot"
    sandbox = json.loads((own / "settings.json").read_text(encoding="utf-8"))["sandbox"]
    assert sandbox["enabled"] is True and sandbox["allowBypass"] is False
    assert [path.name for path in (home / ".copilot").iterdir()] == ["config.json"]  # nothing for other folders
    _, environment = setup.HOSTS["copilot"].start(setup.load_project(repo))
    assert environment["COPILOT_HOME"] == str(own) and (own / "config.json").is_file()


def test_backups_and_their_key_stay_out_of_git(repo):
    set_up(repo, "--agent", "claude")
    names = ["db.dump", "db.sql.gz", "db.dump.age", "backup-key.txt", "backup-key.pub"]
    result = subprocess.run(["git", "-C", repo, "check-ignore", *names], capture_output=True, text=True, check=False)
    assert result.stdout.split() == names[:-1]


def test_the_command_file_names_the_installer_of_this_pc(repo):
    set_up(repo, "--agent", "codex")
    text = (repo / setup.COMMAND).read_text(encoding="utf-8")
    name = {"win32": "windows.ps1", "darwin": "macos.sh"}.get(sys.platform, "linux.sh")
    assert name in text and "codex" in text and "<tools>" in text


def test_what_the_tools_leave_is_ignored(repo):
    set_up(repo, "--agent", "claude")
    for name in ("src/app/__pycache__/a.cpython-313.pyc", ".ruff_cache/x", ".mypy_cache/x", ".pytest_cache/x", ".coverage"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x")
    status = subprocess.run(["git", "-C", repo, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    assert status == ""


def test_text_after_our_part_of_gitignore_is_kept(repo):
    set_up(repo, "--agent", "claude")
    with (repo / ".gitignore").open("a") as file:
        file.write("*.secret\n")
    subprocess.run(["git", "-C", repo, "commit", "-qam", "x"], check=True)
    set_up(repo, "--agent", "codex")
    lines = (repo / ".gitignore").read_text().splitlines()
    assert "*.secret" in lines and "/.codex/config.toml" in lines and "/.claude/settings.json" not in lines


def test_reference_for_an_own_rule_goes_away_with_an_archetype(repo):
    set_up(repo, "--agent", "claude")
    reference = repo / setup.REFERENCE
    assert {"project-rule.md", "TECH_STACK.md", "web-python.md"} <= {file.name for file in reference.iterdir()}
    assert "set_up_project.py" in (repo / setup.COMMAND).read_text()
    assert status(repo) == ""
    set_up(repo, "--archetype", "web-python")
    assert not reference.exists()
    assert status(repo) == ""


def test_every_skill_a_module_brings_exists():
    names = [name for skills in setup.SKILLS_FOR.values() for name in skills]
    assert [name for name in names if not (setup.pc.AIGENENV / "skills" / name / "SKILL.md").is_file()] == []


def test_docgen_brings_its_skills_and_ai_api(repo):
    set_up(repo, "--agent", "claude", "--archetype", "pc-app-python", "--modules", "docgen")
    assert "rules/module-ai-api.md" in json.loads((repo / setup.RECORD).read_text())["rules"]
    assert {f".claude/skills/{name}/SKILL.md" for name in setup.SKILLS_FOR["docgen"]} <= files_of(repo)


def test_a_skill_comes_with_its_folders_and_without_python_leftovers(tmp_path, monkeypatch):
    names = ("skills/rag-documents/SKILL.md", "skills/rag-documents/readers/a.py", "skills/rag-documents/readers/__pycache__/a.pyc")
    for name in names:
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"\xff\xfe" if name.endswith("pyc") else b"text")
    monkeypatch.setattr(pc, "AIGENENV", tmp_path)
    monkeypatch.setattr(pc.Project, "rules", [])
    copied = setup.copied_files(pc.Project(tmp_path, "claude", modules=("rag",)))
    assert sorted(copied) == [".claude/skills/rag-documents/SKILL.md", ".claude/skills/rag-documents/readers/a.py"]


def test_an_app_gets_the_institution_module_when_it_is_finished(repo):
    set_up(repo, "--agent", "claude", "--archetype", "web-python", "--modules", "ai-api")
    set_up(repo, "--modules", "module-ai-api,module-deployment,institution")
    assert status(repo) == ""
    assert "rules/module-institution.md" in (repo / "CLAUDE.md").read_text(encoding="utf-8")
    assert json.loads((repo / setup.RECORD).read_text(encoding="utf-8"))["modules"] == ["module-ai-api", "module-deployment", "module-institution"]


def test_the_institution_files_come_only_with_their_module(tmp_path):
    def names(*modules):
        return set(setup.copied_files(pc.Project(tmp_path, "claude", modules=modules)))

    added = names("module-institution") - names()
    assert {".aigenenv/scripts/institution_docs.py", ".aigenenv/institution/data/점검.toml", "SECURE_CODING.md",
            ".claude/skills/institution-prep/SKILL.md"} <= added
    assert sum(name.startswith(".aigenenv/institution/templates/") for name in added) == 65
    assert not any("institution" in name for name in names())
    kept = [".aigenenv/institution/**", "SECURE_CODING.md"]
    assert set(kept) <= set(pc.own_files(pc.Project(tmp_path, "claude", modules=("module-institution",)), ".claude/skills", "{}"))
    assert not set(kept) & set(pc.own_files(pc.Project(tmp_path, "claude"), ".claude/skills", "{}"))


@pytest.mark.parametrize("agent", ["claude", "opencode", "codex", "copilot", "antigravity"])
def test_the_fence_keeps_the_rules_scripts_and_forms(tmp_path, agent):
    project = pc.Project(tmp_path, agent, "web-ts", ("module-institution",), "")
    host = setup.HOSTS[agent]
    fence = json.dumps([setup.as_text(host.files(project)), *map(setup.as_text, host.private_files(project).values()), *map(setup.as_text, host.user_files(project).values())])
    for path in ["GLOBAL_RULES.md", "rules/web-ts.md", ".aigenenv/scripts", ".aigenenv/institution", "SECURE_CODING.md", ".aigenenv/project.json"]:
        assert path in re.sub(r"\\+", "/", fence)  # Windows writes its paths with backslashes
