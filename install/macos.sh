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

os_rows() { add_row fenced "격리 안에서 쓸 Git 설정과 인증서" "$release" new "격리가 막는 내 .gitconfig와 macOS의 인증서 확인을 대신함" "${programs}에 gitconfig-fenced, certificates.pem 쓰기"; }

install_os_row() {
  # With the PC's own: an office network that inspects HTTPS signs with a root that only this Mac trusts.
  security find-certificate -a -p /System/Library/Keychains/SystemRootCertificates.keychain /Library/Keychains/System.keychain >"$work/certificates.pem" || return 1
  sudo install -m 644 "$work/hosts/codex/gitconfig-fenced" "$programs/gitconfig-fenced" && sudo install -m 644 "$work/certificates.pem" "$programs/certificates.pem"
}

set_path() {
  printf '%s\n' "$bin" "$agents_dir/bin" >"$work/paths"
  sudo install -m 644 "$work/paths" /etc/paths.d/aigenenv && add_record 'policy|/etc/paths.d/aigenenv'
}

after_install() {
  has gh || warnings+=("GitHub CLI는 매뉴얼 02를 보고 설치하세요.")
  [ -d "/Applications/Visual Studio Code.app" ] || warnings+=("VS Code는 code.visualstudio.com에서 받아 설치하세요(매뉴얼 03).")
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
