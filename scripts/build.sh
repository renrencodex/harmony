#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/env.sh"
case "${1:-}" in
  ''|--sign) ;;
  *) echo "用法: $0 [--sign]" >&2; exit 2 ;;
esac
harmony_app_info
mkdir -p "$OUTPUT"
rm -f -- "$OUTPUT/$SIGNED" "$OUTPUT/$UNSIGNED" "$OUTPUT/SHA256SUMS"
(
  harmony_build_home
  cd "$PROJECT"
  bash "$HARMONY_ROOT/scripts/check.sh"
  ohpm install --all
  artifacts=entry/build/default/outputs/default
  rm -f -- "$artifacts"/*-unsigned.hap
  hvigorw assembleHap --mode module -p product=default -p module=entry@default \
    -p buildMode=debug --no-daemon
  shopt -s nullglob
  haps=("$artifacts"/*-unsigned.hap)
  if (( ${#haps[@]} != 1 )); then
    echo "应在 $artifacts 生成一个未签名 HAP，实际找到 ${#haps[@]} 个。" >&2
    exit 1
  fi
  python3 "$HARMONY_ROOT/scripts/verify_hap.py" "${haps[0]}" HarmonyOS
  cp -- "${haps[0]}" "$OUTPUT/$UNSIGNED"
  cd "$OUTPUT"
  sha256sum "$UNSIGNED" > SHA256SUMS
  sha256sum -c SHA256SUMS
) 2>&1 | tee "$OUTPUT/build.log"
if [[ "${1:-}" == --sign ]]; then
  bash "$HARMONY_ROOT/scripts/sign.sh"
fi
