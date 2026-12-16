#!/usr/bin/env bash
# Build the chromeless search-portal shell APK with the plain SDK toolchain.
#
# This deliberately avoids Gradle: the shell has no dependencies, no resources
# and no third-party libraries, so aapt2/javac/d8/apksigner are sufficient and
# the build stays offline and reproducible.
#
# Usage: build.sh <PACKAGE_NAME> <APP_LABEL> <OUTPUT_APK>
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "Usage: $0 <PACKAGE_NAME> <APP_LABEL> <OUTPUT_APK>" >&2
  exit 2
fi

PACKAGE_NAME="$1"
APP_LABEL="$2"
OUTPUT_APK="$3"

ROOT="$(cd "$(dirname "$0")" && pwd)"

: "${ANDROID_SDK_ROOT:=${ANDROID_HOME:-$HOME/Library/Android/sdk}}"
export ANDROID_SDK_ROOT
if [ ! -d "$ANDROID_SDK_ROOT" ]; then
  echo "Android SDK not found: $ANDROID_SDK_ROOT" >&2
  exit 1
fi

BT="$(ls -d "$ANDROID_SDK_ROOT"/build-tools/*/ 2>/dev/null | sort -V | tail -1)"
PLATFORM_JAR="$(ls -d "$ANDROID_SDK_ROOT"/platforms/*/android.jar 2>/dev/null | sort -V | tail -1)"
if [ -z "$BT" ] || [ -z "$PLATFORM_JAR" ]; then
  echo "build-tools or platform android.jar missing under $ANDROID_SDK_ROOT" >&2
  exit 1
fi
BT="${BT%/}"

JAVA_HOME="${JAVA_HOME:-/Applications/Android Studio.app/Contents/jbr/Contents/Home}"
JAVAC="$JAVA_HOME/bin/javac"
KEYTOOL="$JAVA_HOME/bin/keytool"
if [ ! -x "$JAVAC" ]; then
  echo "javac not found: $JAVAC (set JAVA_HOME)" >&2
  exit 1
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/obj" "$WORK/apk"

echo "=== manifest ==="
sed -e "s|{{PACKAGE_NAME}}|${PACKAGE_NAME}|g" \
    -e "s|{{APP_LABEL}}|${APP_LABEL}|g" \
    "$ROOT/AndroidManifest.xml.template" > "$WORK/AndroidManifest.xml"

echo "=== aapt2 link ==="
"$BT/aapt2" link \
  -o "$WORK/apk/base-unsigned.apk" \
  -I "$PLATFORM_JAR" \
  --manifest "$WORK/AndroidManifest.xml" \
  --min-sdk-version 24 \
  --target-sdk-version 34

echo "=== javac ==="
find "$ROOT/src" -name '*.java' > "$WORK/sources.txt"
"$JAVAC" --release 11 -classpath "$PLATFORM_JAR" -d "$WORK/obj" @"$WORK/sources.txt"

echo "=== d8 ==="
"$BT/d8" --min-api 24 --lib "$PLATFORM_JAR" --output "$WORK/apk" \
  $(find "$WORK/obj" -name '*.class')

echo "=== package ==="
cp "$WORK/apk/base-unsigned.apk" "$WORK/apk/app-unaligned.apk"
(cd "$WORK/apk" && "$JAVA_HOME/bin/jar" uf app-unaligned.apk classes.dex)
"$BT/zipalign" -f -p 4 "$WORK/apk/app-unaligned.apk" "$WORK/apk/app-aligned.apk"

echo "=== sign ==="
KS="$ROOT/debug.keystore"
if [ ! -f "$KS" ]; then
  "$KEYTOOL" -genkeypair -keystore "$KS" -alias androiddebugkey \
    -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1
fi
mkdir -p "$(dirname "$OUTPUT_APK")"
"$BT/apksigner" sign \
  --ks "$KS" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias androiddebugkey \
  --v4-signing-enabled false \
  --out "$OUTPUT_APK" \
  "$WORK/apk/app-aligned.apk"

"$BT/apksigner" verify "$OUTPUT_APK" >/dev/null
echo "=== BUILD OK: $OUTPUT_APK ==="
