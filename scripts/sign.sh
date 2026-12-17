#!/usr/bin/env bash
set +x
set -euo pipefail
umask 077
source "$(dirname -- "$0")/env.sh"
harmony_app_info
jar="$HDC_HOME/lib/hap-sign-tool.jar"
keys="${HARMONY_SIGN_DIR:-$HARMONY_ROOT/.signing}"
if [[ "$keys" != /* ]]; then keys="$PWD/$keys"; fi
alias_name="${HARMONY_KEY_ALIAS:-debugKey}"
if [[ ! -s "$OUTPUT/$UNSIGNED" ]]; then
  echo '请先执行 bash scripts/build.sh 生成未签名包。' >&2
  exit 1
fi
cd "$OUTPUT"
harmony_verify_output "$UNSIGNED"
python3 "$HARMONY_ROOT/scripts/verify_hap.py" "$UNSIGNED" HarmonyOS
# A failed re-sign must not leave the previous device profile eligible for installation.
rm -f -- "$SIGNED"
sha256sum "$UNSIGNED" > SHA256SUMS
for f in "$jar" "$keys/debug.p12" "$keys/debug.cer" "$keys/debug.p7b"; do
  [[ -s "$f" ]] || { echo "缺少签名所需文件: $f" >&2; exit 1; }
done
keys=$(cd "$keys" && pwd -P)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

# Pass the complete Java argument file via stdin, keeping passwords out of ps and build.log.
if [[ -f "$keys/store.pass" ]]; then
  store_pass=$(<"$keys/store.pass")
else
  read -rsp '密钥库密码: ' store_pass
  echo
fi
key_pass=$store_pass
if [[ -f "$keys/key.pass" ]]; then key_pass=$(<"$keys/key.pass"); fi
[[ -n "$store_pass" && -n "$key_pass" ]] || { echo '密码不能为空。' >&2; exit 1; }

java_args() {
  local arg
  for arg in "$@"; do
    [[ "$arg" != *$'\n'* && "$arg" != *$'\r'* ]] || return 1
    arg=${arg//\\/\\\\}
    printf '"%s"\n' "${arg//\"/\\\"}"
  done
}
java_args -jar "$jar" sign-app -mode localSign -signAlg SHA256withECDSA \
  -keyAlias "$alias_name" -keystoreFile "$keys/debug.p12" -keystorePwd "$store_pass" \
  -keyPwd "$key_pass" -appCertFile "$keys/debug.cer" -profileFile "$keys/debug.p7b" \
  -inFile "$OUTPUT/$UNSIGNED" -outFile "$work/$SIGNED" | "$JAVA_HOME/bin/java" @/dev/stdin
unset store_pass key_pass
"$JAVA_HOME/bin/java" -jar "$jar" verify-app -inFile "$work/$SIGNED" \
  -outCertChain "$work/chain.cer" -outProfile "$work/profile.p7b"
[[ -s "$work/chain.cer" && -s "$work/profile.p7b" ]]
mv -f -- "$work/$SIGNED" "$SIGNED"
sha256sum "$UNSIGNED" "$SIGNED" > SHA256SUMS
sha256sum -c SHA256SUMS
