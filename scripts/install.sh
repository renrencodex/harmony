#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/env.sh"
harmony_app_info
if [[ ! -s "$OUTPUT/$SIGNED" ]]; then
  echo '请先运行 bash scripts/build.sh --sign 生成调试签名包。' >&2
  exit 1
fi
cd "$OUTPUT"
harmony_verify_output "$SIGNED"
python3 "$HARMONY_ROOT/scripts/verify_hap.py" "$SIGNED" HarmonyOS
devices=$(hdc list targets)
mapfile -t targets < <(printf '%s\n' "$devices" | tr -d '\r' | grep -Ev '^$|^\[Empty\]$')
target=${1:-}
if [[ -z "$target" && ${#targets[@]} == 1 ]]; then target=${targets[0]}; fi
if [[ -z "$target" ]] || ! printf '%s\n' "${targets[@]}" | grep -Fxq -- "$target"; then
  echo "请连接并授权手机，多台设备时用 bash scripts/install.sh <设备ID> 指定。当前设备: $devices" >&2
  exit 1
fi
# HDC can report transfer success before the device rejects an install with status zero.
run_hdc_checked() {
  local result
  result=$(hdc -t "$target" "$@" 2>&1) || { printf '%s\n' "$result" >&2; return 1; }
  printf '%s\n' "$result"
  if grep -Eqi '\b(fail(ed|ure)?|error|denied|unsuccessful)\b' <<< "$result"; then
    return 1
  fi
  grep -Eqi '\bsuccess(ful(ly)?)?\b' <<< "$result"
}
run_hdc_checked install -r "$OUTPUT/$SIGNED"
run_hdc_checked shell aa start -a EntryAbility -b "$BUNDLE"
