#!/usr/bin/env bash
# Run "source scripts/env.sh" for an interactive CLI. No system profile edits.
HARMONY_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
PROJECT="$HARMONY_ROOT/HelloHarmony"
OUTPUT="$HARMONY_ROOT/output"
TOOLS="$HARMONY_ROOT/.tools"
CLI_HOME="${HARMONY_CLI_HOME:-$TOOLS/command-line-tools}"
export JAVA_HOME="${HARMONY_JDK_HOME:-$TOOLS/jdk21}"
export DEVECO_SDK_HOME="$CLI_HOME/sdk"
export HDC_HOME="$DEVECO_SDK_HOME/default/openharmony/toolchains"
export PATH="$JAVA_HOME/bin:$CLI_HOME/node/bin:$CLI_HOME/bin:$CLI_HOME/ohpm/bin:$CLI_HOME/hvigor/bin:$HDC_HOME:$PATH"

# Keep package manager caches portable, without moving the user's HDC keys.
harmony_build_home() {
  export HOME="$TOOLS/home"
  mkdir -p "$HOME"
}

# Keep artifact names and launch identifiers in sync with the app manifest.
harmony_app_info() {
  local info
  info=$(python3 -c 'import json, sys
app = json.load(open(sys.argv[1]))["app"]
print(app["bundleName"], app["versionName"])' "$PROJECT/AppScope/app.json5")
  read -r BUNDLE VERSION <<< "$info"
  [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$BUNDLE" =~ ^[a-zA-Z][a-zA-Z0-9_.]+$ ]] || return 1
  UNSIGNED="HelloHarmony-$VERSION-unsigned.hap"
  SIGNED="HelloHarmony-$VERSION-signed.hap"
}

harmony_verify_output() {
  local digest
  digest=$(awk -v file="$1" '$2 == file {print $1}' SHA256SUMS)
  [[ "$digest" =~ ^[0-9a-f]{64}$ ]] || { echo "缺少唯一的 $1 校验记录。" >&2; return 1; }
  printf '%s  %s\n' "$digest" "$1" | sha256sum -c -
}
