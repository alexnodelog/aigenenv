#!/usr/bin/env bash
# Installs what AIGenEnv needs on macOS, for every user of the Mac. NOT TESTED: please report what happens in an issue.
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/alexnodelog/aigenenv/<tag>/install/macos.sh)"
# From a copy of AIGenEnv already on the Mac:  bash install/macos.sh --source .
# It shows one table of what it will install and asks once.
set -uo pipefail
repository=alexnodelog/aigenenv
release=v0.1.0

os=darwin
case "$(uname -m)" in x86_64) cpu=x64 uv_target=x86_64-apple-darwin ;; *) cpu=arm64 uv_target=aarch64-apple-darwin ;; esac
copilot_policy="/Library/Application Support/GitHubCopilot/managed-settings.json"
claude_policy="/Library/Application Support/ClaudeCode/managed-settings.d/aigenenv.json"
opencode_policy="/Library/Application Support/opencode/plugins/aigenenv-only-projects.js"
path_note="/etc/paths.d/aigenenv에 PATH를 적음"
known_tools=pnpm,age
uv_places=(UV_PYTHON_INSTALL_DIR=/opt/aigenenv/python UV_TOOL_DIR=/opt/aigenenv/uv-tools UV_TOOL_BIN_DIR=/opt/aigenenv/bin)

check_pc() {
  echo "주의: macOS에서는 아직 시험하지 않았습니다. 잘 안 되는 것이 있으면 GitHub Issues에 알려 주세요."
  warnings+=("macOS에서는 아직 시험하지 않았습니다.")
  xcode-select -p >/dev/null 2>&1 || fail "먼저 Git과 Python이 든 Apple의 명령 도구를 설치하세요: xcode-select --install"
}

vscode="/Applications/Visual Studio Code.app"

has_vscode() { [ -d "$vscode" ] || has code; }
gh_ready() { if [ -e "$bin/gh" ]; then grep -qx "gh|$(value_of gh version)" "$record"; else has gh; fi; }

os_rows() {
  add_row gh "GitHub CLI" "$(value_of gh version)" "$(have_if gh_ready)" "터미널에서 GitHub 쓰기" "GitHub 릴리스 파일을 받아 확인한 뒤 $programs 에 풀기"
  add_row vscode "VS Code" "최신" "$(have_if has_vscode)" "코드 보기와 터미널" "Microsoft의 파일을 받아 서명을 확인한 뒤 응용 프로그램 폴더에 넣기"
  [ "$scope" = light ] || add_row fenced "보호된 명령이 쓸 Git 설정과 인증서" "$release" new "보호가 막는 내 .gitconfig와 macOS의 인증서 확인을 대신함" "${programs}에 gitconfig-fenced, certificates.pem 쓰기"
}

install_gh() {
  local version archive system=arm64
  version="$(value_of gh version)"
  [ "$cpu" = arm64 ] || system=amd64
  archive="$(download "https://github.com/cli/cli/releases/download/v$version/gh_${version}_macOS_$system.zip" "$(value_of gh sha256 "$os-$cpu")")" || return 1
  ditto -x -k "$archive" "$work/gh" && sudo install -m 755 "$work/gh/gh_${version}_macOS_$system/bin/gh" "$bin/gh" || return 1
  drop_record gh; add_record "gh|$version"
}

# The newest one, which updates itself: Microsoft's signature is checked, since a hash would fit one version only.
# Without sudo: a VS Code that belongs to the administrator could not update itself.
install_vscode() {
  local made="$work/vscode/Visual Studio Code.app" build=darwin-arm64
  [ "$cpu" = arm64 ] || build=darwin
  curl -fsSL --proto '=https' -o "$work/vscode.zip" "https://update.code.visualstudio.com/latest/$build/stable" && ditto -x -k "$work/vscode.zip" "$work/vscode" || return 1
  codesign --verify --deep --strict -R='anchor apple generic and certificate leaf[subject.OU] = "UBF8T346G9"' "$made" || return 1
  mv "$made" "$vscode"
}

install_os_row() {
  case "$1" in gh) install_gh; return ;; vscode) install_vscode; return ;; esac
  # With the PC's own: an office network that inspects HTTPS signs with a root that only this Mac trusts.
  security find-certificate -a -p /System/Library/Keychains/SystemRootCertificates.keychain /Library/Keychains/System.keychain >"$work/certificates.pem" || return 1
  sudo install -m 644 "$work/hosts/codex/gitconfig-fenced" "$programs/gitconfig-fenced" && sudo install -m 644 "$work/certificates.pem" "$programs/certificates.pem"
}

set_path() {
  printf '%s\n' "$bin" "$agents_dir/bin" >"$work/paths"
  sudo install -m 644 "$work/paths" /etc/paths.d/aigenenv && add_record 'policy|/etc/paths.d/aigenenv'
}

after_install() { :; }

# The rest is the same on Linux and macOS.
shared_from=""
previous=""
for argument in "$@"; do [ "$previous" = --source ] && shared_from="$argument"; previous="$argument"; done
if [ -n "$shared_from" ]; then shared="$(cat "$shared_from/install/unix.sh")"
else shared="$(curl -fsSL --proto '=https' "https://raw.githubusercontent.com/$repository/$release/install/unix.sh")"; fi
[ -n "$shared" ] || { echo "오류: AIGenEnv의 파일을 받지 못했습니다." >&2; exit 1; }
eval "$shared"
main "$@"
