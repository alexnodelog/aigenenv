#!/usr/bin/env bash
set -uo pipefail
source="$HOME/projects/AIGenEnv"; mkdir -p "$HOME/projects"; git clone -q "$1" "$source"
case "$(uname -s)" in Darwin) script=macos.sh; sudo xcode-select --switch /Library/Developer/CommandLineTools ;; *) script=linux.sh ;; esac
bash "$source/install/$script" --source "$source" --scope "${SCOPE:-everywhere}" --agents "$2" --yes || exit 1
export PATH="/opt/aigenenv/bin:/opt/aigenenv/agents/bin:$PATH" UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python
if [ -n "${AGY_PLACE:-}" ]; then
  mkdir -p "$HOME/.gemini/bin"; cp "$HOME/.local/bin/agy" "$HOME/$AGY_PLACE"
  if [ -n "${RULE:-}" ]; then sed "s#profile aigenenv-antigravity \"[^\"]*\"#profile aigenenv-antigravity-panel \"$HOME/$AGY_PLACE\"#; s#local/aigenenv-antigravity#local/aigenenv-antigravity-panel#" /etc/apparmor.d/aigenenv-antigravity | sudo tee /etc/apparmor.d/aigenenv-antigravity-panel; sudo systemctl reload apparmor; fi
fi
if [ -n "${HARNESS:-}" ]; then f=/etc/github-copilot/managed-settings.json; ls /etc/github-copilot; python3 -c "import json;d=json.load(open('$f'));d['vscode']={'allowedHarnesses':[]};print(json.dumps(d))" | sudo tee "$f.new"; sudo mv "$f.new" "$f"; sudo chmod 644 "$f"; fi
[ ! -d "$HOME/.config/opencode" ] || sudo chown -R "$(id -u)" "$HOME/.config/opencode"
uv run --no-project "$1/lab/$3" "$source" "$HOME/projects"
