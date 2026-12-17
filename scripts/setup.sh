#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/env.sh"
cd "$HARMONY_ROOT"
[[ "$(uname -sm)" == 'Linux x86_64' ]] || { echo '需要 Linux x86_64。' >&2; exit 1; }
case "${1:-}" in
  ''|--offline) ;;
  *) echo "用法: $0 [--offline]" >&2; exit 2 ;;
esac
mkdir -p packages "$TOOLS"
stage=$(mktemp -d "$TOOLS/setup.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
fetch() {
  curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 15 --retry 2 "$1" -o "$2"
}
verify() {
  local digest
  if [[ ! -s "$1.sha256" ]]; then
    echo "缺少 $1.sha256，请从发布方获取校验值。" >&2
    exit 1
  fi
  digest=$(awk 'NR == 1 {sub(/\r$/, ""); print $1}' "$1.sha256")
  [[ "$digest" =~ ^[a-fA-F0-9]{64}$ ]] || { echo "缺少有效的 SHA-256: $1.sha256" >&2; exit 1; }
  printf '%s  %s\n' "$digest" "$1" | sha256sum -c -
}

jdk=packages/jdk21.tar.gz
cli=packages/commandline-tools.zip
if [[ ! -d "$JAVA_HOME" && ! -f "$jdk" && -z "${1:-}" ]]; then
  echo '下载 Amazon Corretto JDK 21 和官方校验值…'
  base=https://corretto.aws/downloads
  archive=amazon-corretto-21-x64-linux-jdk.tar.gz
  fetch "$base/latest_sha256/$archive" "$stage/jdk.sha256"
  fetch "$base/latest/$archive" "$stage/jdk"
  verify "$stage/jdk"
  mv "$stage/jdk.sha256" "$jdk.sha256"
  mv "$stage/jdk" "$jdk"
fi
if [[ ! -d "$CLI_HOME" && ! -f "$cli" && -n "${HARMONY_CLI_URL:-}" && -z "${1:-}" ]]; then
  printf '%s\n' "${HARMONY_CLI_SHA256:?请提供官网的 SHA-256}" > "$stage/cli.sha256"
  fetch "$HARMONY_CLI_URL" "$stage/cli"
  verify "$stage/cli"
  mv "$stage/cli.sha256" "$cli.sha256"
  mv "$stage/cli" "$cli"
fi

if [[ ! -d "$JAVA_HOME" && -f "$jdk" ]]; then
  verify "$jdk"
  mkdir "$stage/jdk21"
  tar --no-same-owner -xzf "$jdk" --strip-components=1 -C "$stage/jdk21"
  "$stage/jdk21/bin/javac" -version | grep -E '^javac 21([.]|$)'
  mv -T "$stage/jdk21" "$JAVA_HOME"
fi
if [[ ! -d "$CLI_HOME" && -f "$cli" ]]; then
  verify "$cli"
  unzip -q "$cli" -d "$stage/unpacked"
  src="$stage/unpacked/command-line-tools"
  if [[ ! -d "$src" ]]; then src="$stage/unpacked"; fi
  [[ -d "$src/sdk/default/openharmony/toolchains" ]] || { echo '未找到 Linux SDK，请核对 ZIP 版本。' >&2; exit 1; }
  mv -T "$src" "$CLI_HOME"
fi
missing=0
if [[ ! -d "$JAVA_HOME" ]]; then
  echo "缺少 JDK 21，请提供 $jdk 和 $jdk.sha256。" >&2
  missing=1
fi
if [[ ! -d "$CLI_HOME" ]]; then
  echo "缺少华为 Linux x64 Command Line Tools 26.0.0，请提供 $cli 和 $cli.sha256。" >&2
  missing=1
fi
if (( missing )); then
  echo "安装说明见 packages/README.md。" >&2
  exit 1
fi
bash scripts/check.sh
