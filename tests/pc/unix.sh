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

# The same PC in every direction: projects only (P), other folders too (E), and the light install without a fence (L).
change() { # change <P, E or L> [options of try_agents.py]: "yes" to every question of the script
  case "$1" in P) scope=projects ;; E) scope=everywhere ;; L) scope=light ;; esac
  local name="$now to $1"; now="$1"; shift
  echo "::group::change $name"; yes y | install_all; echo "::endgroup::"
  check "change $name" no_failure_in_log
  check "change $name: nothing to look at first" bash -c '! grep -h "^! .*light-\|^! .*fence-" "$HOME"/.aigenenv/install-*.log'
  if [ "$now" = L ]; then check "change $name: no settings of ours" bash -c '! ls "$0"/*/.claude/settings.json /etc/codex/requirements.toml /etc/claude-code/managed-settings.d/aigenenv.json 2>/dev/null && ! grep -ls "permissions.elsewhere\|strictAllowlist\|only-projects\|AIGENENV_WORKTREES" "$HOME/.codex/config.toml" "$HOME/.claude/settings.json" "$HOME/.copilot/settings.json"' "$folder"
  else check "change $name: every project has the fence" bash -c 'for file in "$HOME"/.aigenenv/projects/*/here.json; do grep -q "\"isolated\": true" "$file" || exit 1; done'; fi
  [ $# = 0 ] || if uv run --no-project "$checkout/tests/pc/try_agents.py" "$folder" "$@"; then say "- OK coding agents, $name"; else say "- **FAIL** coding agents, $name"; failures="$failures, coding agents $name"; fi
}
now=E
echo "::group::nobody to ask"; install_all --yes; echo "::endgroup::"
check "a project without the fence is named" grep -h '^! .*light-left' "$HOME"/.aigenenv/install-*.log
change P --only-projects
change L --light
change E --elsewhere
change L
change P
change E --elsewhere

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
