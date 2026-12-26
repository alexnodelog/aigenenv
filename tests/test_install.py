"""The install scripts, the settings they copy and hosts/ must agree. Installing itself is tested on a real PC (test/)."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import fence
import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = {name: (ROOT / "install" / name).read_text(encoding="utf-8") for name in ("windows.ps1", "linux.sh", "macos.sh")}


def test_every_script_installs_the_same_release():
    releases = {re.search(r"^\$?release\s*=\s*'?(v[\w.-]+)", text, re.MULTILINE | re.IGNORECASE).group(1) for text in SCRIPTS.values()}
    owners = {re.search(r"^\$?repository\s*=\s*'?([\w./-]+)", text, re.MULTILINE | re.IGNORECASE).group(1) for text in SCRIPTS.values()}
    assert len(releases) == 1
    assert len(owners) == 1


def test_files_the_scripts_take_from_here_exist():
    texts = [*SCRIPTS.values(), (ROOT / "install" / "unix.sh").read_text(encoding="utf-8")]
    named = {name for text in texts for name in re.findall(r"(?<![\w/])(?:hosts|install)/[\w/.-]+\.\w+", text, re.ASCII)}
    assert "hosts/windows-shell/bash.cs" in named
    assert [name for name in sorted(named) if not (ROOT / name).is_file()] == []


def test_managed_settings_go_where_hosts_looks_for_them():
    if sys.platform == "win32":
        assert r"GitHubCopilot\managed-settings.json" in SCRIPTS["windows.ps1"]
        assert r"OpenAI\Codex\requirements.toml" in SCRIPTS["windows.ps1"]
        assert r"GitHub\Copilot\policy.d\aigenenv.json" in SCRIPTS["windows.ps1"]
        return
    script = SCRIPTS["macos.sh" if sys.platform == "darwin" else "linux.sh"]
    assert str(fence.MANAGED["copilot"]) in script
    assert str(fence.COPILOT_HOOK) in (ROOT / "install" / "unix.sh").read_text(encoding="utf-8")
    assert str(fence.MANAGED["codex"]) in (ROOT / "install" / "unix.sh").read_text(encoding="utf-8")


@pytest.mark.parametrize(("folder", "asks", "refused"), [("app/src", True, True), ("app", False, False), ("other", True, False)])
def test_copilot_stays_in_the_fence_only_in_a_project(tmp_path, folder, asks, refused):
    (tmp_path / "app" / ".aigenenv").mkdir(parents=True)
    (tmp_path / "app" / ".aigenenv" / "project.json").write_text("{}", encoding="utf-8")
    here = tmp_path / folder
    here.mkdir(parents=True, exist_ok=True)
    hook = json.loads((ROOT / "hosts/copilot/keep-projects-fenced.json").read_text(encoding="utf-8"))["hooks"]["permissionRequest"][0]
    shell = ["powershell.exe", "-NoProfile", "-Command", hook["powershell"]] if sys.platform == "win32" else ["bash", "-c", hook["bash"]]
    request = {"cwd": str(here), "toolName": "bash", "toolInput": {"command": "x", **({"requestSandboxBypass": True} if asks else {})}}
    answer = subprocess.run(shell, input=json.dumps(request, separators=(",", ":")), cwd=here, capture_output=True, text=True, check=True).stdout
    assert (json.loads(answer)["behavior"] == "deny") if refused else (answer.strip() == "")


def test_versions_have_a_hash_for_every_file_that_is_downloaded():
    versions = json.loads((ROOT / "install" / "versions.json").read_text(encoding="utf-8"))
    unix = {f"{system}-{cpu}" for system in ("linux", "darwin") for cpu in ("x64", "arm64")}
    assert set(versions["uv"]["sha256"]) == unix | {"windows-x64"}
    assert set(versions["node"]["sha256"]) == set(versions["pnpm"]["sha256"]) == set(versions["age"]["sha256"]) == unix
    hashes = [value for tool in versions.values() if isinstance(tool, dict) for value in tool.get("sha256", {}).values()]
    assert all(re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes)
    assert len(set(hashes)) == len(hashes)


def test_the_plugin_holds_the_skill():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert (ROOT / market["plugins"][0]["source"] / "SKILL.md").is_file()


@pytest.mark.skipif(sys.platform == "win32", reason="bash scripts")
@pytest.mark.parametrize("name", ["linux.sh", "macos.sh", "unix.sh"])
def test_bash_reads_the_script(name):
    assert subprocess.run(["bash", "-n", ROOT / "install" / name], check=False).returncode == 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell 5.1")
def test_windows_powershell_reads_the_script_and_compiles_the_wrapper(tmp_path):
    code = (
        "$ErrorActionPreference = 'Stop'; $errors = $null;"
        "[void][Management.Automation.Language.Parser]::ParseInput([IO.File]::ReadAllText($env:INSTALLER), [ref]$null, [ref]$errors);"
        "if ($errors) { throw $errors[0].Message };"
        "Add-Type -TypeDefinition ([IO.File]::ReadAllText($env:WRAPPER)) -OutputAssembly $env:OUTPUT -OutputType ConsoleApplication"
    )
    environment = {**os.environ, "INSTALLER": str(ROOT / "install/windows.ps1"), "WRAPPER": str(ROOT / "hosts/windows-shell/bash.cs"), "OUTPUT": str(tmp_path / "bash.exe")}
    subprocess.run([shutil.which("powershell.exe"), "-NoProfile", "-Command", code], env=environment, check=True)
    assert (tmp_path / "bash.exe").is_file()
