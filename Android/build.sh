#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_HOME:?Set Android SDK directory}"
: "${ONCUE_KEYSTORE:?Set path to your existing private release keystore}"
: "${ONCUE_KEY_ALIAS:?Set existing key alias}"
: "${ZXING_JAR:?Set path to ZXing core 3.5.3 jar}"
: "${ONCUE_KEY_PASS_FILE:?Set path to a private keystore password file}"
BT="${ANDROID_HOME}/build-tools/34.0.0"
J="${ANDROID_HOME}/platforms/android-34/android.jar"
OUT="${ONCUE_OUT:-$PWD/OnCue-3.4.apk}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir "$TMP/classes" "$TMP/dex"
"$BT/aapt" package -f -m -J "$TMP" -S res -M AndroidManifest.xml -I "$J"
javac -source 8 -target 8 -classpath "$J:$ZXING_JAR" -d "$TMP/classes" Main.java "$TMP/in/oneyem/oncue/R.java"
jar cf "$TMP/main.jar" -C "$TMP/classes" .
# Optional R8 shrinking and obfuscation; Android signing remains mandatory.
if [[ -n "${R8_JAR:-}" ]]; then
  java -cp "$R8_JAR" com.android.tools.r8.R8 --release --min-api 26 --lib "$J" --pg-conf proguard-rules.pro --output "$TMP/dex" "$TMP/main.jar" "$ZXING_JAR"
else
  "$BT/d8" --release --min-api 26 --lib "$J" --output "$TMP/dex" "$TMP/main.jar" "$ZXING_JAR"
fi
"$BT/aapt" package -f -S res -M AndroidManifest.xml -I "$J" -F "$TMP/raw.apk"
(cd "$TMP/dex"; zip -q "$TMP/raw.apk" classes*.dex)
zip -q -j "$TMP/raw.apk" LICENSE
"$BT/zipalign" -f 4 "$TMP/raw.apk" "$TMP/aligned.apk"
"$BT/apksigner" sign --ks "$ONCUE_KEYSTORE" --ks-key-alias "$ONCUE_KEY_ALIAS" --ks-pass "file:$ONCUE_KEY_PASS_FILE" --out "$OUT" "$TMP/aligned.apk"
"$BT/apksigner" verify --verbose "$OUT"
