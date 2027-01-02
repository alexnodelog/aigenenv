#!/usr/bin/env bash
# Installs AIGenEnv on Ubuntu or macOS as a person would, and tries every coding agent.
# Run by .github/workflows/pc.yml. Not for a PC somebody uses.
set -uo pipefail
checkout="$1"
folder="$HOME/projects"
source="$folder/AIGenEnv"
failures=""

say() { echo "$1"; [ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "$1" >>"$GITHUB_STEP_SUMMARY"; }
check() { # check <name> <command...>
  local name="$1" text; shift
  if text="$("$@" 2>&1)"; then say "- OK $name"; else say "- **FAIL** $name: $(echo "$text" | tail -n 3 | tr '\n' ' ')"; failures="$failures, $name"; fi
}
no_failure_in_log() { # the log is written only at the end of an install
  grep -h "install $system" "$HOME"/.aigenenv/install-*.log && ! grep -h ': 실패$' "$HOME"/.aigenenv/install-*.log
}
install_all() { # the log has the day in its name, and a day may end meanwhile
  rm -f "$HOME"/.aigenenv/install-*.log
  bash "$source/install/$script" --source "$source" --scope "$scope" --agents claude,opencode,codex,copilot --tools "$tools" "$@"
}

case "$(uname -s)" in
  Darwin)
    system=darwin script=macos.sh tools=pnpm,age
    # What a person has after xcode-select --install. GitHub's PC has the whole of Xcode, whose git is slow in a fence.
    [ ! -x /Library/Developer/CommandLineTools/usr/bin/xcrun ] || sudo xcode-select --switch /Library/Developer/CommandLineTools ;;
  *) system=linux script=linux.sh tools=pnpm,pyside,postgresql,age ;;
esac
# GitHub's PCs have these two already, and what is there the script leaves alone.
if [ "$system" = darwin ]; then
  vscode="/Applications/Visual Studio Code.app"; code="$vscode/Contents/Resources/app/bin/code"
  brew uninstall --ignore-dependencies gh >/dev/null 2>&1; sudo rm -rf "$vscode"
else code=code; for name in gh code; do sudo apt-get remove -y -qq "$name" >/dev/null 2>&1; done; fi
hash -r
say "## $(uname -sr)"
check "before: neither gh nor VS Code" bash -c '! command -v gh && ! command -v "$0" && [ ! -e "$0" ]' "$code"
mkdir -p "$folder" && git clone --quiet "$checkout" "$source" && [ -f "$source/install/$script" ] || { echo "::error::git clone failed"; exit 1; }

scope=everywhere
for time in install "install again"; do
  echo "::group::$time"; install_all --yes; echo "::endgroup::"
  check "$time" no_failure_in_log
done
export PATH="/opt/aigenenv/bin:/opt/aigenenv/agents/bin:$PATH"
export UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python UV_TOOL_DIR=/opt/aigenenv/uv-tools UV_TOOL_BIN_DIR=/opt/aigenenv/bin
check "VS Code" "$code" --version
for name in claude opencode codex copilot uv pre-commit pnpm age gh; do check "$name" "$name" --version; done
[ "$system" = darwin ] || check pg_dump pg_dump --version

uv run --no-project "$checkout/tests/pc/try_agents.py" "$folder" && say "- OK coding agents" || { say "- **FAIL** coding agents (the table above)"; failures="$failures, coding agents"; }

# The same PC, changed to projects only, and back.
scope=projects
echo "::group::only projects"; install_all --yes; echo "::endgroup::"
check "change to projects only" no_failure_in_log
check "a project without the fence is named" grep -h '^! .*light-left' "$HOME"/.aigenenv/install-*.log
uv run --no-project "$checkout/tests/pc/try_agents.py" "$folder" --only-projects && say "- OK coding agents, projects only" || { say "- **FAIL** coding agents, projects only"; failures="$failures, projects only"; }
scope=everywhere
echo "::group::back"; yes y | install_all; echo "::endgroup::"
check "change back" no_failure_in_log
check "after the yes that project has the fence" bash -c 'test -f "$0/light-left/.claude/settings.json" && ! grep -h "^! .*light-left" "$HOME"/.aigenenv/install-*.log' "$folder"
uv run --no-project "$checkout/tests/pc/try_agents.py" "$folder" --elsewhere && say "- OK coding agents, changed back" || { say "- **FAIL** coding agents, changed back"; failures="$failures, changed back"; }

echo "::group::uninstall"; bash "$source/install/$script" --source "$source" --uninstall --yes; echo "::endgroup::"
check "uninstall: the menu icon" test -z "$(find "$HOME/Desktop" "$HOME/.local/share/applications" -name '*AIGenEnv.*' 2>/dev/null)"
check "uninstall: my own settings" test -z "$(grep -ls 'permissions.elsewhere\|strictAllowlist\|only-projects\|failIfUnavailable\|AIGENENV_WORKTREES' "$HOME/.codex/config.toml" "$HOME/.claude/settings.json" "$HOME/.copilot/settings.json" "$HOME/.copilot/hooks/aigenenv.json")"
check "uninstall: the project-setup skill" test -z "$(find "$HOME/.agents" "$HOME/.gemini/config" "$HOME/.claude/plugins" "$HOME/.codex" "$HOME/.copilot" -path '*project-setup*' 2>/dev/null; grep -ls 'aigenenv@aigenenv' "$HOME/.claude/settings.json" "$HOME/.claude/plugins/installed_plugins.json" "$HOME/.codex/config.toml" "$HOME/.copilot/settings.json")"
check "uninstall: the projects' fence settings" test -z "$(ls "$folder"/*/.claude/settings.json "$folder"/*/.codex/config.toml 2>/dev/null)"
check "uninstall: VS Code stays" "$code" --version
[ "$system" = linux ] || check "uninstall: gh" test ! -e /opt/aigenenv/bin/gh
check "uninstall: programs" test ! -e /opt/aigenenv
check "uninstall: managed settings" test ! -e /etc/codex/requirements.toml

[ -z "$failures" ] || { echo "::error::Failed:${failures#,}"; exit 1; }
