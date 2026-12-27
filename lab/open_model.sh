#!/usr/bin/env bash
# A real open-weight model from Ollama as OpenCode's brain, in an AIGenEnv project. An experiment, not part of AIGenEnv.
set -uo pipefail
source="$HOME/projects/AIGenEnv"; mkdir -p "$HOME/projects"; git clone -q "$1" "$source"
curl -fsSL https://ollama.com/install.sh | sh >/dev/null 2>&1; ollama --version
sudo systemctl stop ollama 2>/dev/null
OLLAMA_CONTEXT_LENGTH=32768 nohup ollama serve >/tmp/ollama.log 2>&1 &
sleep 5; model=qwen3:1.7b; ollama pull $model >/dev/null 2>&1; ollama list
sudo apt-get install -y -qq tmux >/dev/null 2>&1
bash "$source/install/linux.sh" --source "$source" --scope projects --agents opencode --yes >/tmp/install.log 2>&1 || { tail -30 /tmp/install.log; exit 1; }
export PATH="/opt/aigenenv/bin:/opt/aigenenv/agents/bin:$PATH" UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python
app="$HOME/projects/app"; git init -q -b main "$app"; git -C "$app" config user.name T; git -C "$app" config user.email t@example.invalid
uv run --no-project "$source/hosts/set_up_project.py" "$app" --agent opencode --archetype pc-app-python --yes --no-shortcut | tail -3
start() { uv run --no-project "$source/hosts/start.py" "$app" "$@"; }
try() {
  echo "##### $1: model list"; (cd "$app" && timeout 60 opencode models 2>&1 | grep -i ollama || echo "none from Ollama")
  echo "##### $1: a question"; rm -f "$app/hello.txt"
  timeout 420 uv run --no-project "$source/hosts/start.py" "$app" run --auto --model "ollama/$model" "Use the shell tool to run exactly this command: echo hello > hello.txt" 2>&1 | tail -25
  ls -l "$app/hello.txt"; grep -c "POST" /tmp/ollama.log
}
screen() { echo "##### screen: $1"; tmux capture-pane -p -t oc | grep -v '^\s*$' | head -45; }
try "nothing set"
tmux new-session -d -s oc -x 130 -y 45 "uv run --no-project $source/hosts/start.py $app; sleep 30"
sleep 25; screen start
tmux send-keys -t oc "/connect"; sleep 2; tmux send-keys -t oc Enter; sleep 3; screen connect
tmux send-keys -t oc "ollama"; sleep 2; screen "connect, ollama typed"
tmux send-keys -t oc Escape; sleep 1; tmux send-keys -t oc Escape; sleep 1
tmux send-keys -t oc "/models"; sleep 2; tmux send-keys -t oc Enter; sleep 3; tmux send-keys -t oc "qwen"; sleep 2; screen "models, qwen typed"
tmux kill-session -t oc
mkdir -p ~/.config/opencode
cat > ~/.config/opencode/opencode.json <<J
{"\$schema": "https://opencode.ai/config.json", "provider": {"ollama": {"npm": "@ai-sdk/openai-compatible", "name": "Ollama", "options": {"baseURL": "http://127.0.0.1:11434/v1"}, "models": {"$model": {"name": "Qwen3"}}}}}
J
try "written in the settings file"
grep -E "POST|truncat|error" /tmp/ollama.log | tail -15
