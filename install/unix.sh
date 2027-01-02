# The part of the install that Linux and macOS share. linux.sh and macos.sh load it; it is not run by itself.
# Works with the bash 3.2 that macOS has.

programs=/opt/aigenenv
record="$programs/installed.txt"
agents_dir="$programs/agents"
bin="$programs/bin"
rows=()      # id|name|version|state(new or have)|why|how|note
results=()   # id|ok or the reason
work=""

fail() { echo "오류: $*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }
chosen() { case ",$agents," in *",$1,"*) return 0 ;; esac; return 1; }
tool() { case ",$tools," in *",$1,"*) return 0 ;; esac; return 1; }

# One value of versions.json: version_of uv sha256 linux-x64
value_of() { python3 -I -c 'import json,sys
value = json.load(open(sys.argv[1]))
for name in sys.argv[2:]: value = value[name]
print(value)' "$work/versions.json" "$@"; }

source_file() {
  mkdir -p "$(dirname "$work/$1")"
  if [ -n "$source_dir" ]; then cp "$source_dir/$1" "$work/$1"
  else curl -fsSL --proto '=https' -o "$work/$1" "https://raw.githubusercontent.com/$repository/$release/$1"; fi
}

package_version() {
  python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$agents_dir/lib/node_modules/$1/package.json" 2>/dev/null || true
}

# Older versions of age can neither lock nor open with the keys that 1.4 makes.
age_ready() { PATH="$bin:$PATH" age --version 2>/dev/null | grep -Eq '^v?(1\.([4-9]|[1-9][0-9]+)|[2-9][0-9]*)\.'; }

have_if() { if "$@" >/dev/null 2>&1; then echo have; else echo new; fi; }
add_row() { rows+=("$1|$2|$3|$4|$5|$6|${7:-}"); }

agent_name() {
  case "$1" in
    claude) echo "Claude Code" ;; opencode) echo "OpenCode" ;; codex) echo "Codex CLI" ;;
    copilot) echo "GitHub Copilot CLI" ;; antigravity) echo "Antigravity CLI" ;;
  esac
}

installed_agent() { if [ "$1" = antigravity ]; then [ -f "$record" ] && [ -x "$HOME/.local/bin/agy" ]; else [ -e "$agents_dir/bin/$1" ]; fi; }

ask_agents() {
  echo "어떤 코딩 에이전트를 쓸까요?"
  local names=(claude opencode codex copilot antigravity) i answer number now=""
  for i in 0 1 2 3 4; do echo "  $((i + 1)). $(agent_name "${names[$i]}")"; if installed_agent "${names[$i]}"; then now="$now${now:+,}$((i + 1))"; fi; done
  while [ -z "$agents" ]; do
    read -r -p "번호(여러 개는 1,3처럼${now:+, 그냥 Enter는 지금 설치된 $now}): " answer
    answer="${answer:-$now}"
    for number in ${answer//,/ }; do
      case "$number" in [1-5]) chosen "${names[$((number - 1))]}" || agents="$agents${agents:+,}${names[$((number - 1))]}" ;; *) agents=""; break ;; esac
    done
    [ -n "$agents" ] || echo "목록에 있는 번호만 쓰세요."
  done
}

show_choices() {
  cat <<'EOF'

AIGenEnv 설치

먼저 볼 것 1: 무료 계정
  Claude Code는 무료 계정으로 쓸 수 없습니다.
  나머지 넷은 무료로 쓸 수 있고, 사용량 제한이 있습니다.

먼저 볼 것 2: 코딩 에이전트를 쓰는 곳
  1. AIGenEnv 전용 (기본)
     AIGenEnv 프로젝트에서만 코딩 에이전트를 씁니다. 다른 폴더에서는 일하지 않습니다. 가장 안전합니다.
     프로젝트는 바탕 화면의 아이콘으로 엽니다. 코딩 에이전트 창에서 열지, VS Code에서 열지는 프로젝트를 만들 때 고릅니다.
  2. AIGenEnv + 일반 폴더 함께 사용
     다른 폴더에서도 코딩 에이전트를 쓸 수 있습니다. 단, 그곳은 AIGenEnv가 보호하지 않습니다.
     AIGenEnv 프로젝트를 여는 방법은 1번과 같습니다.
EOF
}

ask_scope() {
  local answer now="" now_number=1 numbers=1/2
  [ ! -f "$programs/scope.txt" ] || now="$(cat "$programs/scope.txt")"
  case "$now" in projects) echo "지금은 1번입니다." ;; everywhere) echo "지금은 2번입니다."; now_number=2 ;; light) echo "지금은 3번입니다."; now_number=3 ;; esac
  if [ -n "$now" ]; then
    numbers=1/2/3
    echo "  3. 가벼운 설치로 바꾸기 (내 PC 보호 없음)"
    echo "     룰과 스킬만 쓰고, 승인과 차단은 코딩 에이전트의 내 설정을 따릅니다. 이미 만든 프로젝트의 보호도 꺼집니다."
  fi
  while [ -z "$scope" ]; do
    read -r -p "코딩 에이전트를 어디에 쓸까요? 나중에 이 설치를 다시 실행해 바꿀 수 있습니다. ($numbers, 그냥 Enter는 ${now_number}) " answer
    case "${answer:-$now_number}" in 1) scope=projects ;; 2) scope=everywhere ;; 3) [ -n "$now" ] && scope=light ;; esac
    [ -n "$scope" ] || echo "$numbers 중에서 쓰세요."
  done
}

# Agents somebody used here before AIGenEnv. Copilot inside VS Code leaves no sign that can be read here.
used_before() {
  local agent place used=""
  [ ! -f "$record" ] || return 0
  for agent in ${agents//,/ }; do
    case "$agent" in
      claude) place="$HOME/.claude" ;; opencode) place="$HOME/.config/opencode" ;; codex) place="$HOME/.codex" ;;
      copilot) place="$HOME/.copilot" ;; antigravity) place="$HOME/.gemini" ;;
    esac
    [ ! -d "$place" ] || used="$used${used:+, }$(agent_name "$agent")"
  done
  [ -z "$used" ] || echo "- 이 PC에서 이미 쓰던 흔적이 있습니다: $used. 아래 제한이 지금 쓰는 방식에도 적용됩니다."
}

show_limits() {
  if [ "$scope" = light ]; then
    echo "- 내 PC 보호가 꺼집니다. 에이전트의 명령이 이 PC의 내 파일을 볼 수 있으니, 에이전트가 묻는 승인을 직접 읽고 판단해야 합니다."
    echo "- 내 계정의 에이전트 설정에서 AIGenEnv가 더한 보호 설정을 뺍니다. 직접 정한 설정은 그대로입니다."
    echo "- 오픈소스 모델 전용으로 쓰던 프로젝트는 오픈소스 모델로 바뀝니다. 상용 AI 모델로도 바꿀 수 있는 상태가 됩니다."
    echo "- 프로젝트의 코드, 룰, 스킬과 설치된 프로그램은 그대로입니다. 보호를 다시 켜려면 이 설치를 다시 실행해 1번이나 2번을 고릅니다."
    return
  fi
  if chosen claude; then echo "- Claude Code: 프로젝트에서는 묻지 않고 알아서 실행하는 방식(auto mode)을 쓸 수 없습니다."; fi
  if chosen opencode; then echo "- OpenCode: VS Code에서는 확장을 설치하면 파일이 열리는 자리 옆에 OpenCode 화면이 열립니다(매뉴얼 03)."; fi
  if chosen codex; then echo "- Codex: 전체 접근 방식을 쓸 수 없습니다."; fi
  if chosen copilot; then echo "- Copilot: 승인을 모두 건너뛰는 방식(--yolo)을 쓸 수 없습니다. VS Code에서 쓰려면 프로젝트를 만들 때 여는 화면으로 VS Code를 고릅니다."; fi
  if chosen antigravity; then echo "- Antigravity: 보호 밖에서 명령을 실행할 수 없습니다."; fi
  if [ "$scope" = projects ]; then
    echo "- 고른 에이전트는 AIGenEnv 프로젝트가 아닌 폴더에서 일하지 않습니다. 이 PC에서 전에 만들던 다른 앱도 마찬가지입니다."
    if chosen antigravity; then echo "- Antigravity의 이 제한은 내 계정 설정에만 넣을 수 있습니다. 그 설정을 지우면 풀립니다."; fi
    return
  fi
  echo "- 다른 폴더에는 AIGenEnv의 보호가 없습니다. 에이전트가 묻는 승인을 직접 읽고 판단해야 합니다."
  if chosen opencode; then echo "- OpenCode는 자체 보호 기능이 없어서 다른 폴더의 명령이 이 PC의 내 파일을 모두 볼 수 있습니다."; fi
  if chosen codex; then echo "- Codex는 다른 폴더에서도 자체 보호 기능을 쓰고, 막힌 명령은 하나씩 승인해 실행합니다."; fi
  if chosen copilot; then echo "- Copilot으로 만드는 AIGenEnv 프로젝트는 꼭 바탕 화면의 아이콘으로 엽니다. copilot만 치거나 VS Code를 따로 열면 보호가 없어 명령이 거절됩니다."; fi
  if chosen antigravity; then echo "- Antigravity로 만드는 AIGenEnv 프로젝트는 꼭 바탕 화면의 아이콘으로 엽니다. agy만 치거나 VS Code를 따로 열면 보호가 없어 명령이 거절됩니다."; fi
  if chosen copilot || chosen antigravity; then
    echo "  터미널에서 열고 싶으면 프로젝트 폴더에서 이 줄을 실행합니다: uv run --no-project \"$here/hosts/start.py\" ."
  fi
}

common_rows() {
  local node uv agent package version
  node="$(value_of node version)"
  add_row node "Node.js" "$node" "$(have_if grep -qx "node|$node" "$record")" "코딩 에이전트와 보호 장치를 실행" "nodejs.org 파일을 받아 확인한 뒤 $programs 에 풀기"
  uv="$(value_of uv version)"
  add_row uv "uv, Python, pre-commit" "$uv, $(value_of python), $(value_of preCommit)" "$(have_if grep -qx "uv|$uv|$(value_of python)|$(value_of preCommit)" "$record")" "파이썬과 점검 스크립트 실행" "GitHub 릴리스 파일을 받아 확인한 뒤 $programs 에 풀기" "$path_note"
  for agent in ${agents//,/ }; do
    if [ "$agent" = antigravity ]; then
      add_row antigravity "Antigravity CLI" "최신" "$(have_if test -x "$HOME/.local/bin/agy")" "코딩 에이전트" "antigravity.google의 공식 설치 명령" "시험한 버전은 $(value_of agents antigravity version). 내 계정에만 설치됨"
      continue
    fi
    package="$(value_of agents "$agent" package)"
    version="$(value_of agents "$agent" version)"
    add_row "$agent" "$(agent_name "$agent")" "$version" "$(have_if test "$(package_version "$package")" = "$version")" "코딩 에이전트" "npm install $package" "시험을 통과한 버전으로 고정. 자동 업데이트 끔"
  done
  if chosen opencode && [ "$scope" != light ]; then
    version="$(value_of srt version)"
    add_row srt "보호 장치 srt" "$version" "$(have_if test "$(package_version "$(value_of srt package)")" = "$version")" "OpenCode의 명령이 내 파일을 못 보게 함" "npm install $(value_of srt package)"
  fi
  if [ "$scope" = light ]; then add_row policy "관리 설정 파일" "$release" new "내 PC 보호를 끔" "AIGenEnv가 쓴 설정 파일 지우기" "이 PC의 모든 사용자에게 적용됨"
  else add_row policy "관리 설정 파일" "$release" new "에이전트를 쓰는 곳을 정하고, 보호를 끄고 쓰지 못하게 함" "설정 파일 쓰기" "이 PC의 모든 사용자에게 적용됨"; fi
  if tool pnpm; then
    version="$(value_of pnpm version)"
    add_row pnpm "pnpm" "$version" "$(have_if grep -qx "pnpm|$version" "$record")" "웹 화면·Electron·모바일 앱을 만들 때" "GitHub 릴리스 파일을 받아 확인한 뒤 $programs 에 풀기"
  fi
  if tool age; then
    add_row age "age" "$(value_of age version)" "$(have_if age_ready)" "백업 파일을 암호로 잠글 때" "GitHub 릴리스 파일을 받아 확인한 뒤 $programs 에 풀기"
  fi
  [ -n "$source_dir" ] || add_row aigenenv "AIGenEnv" "$release" new "룰·스킬·설정 틀" "git clone, $folder/AIGenEnv"
  add_row skill "project-setup 스킬" "$release" new "프로젝트 준비를 에이전트에게 물어보기" "에이전트마다 플러그인 또는 파일로"
  [ ! -d "$HOME/.aigenenv/projects" ] || add_row scope "이미 만든 프로젝트" "$release" new "고른 방식에 맞춤" "프로젝트마다 준비를 다시 하고 커밋" "열어 둔 에이전트와 VS Code를 먼저 닫으세요"
}

verb() { if [ "$1" = policy ] && [ "$scope" = light ]; then echo "$3"; else echo "$2"; fi; }

show_plan() {
  local row id name version state why how note
  printf '\n설치 전 안내\n'
  for row in "${rows[@]}"; do
    IFS='|' read -r id name version state why how note <<<"$row"
    if [ "$state" = have ]; then echo "- $name [$version]: 이미 있음, 건드리지 않음"; continue; fi
    echo "- $name [$version]: $(verb "$id" 설치 지움)"
    echo "    왜: $why"
    echo "    방법: $how"
    [ -z "$note" ] || echo "    주의: $note"
  done
  printf '\n알아 둘 것\n'
  echo "- 관리자(sudo) 비밀번호를 물을 수 있습니다."
  used_before
  show_limits
  [ "$scope" = light ] || echo "- 프로젝트를 준비할 때 고른 에이전트의 내 계정 설정에 보호 설정을 더합니다. 처음 한 번 원래 파일을 .before-aigenenv로 남깁니다."
}

confirm() {
  local answer
  [ "$yes" = 1 ] && return 0
  read -r -p "$1 (y/n) " answer
  [ "$answer" = y ]
}

add_record() { grep -qxF "$1" "$record" 2>/dev/null || echo "$1" | sudo tee -a "$record" >/dev/null; }
drop_record() { if [ -f "$record" ]; then sudo sed -i.old "/^$1|/d" "$record" && sudo rm -f "$record.old"; fi; }

# download <address> <sha256>: prints the checked file's path
download() {
  local file actual
  file="$work/$(basename "$1")"
  curl -fsSL --proto '=https' -o "$file" "$1" || return 1
  if has sha256sum; then actual="$(sha256sum "$file")"; else actual="$(shasum -a 256 "$file")"; fi
  if [ "${actual%% *}" != "$2" ]; then echo "받은 파일의 해시가 공개된 값과 다릅니다: $1" >&2; return 1; fi
  echo "$file"
}

install_node() {
  local version archive ext=tar.gz
  version="$(value_of node version)"
  [ "$os" = linux ] && ext=tar.xz
  archive="$(download "https://nodejs.org/dist/v$version/node-v$version-$os-$cpu.$ext" "$(value_of node sha256 "$os-$cpu")")" || return 1
  sudo rm -rf "$programs/node" || return 1
  sudo mkdir -p "$programs/node" || return 1
  sudo tar -xf "$archive" -C "$programs/node" --strip-components=1 --no-same-owner || return 1
  # A hard link, not a symbolic one: a sandbox may refuse to follow a link out of the folder.
  sudo ln -f "$programs/node/bin/node" "$bin/node" || return 1
  drop_record node; add_record "node|$version"
}

install_uv() {
  local version target archive
  version="$(value_of uv version)"
  target="$uv_target"
  archive="$(download "https://github.com/astral-sh/uv/releases/download/$version/uv-$target.tar.gz" "$(value_of uv sha256 "$os-$cpu")")" || return 1
  sudo tar -xf "$archive" -C "$bin" --strip-components=1 --no-same-owner || return 1
  # -H: on macOS sudo keeps the person's own home folder, and files made there would belong to the administrator.
  sudo -H env "${uv_places[@]}" UV_CACHE_DIR="$programs/install-cache" UV_SYSTEM_CERTS=true ${SSL_CERT_FILE:+SSL_CERT_FILE="$SSL_CERT_FILE"} ${HTTPS_PROXY:+HTTPS_PROXY="$HTTPS_PROXY"} \
    bash -c '"$0/uv" python install --no-bin "$1" && "$0/uv" tool install --force --link-mode copy --python "$1" "pre-commit==$2"' "$bin" "$(value_of python)" "$(value_of preCommit)" || return 1
  sudo rm -rf "$programs/install-cache"
  set_path || return 1
  drop_record uv; add_record "uv|$version|$(value_of python)|$(value_of preCommit)"
}

install_pnpm() {
  local version archive
  version="$(value_of pnpm version)"
  archive="$(download "https://github.com/pnpm/pnpm/releases/download/v$version/pnpm-$os-$cpu.tar.gz" "$(value_of pnpm sha256 "$os-$cpu")")" || return 1
  sudo rm -rf "$programs/pnpm" "$bin/dist" "$bin/pnpm" || return 1
  # pnpm finds its dist folder beside itself.
  sudo tar -xf "$archive" -C "$bin" --no-same-owner || return 1
  drop_record pnpm; add_record "pnpm|$version"
}

install_age() {
  local version archive system="$os"
  version="$(value_of age version)"
  case "$cpu" in x64) system="$os-amd64" ;; *) system="$os-arm64" ;; esac
  archive="$(download "https://github.com/FiloSottile/age/releases/download/v$version/age-v$version-$system.tar.gz" "$(value_of age sha256 "$os-$cpu")")" || return 1
  tar -xzf "$archive" -C "$work" || return 1
  sudo install -m 755 "$work/age/age" "$work/age/age-keygen" "$work/age/age-inspect" "$bin/" || return 1
}

install_package() {
  # npm 12 runs no package install script unless it is named here; these two need theirs.
  sudo -H env PATH="$programs/node/bin:$PATH" NODE_OPTIONS=--use-system-ca ${NODE_EXTRA_CA_CERTS:+NODE_EXTRA_CA_CERTS="$NODE_EXTRA_CA_CERTS"} ${HTTPS_PROXY:+HTTPS_PROXY="$HTTPS_PROXY"} \
    npm install --global --prefix "$agents_dir" --allow-scripts=@anthropic-ai/claude-code,@opencode/cli --no-fund --no-audit "$1"
}

write_managed() {
  local from="$1" to="$2"
  sed -i.old -e "s#{node}#$bin/node#g" -e "s#{hook}#$programs/only-projects.mjs#g" -e "s#{command}#\"$bin/node\" \"$programs/only-projects.mjs\"#g" -e "s#{folder}#$programs#g" "$work/$from"
  if [ -e "$to" ] && ! grep -qxF "policy|$to" "$record" && ! cmp -s "$work/$from" "$to"; then
    echo "다른 곳에서 만든 관리 설정이 이미 있어 고치지 않았습니다. PC 관리자와 확인하세요: $to" >&2
    return 1
  fi
  sudo mkdir -p "$(dirname "$to")" && sudo install -m 644 "$work/$from" "$to" && add_record "policy|$to"
}

# The choice holds for every agent this script put on the PC, not only for those named in this run.
ours() { chosen "$1" || [ -e "$agents_dir/bin/$1" ]; }

remove_managed() { if grep -qxF "policy|$1" "$record"; then sudo rm -f "$1"; fi; }

install_policy() {
  local copilot_settings=hosts/copilot/managed-settings.json copilot_hook=hosts/copilot/keep-projects-fenced.json codex_rules=hosts/codex/requirements.toml
  if [ "$scope" = light ]; then
    local file
    for file in "$claude_policy" "$opencode_policy" "$copilot_policy" /etc/github-copilot/policy.d/aigenenv.json /etc/codex/requirements.toml /etc/codex/config.toml; do remove_managed "$file" || return 1; done
    echo "$scope" | sudo tee "$programs/scope.txt" >/dev/null
    return
  fi
  if [ "$scope" = projects ]; then
    copilot_settings=hosts/only_projects/copilot-settings.json copilot_hook=hosts/only_projects/copilot-hook.json codex_rules=hosts/only_projects/codex.toml
    sudo install -m 644 "$work/hosts/only_projects/only-projects.mjs" "$programs/only-projects.mjs" || return 1
    if ours claude; then write_managed hosts/only_projects/claude.json "$claude_policy" || return 1; fi
    if ours opencode; then write_managed hosts/only_projects/opencode.js "$opencode_policy" || return 1; fi
  else
    remove_managed "$claude_policy" && remove_managed "$opencode_policy" || return 1
  fi
  if ours copilot; then
    write_managed "$copilot_settings" "$copilot_policy" || return 1
    write_managed "$copilot_hook" /etc/github-copilot/policy.d/aigenenv.json || return 1
  fi
  if ours codex; then
    write_managed "$codex_rules" /etc/codex/requirements.toml || return 1
    # The file above allows only this profile, and Codex does not start where the name is unknown.
    write_managed hosts/codex/user-config.toml /etc/codex/config.toml || return 1
  fi
  echo "$scope" | sudo tee "$programs/scope.txt" >/dev/null
}

install_aigenenv() {
  local target="$folder/AIGenEnv"
  if [ -d "$target/.git" ]; then
    git -C "$target" fetch --quiet --tags origin && git -C "$target" checkout --quiet "$release"
  else
    mkdir -p "$folder" && git clone --quiet --config advice.detachedHead=false --branch "$release" "https://github.com/$repository.git" "$target"
  fi
}

install_scope() { env "${uv_places[@]}" "$bin/uv" run --no-project "$here/hosts/scope.py"; }

# A project made before this script ran has no fence, and the coding agent in it says nothing of that.
offer_fence() {
  local line found="" can=()
  [ -d "$HOME/.aigenenv/projects" ] && [ "$scope" != light ] || return 0
  found="$(env "${uv_places[@]}" "$bin/uv" run --no-project "$here/hosts/scope.py" --without-fence)" || { warnings+=("보호 없이 쓰는 프로젝트가 있는지 확인하지 못했습니다."); return 0; }
  while IFS= read -r line; do case "$line" in "? "*) can+=("${line#??}") ;; esac; done <<<"$found"
  if [ "${#can[@]}" -gt 0 ] && [ "$yes" = 0 ]; then
    printf '\n보호 없이 룰과 스킬만 쓰는 프로젝트가 있습니다.\n'; printf -- '- %s\n' "${can[@]}"
    echo "보호를 켜면 에이전트의 명령이 프로젝트 밖의 내 파일을 보거나 고치지 못하고, 정해 둔 사이트에만 접속합니다. 프로젝트의 코드는 바뀌지 않습니다."
    echo "이 프로젝트를 열어 둔 에이전트와 VS Code는 먼저 닫으세요."
    if confirm "이 프로젝트의 보호를 켤까요?"; then
      can=()
      found="$(env "${uv_places[@]}" "$bin/uv" run --no-project "$here/hosts/scope.py" --fence)" || warnings+=("보호를 켜다가 멈췄습니다. 이 설치를 다시 실행하세요.")
    fi
  fi
  while IFS= read -r line; do case "$line" in "! "*) warnings+=("${line#??}") ;; "보호를 켰습니다"* | "직접 만든 설정"*) echo "$line" ;; esac; done <<<"$found"
  [ "${#can[@]}" -eq 0 ] || for line in "${can[@]}"; do warnings+=("보호 없이 쓰는 프로젝트: $line. 보호를 켜려면 바탕 화면의 AIGenEnv에서 \"코딩 에이전트나 도구 더 설치하기\"를 고르고, 끝날 때 나오는 질문에 y를 쓰세요."); done
}

install_antigravity() {
  # Google's own installer; there is no npm package.
  curl -fsSL --proto '=https' -o "$work/antigravity.sh" https://antigravity.google/cli/install.sh && bash "$work/antigravity.sh"
}

install_skill() {
  local agent here="$1" place
  for agent in ${agents//,/ }; do
    case "$agent" in
      claude | copilot | codex)
        "$agents_dir/bin/$agent" plugin marketplace add "$here" || echo "이미 등록되어 있으면 그대로 씁니다."
        if [ "$agent" = codex ]; then "$agents_dir/bin/codex" plugin add aigenenv@aigenenv || return 1
        else "$agents_dir/bin/$agent" plugin install aigenenv@aigenenv || return 1; fi ;;
      *)
        place="$HOME/.agents/skills"
        [ "$agent" = antigravity ] && place="$HOME/.gemini/config/skills"
        mkdir -p "$place/project-setup" && cp "$here/skills/project-setup/SKILL.md" "$place/project-setup/" || return 1 ;;
    esac
  done
}

install_row() {
  case "$1" in
    node) install_node ;; uv) install_uv ;; pnpm) install_pnpm ;; age) install_age ;; policy) install_policy ;;
    aigenenv) install_aigenenv ;; antigravity) install_antigravity ;; skill) install_skill "$here" ;; scope) install_scope ;;
    srt) install_package "$(value_of srt package)@$(value_of srt version)" ;;
    claude | opencode | codex | copilot) install_package "$(value_of agents "$1" package)@$(value_of agents "$1" version)" ;;
    *) install_os_row "$1" ;;
  esac
}

make_menu_icon() { env "${uv_places[@]}" "$bin/uv" run --no-project "$here/hosts/menu.py" --make-shortcut >/dev/null 2>&1; }

show_results() {
  local row id name version state rest result failed=0 lines=() log
  for row in "${rows[@]}"; do
    IFS='|' read -r id name version state rest <<<"$row"
    result=ok
    for result_row in "${results[@]}"; do [ "${result_row%%|*}" = "$id" ] && result="${result_row#*|}"; done
    if [ "$state" = have ]; then lines+=("- $name [$version]: 이미 있음")
    elif [ "$result" = ok ]; then lines+=("- $name [$version]: $(verb "$id" 설치함 지움)")
    else
      case "$id" in gh) result="$result (매뉴얼 02를 보고 직접 설치한 뒤 다시 실행해도 됩니다)" ;; vscode) result="$result (매뉴얼 03을 보고 직접 설치한 뒤 다시 실행해도 됩니다)" ;; esac
      lines+=("- $name [$version]: 실패"); warnings+=("$name: $result"); failed=1
    fi
  done
  if [ "${#warnings[@]}" -gt 0 ]; then printf '\n먼저 볼 것\n'; printf -- '- %s\n' "${warnings[@]}"; fi
  printf '\n설치 결과\n'; printf '%s\n' "${lines[@]}"
  mkdir -p "$HOME/.aigenenv"
  log="$HOME/.aigenenv/install-$(date +%Y-%m-%d).log"
  { echo "$(date +%Y-%m-%dT%H:%M:%S) install $os $release scope=$scope agents=$agents"; [ "${#warnings[@]}" -eq 0 ] || printf '! %s\n' "${warnings[@]}"; printf '%s\n' "${lines[@]}"; } >>"$log"
  if [ "$failed" = 1 ]; then printf '\n고친 뒤 같은 명령을 다시 실행하면 실패한 것만 다시 설치합니다.\n'; return 1; fi
  {
    printf '\n다음에 할 일\n'
    [ "$os" != linux ] || echo "먼저 로그아웃했다가 다시 로그인합니다. 그래야 방금 설치한 명령이 실행됩니다."
    if make_menu_icon; then
      echo "1. 바탕 화면(없으면 프로그램 목록)의 \"AIGenEnv\"를 열고 \"새 프로젝트 만들기\"를 고릅니다."
    else
      echo "1. 바로가기를 만들지 못했습니다. 터미널을 새로 열고 아래 줄을 붙여 넣으면 같은 메뉴가 열립니다."
      echo "   uv run --no-project \"$here/hosts/menu.py\""
    fi
    echo "2. 프로젝트를 만들면 그 프로젝트의 바로가기가 따로 생깁니다. 그것으로 열고, 처음 한 번 에이전트에 로그인합니다."
    echo "이미 만든 프로젝트는 그 프로젝트의 바로가기로 이어서 합니다. 코딩 에이전트를 바꿀 때도 그 바로가기를 씁니다."
  } | tee -a "$log"
  echo "이 안내는 $log 끝에도 적어 두었습니다."
  if [ "$os" = darwin ] && [ -z "$source_dir" ] && [ "$yes" = 0 ] && [ -f "$HOME/Desktop/AIGenEnv.command" ]; then open "$HOME/Desktop/AIGenEnv.command"; fi
}

uninstall() {
  local returned=0 kept="apt로 설치한 프로그램(Git, GitHub CLI, VS Code 등)"
  [ "$os" = linux ] || kept="VS Code"
  [ -f "$record" ] || fail "AIGenEnv가 설치한 기록이 없습니다: $record"
  echo "지울 것: $programs (코딩 에이전트, uv, Python$([ ! -e "$bin/gh" ] || echo ", GitHub CLI")), 그리고"
  grep '^policy|' "$record" | cut -d'|' -f2 | sed 's/^/  /'
  echo "되돌릴 것: 내 계정의 에이전트 설정과 프로젝트의 보호 설정에서 AIGenEnv가 더한 것, 에이전트에 넣은 project-setup 스킬. 직접 정한 설정은 그대로 둡니다."
  echo "남겨 둘 것: 프로젝트 폴더, AIGenEnv 폴더, 에이전트 로그인, 설치 기록(~/.aigenenv), $kept"
  [ ! -e "$HOME/.local/bin/agy" ] || echo "  Antigravity CLI도 남습니다. 구글이 내 계정에 따로 설치합니다. 지우려면: rm ~/.local/bin/agy"
  confirm "지울까요?" || return 0
  sudo true || fail "관리자 승인을 받지 못해 지우지 않았습니다."
  # Needs the Python and the agents that go next.
  if env "${uv_places[@]}" "$bin/uv" run --no-project "${source_dir:-$folder/AIGenEnv}/hosts/give_back.py"; then returned=1; fi
  grep '^policy|' "$record" | cut -d'|' -f2 | while IFS= read -r file; do sudo rm -f "$file"; done
  sudo rm -rf "$programs"
  rm -f "$HOME/Desktop/AIGenEnv.command" "$HOME/.local/share/applications/aigenenv-AIGenEnv.desktop" "$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")/aigenenv-AIGenEnv.desktop"
  echo "지웠습니다."
  if [ "$returned" = 1 ]; then echo "에이전트 설정도 되돌렸습니다. 남은 프로젝트를 에이전트로 열면 보호 없이 그 에이전트의 평소 설정으로 열립니다."
  else echo "에이전트 설정은 되돌리지 못했습니다. AIGenEnv를 다시 설치한 뒤 다시 지우면 되돌립니다."; fi
}

main() {
  agents="" scope="" tools="" folder="$HOME/projects" source_dir="" yes=0
  warnings=()
  local step=install row id
  while [ $# -gt 0 ]; do
    case "$1" in
      --agents) agents="$2"; shift ;;
      --scope) scope="$2"; shift ;;
      --tools) tools="$2"; shift ;;
      --folder) folder="$2"; shift ;;
      --source) source_dir="$(cd "$2" && pwd)"; shift ;;
      --yes) yes=1 ;;
      --uninstall) step=uninstall ;;
      *) fail "모르는 옵션입니다: $1" ;;
    esac
    shift
  done
  [ "$(id -u)" != 0 ] || fail "일반 사용자로 실행하세요. 관리자 권한은 필요할 때 묻습니다."
  if [ "$step" = uninstall ]; then uninstall; return; fi
  for id in ${agents//,/ }; do [ -n "$(agent_name "$id")" ] || fail "모르는 에이전트입니다: $id"; done
  for id in ${tools//,/ }; do
    case ",$known_tools," in *",$id,"*) ;; *) fail "이 스크립트가 모르는 도구입니다: $id (아는 도구: $known_tools)" ;; esac
  done
  case "$scope" in "" | projects | everywhere | light) ;; *) fail "--scope 뒤에는 projects, everywhere, light 가운데 하나를 씁니다: $scope" ;; esac
  check_pc
  # Adding a tool or an agent keeps the choice made before.
  if [ -z "$scope" ] && [ -n "$agents" ] && [ -f "$programs/scope.txt" ]; then scope="$(cat "$programs/scope.txt")"; fi
  [ -n "$scope" ] && [ -n "$agents" ] || show_choices
  [ -n "$scope" ] || ask_scope
  [ -n "$agents" ] || ask_agents
  work="$(mktemp -d)"
  trap 'rm -rf "$work"' EXIT
  for id in install/versions.json hosts/copilot/managed-settings.json hosts/copilot/keep-projects-fenced.json hosts/codex/requirements.toml hosts/codex/user-config.toml hosts/codex/gitconfig-fenced \
    hosts/only_projects/only-projects.mjs hosts/only_projects/claude.json hosts/only_projects/opencode.js hosts/only_projects/codex.toml hosts/only_projects/copilot-settings.json hosts/only_projects/copilot-hook.json; do
    source_file "$id" || fail "AIGenEnv의 파일을 받지 못했습니다: $id"
  done
  mv "$work/install/versions.json" "$work/versions.json"
  here="${source_dir:-$folder/AIGenEnv}"
  os_rows
  common_rows
  show_plan
  confirm "이대로 설치할까요?" || { echo "아무것도 설치하지 않았습니다."; return 0; }
  sudo mkdir -p "$bin" "$agents_dir" && sudo touch "$record" || fail "관리자 권한을 받지 못했습니다."
  for row in "${rows[@]}"; do
    case "$row" in *"|have|"*) continue ;; esac
    id="${row%%|*}"
    echo "== $id"
    if install_row "$id" 2>"$work/error" ; then results+=("$id|ok"); else results+=("$id|$(tail -n 1 "$work/error" | tr '|' ' ')"); cat "$work/error" >&2; fi
  done
  sudo chmod -R a+rX "$programs"
  after_install
  offer_fence
  show_results
}
