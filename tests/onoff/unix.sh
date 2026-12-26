#!/usr/bin/env bash
set -uo pipefail
source="$HOME/projects/AIGenEnv"; mkdir -p "$HOME/projects"; git clone -q "$1" "$source"
case "$(uname -s)" in Darwin) script=macos.sh; sudo xcode-select --switch /Library/Developer/CommandLineTools ;; *) script=linux.sh ;; esac
bash "$source/install/$script" --source "$source" --agents codex,copilot --yes || exit 1
export PATH="/opt/aigenenv/bin:/opt/aigenenv/agents/bin:$PATH" UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python
uv run --no-project "$1/tests/onoff/try_onoff.py" "$source" "$HOME/projects" codex,copilot
