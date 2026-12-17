#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/env.sh"
rm -rf -- "$PROJECT/build" "$PROJECT/entry/build" "$PROJECT/.hvigor" "$PROJECT/entry/.hvigor"
rm -rf -- "$PROJECT/entry/.generated/notices"
rm -f -- "$OUTPUT"/HelloHarmony-*-signed.hap "$OUTPUT"/HelloHarmony-*-unsigned.hap \
  "$OUTPUT/SHA256SUMS" "$OUTPUT/build.log" "$OUTPUT/cross-build.log" \
  "$OUTPUT"/openharmony/HelloHarmony-*-OpenHarmony-unsigned.hap "$OUTPUT/openharmony/SHA256SUMS"
echo '已清理构建产物。工具、依赖、签名材料和源码均保留。'
