#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/env.sh"
harmony_build_home
cd "$PROJECT"
missing=0
for file in "$JAVA_HOME/bin/java" "$JAVA_HOME/bin/javac" "$HDC_HOME/hdc"; do
  if [[ ! -x "$file" ]]; then echo "缺少可执行文件: $file" >&2; missing=1; fi
done
for cmd in node ohpm hvigorw; do
  if [[ "$(command -v "$cmd" || true)" != "$CLI_HOME/"* ]]; then
    echo "未找到工具包内的 $cmd。请检查 $CLI_HOME" >&2
    missing=1
  fi
done
if (( missing )); then echo '请先执行 bash scripts/setup.sh。' >&2; exit 1; fi
java -version
javac -version | grep -E '^javac 21([.]|$)' || { echo '需要 JDK 21。' >&2; exit 1; }
node -v
ohpm -v
hvigorw -v
hdc -v
echo "SDK: $DEVECO_SDK_HOME"
if [[ ! -f "$HDC_HOME/lib/hap-sign-tool.jar" ]]; then
  echo '未找到签名工具，可先构建未签名包。' >&2
fi
