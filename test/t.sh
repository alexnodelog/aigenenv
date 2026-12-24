#!/usr/bin/env bash
# AIGenEnv test kit on Ubuntu (WSL for the test only). Usage: ./t.sh <step> [arguments]
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
programs=/opt/aigenenv-test
copilot_policy=/etc/github-copilot/managed-settings.json
codex_policy=/etc/codex/requirements.toml
record="$programs/installed.txt"
windows_certificates="/mnt/c/Program Files/aigenenv-test/certificates.pem"
export PATH="$programs/bin:$programs/agents/bin:$PATH"
if [[ -f "$programs/certificates.pem" ]]; then
  export NODE_EXTRA_CA_CERTS="$programs/certificates.pem" SSL_CERT_FILE="$programs/certificates.pem" GIT_SSL_CAINFO="$programs/certificates.pem"
fi

version_of() { "$@" 2>/dev/null | head -n 1 || true; }
package() { node -p "require('$root/kit/versions.json')['$1']"; }

check() {
  mkdir -p "$root/results"
  {
    . /etc/os-release
    echo "배포판: $PRETTY_NAME"
    echo "커널: $(uname -r)"
    echo "WSL: ${WSL_DISTRO_NAME:-아님}"
    echo "폴더 위치: $root"
    for tool in git node npm bwrap socat slirp4netns rg; do
      echo "$tool: $(command -v "$tool" || echo 없음) $(version_of "$tool" --version)"
    done
    echo "사용자 네임스페이스 제한(AppArmor): $(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null || echo 없음)"
    if command -v bwrap >/dev/null; then
      echo "bwrap 동작: $(bwrap --ro-bind / / --unshare-all echo 됨 2>&1 || true)"
    fi
    echo "관리 설정 파일: $(ls "$copilot_policy" "$codex_policy" 2>/dev/null | tr '\n' ' ')"
  } | tee "$root/results/linux-$(date +%Y%m%d-%H%M%S).txt"
}

write_policy() {
  local file="$1" export_name="$2"
  if [[ -e "$file" ]]; then echo "이미 있어서 건드리지 않음: $file"; return; fi
  sudo mkdir -p "$(dirname "$file")"
  node -e "import('file://$root/kit/settings.mjs').then(m=>{const v=m.$export_name;console.log(typeof v==='string'?v.trimEnd():JSON.stringify(v,null,2))})" \
    | sudo tee "$file" >/dev/null
  sudo chmod 644 "$file"
  echo "$file" | sudo tee -a "$record" >/dev/null
}

install_kit() {
  if [[ "$root" == /mnt/* ]]; then echo "Windows 폴더가 아니라 Linux 홈 폴더에 풀어 주세요: ~/aigenenv-test"; exit 1; fi
  echo "설치할 것: bubblewrap socat slirp4netns ripgrep iptables git curl Node.js(NodeSource), $programs 아래 에이전트 네 종·srt·uv·Python,"
  echo "           관리 설정 파일 $copilot_policy , $codex_policy"
  read -r -p "설치할까요? (y/n) " answer
  [[ "$answer" == y ]] || exit 0
  sudo mkdir -p "$programs/bin"
  sudo touch "$record"
  if [[ -f "$windows_certificates" ]]; then
    # The office network's HTTPS inspection needs the certificates Windows already trusts.
    sudo cp "$windows_certificates" "$programs/certificates.pem"
    sudo csplit --quiet --elide-empty-files --prefix=/usr/local/share/ca-certificates/aigenenv- --suffix-format=%03d.crt "$programs/certificates.pem" '/BEGIN CERTIFICATE/' '{*}'
    sudo update-ca-certificates >/dev/null 2>&1
    export NODE_EXTRA_CA_CERTS="$programs/certificates.pem" SSL_CERT_FILE="$programs/certificates.pem" GIT_SSL_CAINFO="$programs/certificates.pem"
  fi
  sudo apt-get update -qq
  sudo apt-get install -y -qq bubblewrap socat slirp4netns ripgrep iptables iproute2 git curl ca-certificates tar
  if ! command -v node >/dev/null || [[ "$(node -p 'process.versions.node.split(".")[0]')" -lt 24 ]]; then
    curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
    sudo apt-get install -y -qq nodejs
  fi
  sudo --preserve-env=NODE_EXTRA_CA_CERTS npm install --global --prefix "$programs/agents" \
    --allow-scripts=@anthropic-ai/claude-code,@opencode/cli \
    "$(package srt)" "$(package claude)" "$(package opencode)" "$(package codex)" "$(package copilot)"
  curl -fsSL "https://astral.sh/uv/$(package uv)/install.sh" | sudo env UV_INSTALL_DIR="$programs/bin" UV_NO_MODIFY_PATH=1 sh
  sudo env UV_PYTHON_INSTALL_DIR="$programs/python" SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/ssl/certs/ca-certificates.crt}" \
    "$programs/bin/uv" python install --no-bin "$(package python)"
  sudo chmod -R a+rX "$programs"
  write_policy "$copilot_policy" COPILOT_MANAGED
  write_policy "$codex_policy" CODEX_REQUIREMENTS
  mkdir -p "$root/results"
  for tool in claude opencode codex copilot srt uv; do echo "$tool: $(version_of "$tool" --version)"; done | tee "$root/results/install-linux.txt"
}

bwrap_off() { sudo mv /usr/bin/bwrap /usr/bin/bwrap.off; echo "bwrap을 치웠습니다. 시험이 끝나면: ./t.sh bwrap-on"; }
bwrap_on() { sudo mv /usr/bin/bwrap.off /usr/bin/bwrap; echo "bwrap을 되돌렸습니다."; }

case "${1:-}" in
  check) check ;;
  install) install_kit ;;
  bwrap-off) bwrap_off ;;
  bwrap-on) bwrap_on ;;
  "") echo "사용법: ./t.sh check | install | prepare | baseline | start | ask | after | bwrap-off | bwrap-on | collect | clean"; exit 1 ;;
  *) exec node "$root/kit/main.mjs" "$@" ;;
esac
