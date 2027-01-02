#!/usr/bin/env bash
# Installs what AIGenEnv needs on Ubuntu, for every user of the PC. The human pastes one line in a terminal:
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/alexnodelog/aigenenv/<tag>/install/linux.sh)"
# From a copy of AIGenEnv already on the PC:  bash install/linux.sh --source .
# It shows one table of what it will install and asks once.
set -uo pipefail
repository=alexnodelog/aigenenv
release=v0.1.0

os=linux
case "$(uname -m)" in x86_64) cpu=x64 uv_target=x86_64-unknown-linux-gnu ;; aarch64) cpu=arm64 uv_target=aarch64-unknown-linux-gnu ;; *) echo "지원하지 않는 CPU입니다." >&2; exit 1 ;; esac
copilot_policy=/etc/github-copilot/managed-settings.json
claude_policy=/etc/claude-code/managed-settings.d/aigenenv.json
opencode_policy=/etc/opencode/plugins/aigenenv-only-projects.js
path_note="/etc/profile.d/aigenenv.sh에 PATH와 환경 변수를 적음"
known_tools=pnpm,pyside,postgresql,age
uv_places=(UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python UV_TOOL_DIR=/opt/aigenenv/uv-tools UV_TOOL_BIN_DIR=/opt/aigenenv/bin)

check_pc() {
  has apt-get || fail "Ubuntu에서만 시험했습니다. 이 배포판에서는 매뉴얼 00을 보고 직접 설치하세요."
  if [ -n "${WSL_DISTRO_NAME:-}" ]; then warnings+=("WSL 안의 Linux는 지원하지 않습니다. Windows에서는 install/windows.ps1을 쓰세요."); echo "주의: WSL 안의 Linux는 지원하지 않습니다."; fi
  for name in curl python3 sudo; do has "$name" || fail "먼저 설치하세요: sudo apt install $name"; done
}

fence_packages() {
  echo bubblewrap socat ripgrep
  if chosen copilot; then echo slirp4netns iproute2 iptables util-linux; fi
}

desktop_packages() { echo binutils libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxkbcommon-x11-0 libegl1 libgl1; }

installed() { local name; for name in "$@"; do [ "$(dpkg-query -W -f '${db:Status-Status}' "$name" 2>/dev/null)" = installed ] || return 1; done; }

fence_works() { bwrap --unshare-all --ro-bind / / true; }

fence_rows() {
  add_row fence "보호 도구" "Ubuntu 꾸러미" "$(have_if installed $(fence_packages))" "에이전트의 명령이 내 파일을 못 보게 함" "apt-get install $(fence_packages | tr '\n' ' ')"
  if [ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ]; then
    add_row apparmor "AppArmor 허용 규칙" "$release" "$(have_if fence_works)" "Ubuntu가 막아 둔 기능을 bubblewrap에만 열어 줌" "/etc/apparmor.d/bwrap 쓰기" "bubblewrap을 쓰는 모든 프로그램에 적용됨"
    if chosen antigravity; then add_row antigravity_apparmor "Antigravity의 AppArmor 허용 규칙" "$release" "$(have_if test -e /etc/apparmor.d/aigenenv-antigravity)" "Antigravity의 보호가 켜지게 함" "/etc/apparmor.d/aigenenv-antigravity 쓰기" "내 계정에 설치한 Antigravity에만 적용됨"; fi
    if chosen copilot; then add_row copilot_apparmor "Copilot의 AppArmor 허용 규칙" "$release" "$(have_if test -e /etc/apparmor.d/aigenenv-copilot)" "Copilot이 보호용 네트워크를 만들 수 있게 함" "/etc/apparmor.d/aigenenv-copilot 쓰기" "이 스크립트가 설치한 Copilot에만 적용됨"; fi
  fi
  if chosen copilot && ! { [ -r /dev/net/tun ] && [ -w /dev/net/tun ]; }; then
    add_row tun "/dev/net/tun 권한" "$release" new "Copilot의 보호가 네트워크를 연결" "/etc/udev/rules.d/60-aigenenv-tun.rules 쓰기" "이 PC의 모든 사용자가 가상 네트워크 장치를 열 수 있음"
  fi
}

os_rows() {
  add_row git "Git" "Ubuntu 꾸러미" "$(have_if has git)" "소스 코드 기록" "apt-get install git"
  add_row gh "GitHub CLI" "최신" "$(have_if has gh)" "터미널에서 GitHub 쓰기" "GitHub의 apt 저장소를 등록하고 apt-get install gh"
  add_row vscode "VS Code" "최신" "$(have_if has code)" "코드 보기와 터미널" "Microsoft의 apt 저장소를 등록하고 apt-get install code"
  [ "$scope" = light ] || fence_rows
  if tool postgresql; then
    add_row postgresql "PostgreSQL 명령 도구" "18" "$(have_if installed postgresql-client-18)" "데이터를 PostgreSQL에 두는 웹 앱을 만들 때(백업 명령)" "apt-get install postgresql-client-18 (서버는 빼고)" "Ubuntu에 18이 없으면 PostgreSQL의 apt 저장소를 등록함"
  fi
  if tool pyside; then
    add_row pyside "파이썬 PC 앱 도구" "Ubuntu 꾸러미" "$(have_if installed $(desktop_packages))" "앱 창을 띄우고 설치 파일을 만들 때" "apt-get install $(desktop_packages)"
  fi
}

apt_install() { sudo apt-get update -qq && sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@" >/dev/null; }

set_path() {
  {
    echo '# AIGenEnv'
    echo "export ${uv_places[*]}"
    echo 'export PATH="/opt/aigenenv/bin:/opt/aigenenv/agents/bin:$PATH"'
  } >"$work/profile.sh"
  sudo install -m 644 "$work/profile.sh" /etc/profile.d/aigenenv.sh && add_record "policy|/etc/profile.d/aigenenv.sh"
}

install_gh() {
  curl -fsSL --proto '=https' -o "$work/gh.gpg" https://cli.github.com/packages/githubcli-archive-keyring.gpg || return 1
  sudo install -D -m 644 "$work/gh.gpg" /etc/apt/keyrings/githubcli-archive-keyring.gpg || return 1
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list >/dev/null
  apt_install gh
}

# As https://code.visualstudio.com/docs/setup/linux does it, so that apt keeps VS Code up to date.
install_vscode() {
  local key=/usr/share/keyrings/microsoft.gpg
  if [ ! -e /etc/apt/sources.list.d/vscode.sources ] && [ ! -e /etc/apt/sources.list.d/vscode.list ]; then
    has gpg || apt_install gpg || return 1
    curl -fsSL --proto '=https' -o "$work/microsoft.asc" https://packages.microsoft.com/keys/microsoft.asc && gpg --homedir "$work" --dearmor <"$work/microsoft.asc" >"$work/microsoft.gpg" || return 1
    [ -e "$key" ] || sudo install -D -m 644 "$work/microsoft.gpg" "$key" || return 1
    printf '%s\n' "Types: deb" "URIs: https://packages.microsoft.com/repos/code" "Suites: stable" "Components: main" "Architectures: amd64,arm64" "Signed-By: $key" |
      sudo tee /etc/apt/sources.list.d/vscode.sources >/dev/null || return 1
  fi
  apt_install code
}

install_postgresql() {
  if ! apt-cache show postgresql-client-18 >/dev/null 2>&1; then
    apt_install postgresql-common ca-certificates && sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y >/dev/null || return 1
  fi
  apt_install postgresql-client-18
}

# add_apparmor <file> <program it applies to>: lets one program use what Ubuntu keeps from programs without a profile.
# The profile Claude Code's documentation gives: https://code.claude.com/docs/en/sandbox-troubleshooting
add_apparmor() {
  if [ -e "/etc/apparmor.d/$1" ] && ! grep -qxF "policy|/etc/apparmor.d/$1" "$record"; then
    echo "/etc/apparmor.d/$1이 이미 있어 고치지 않았습니다." >&2; return 1
  fi
  cat >"$work/$1" <<PROFILE
abi <abi/4.0>,
include <tunables/global>

profile $1 "$2" flags=(unconfined) {
  userns,
  include if exists <local/$1>
}
PROFILE
  sudo install -m 644 "$work/$1" "/etc/apparmor.d/$1" && add_record "policy|/etc/apparmor.d/$1" && sudo systemctl reload apparmor
}

install_tun() {
  echo 'KERNEL=="tun", MODE="0666"' >"$work/tun.rules"
  sudo install -m 644 "$work/tun.rules" /etc/udev/rules.d/60-aigenenv-tun.rules && add_record 'policy|/etc/udev/rules.d/60-aigenenv-tun.rules' || return 1
  sudo modprobe tun; sudo udevadm control --reload && sudo udevadm trigger /dev/net/tun && sudo chmod 666 /dev/net/tun
}

install_os_row() {
  case "$1" in
    git) apt_install git ca-certificates ;;
    gh) install_gh ;;
    vscode) install_vscode ;;
    fence) apt_install $(fence_packages) ;;
    apparmor) add_apparmor bwrap /usr/bin/bwrap ;;
    # Copilot runs unshare itself. A program it starts keeps this profile.
    # The panel in VS Code brings an agy of its own, in .gemini.
    antigravity_apparmor) add_apparmor aigenenv-antigravity "$HOME/{.local,.gemini}/bin/agy" ;;
    copilot_apparmor) add_apparmor aigenenv-copilot "/opt/aigenenv/agents/lib/node_modules/@github/copilot/node_modules/@github/copilot-linux-*/copilot" ;;
    tun) install_tun ;;
    postgresql) install_postgresql ;;
    pyside) apt_install $(desktop_packages) ;;
  esac
}

after_install() {
  [ "$scope" = light ] || fence_works >/dev/null 2>&1 || warnings+=("보호 도구 bubblewrap이 실행되지 않습니다: $(fence_works 2>&1 | tail -n 1)")
}

# The rest is the same on Linux and macOS.
shared_from=""
previous=""
for argument in "$@"; do [ "$previous" = --source ] && shared_from="$argument"; previous="$argument"; done
if [ -n "$shared_from" ]; then shared="$(cat "$shared_from/install/unix.sh")"
else shared="$(curl -fsSL --proto '=https' "https://raw.githubusercontent.com/$repository/$release/install/unix.sh")"; fi
[ -n "$shared" ] || { echo "오류: AIGenEnv의 파일을 받지 못했습니다." >&2; exit 1; }
eval "$shared"
main "$@"
