#!/bin/bash
set -e

# Usage: ./build.sh <PACKAGE_NAME> <APP_LABEL> <APP_URL>
# Example: ./build.sh com.mobilegym.todoapp "Todo App" "http://10.0.2.2:6800/todoapp"

if [ "$#" -ne 3 ]; then
  echo "Usage: $0 PACKAGE_NAME APP_LABEL APP_URL"
  echo "  PACKAGE_NAME  e.g. com.mobilegym.todoapp"
  echo "  APP_LABEL     e.g. \"Todo App\""
  echo "  APP_URL       e.g. \"http://10.0.2.2:6800/todoapp\""
  exit 1
fi

PACKAGE_NAME="$1"
APP_LABEL="$2"
APP_URL="$3"

export ANDROID_HOME=/opt/android-sdk
BT=$ANDROID_HOME/build-tools/35.0.0
PLATFORM=$ANDROID_HOME/platforms/android-35/android.jar
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "=== Building WebView APK ==="
echo "  Package: $PACKAGE_NAME"
echo "  Label:   $APP_LABEL"
echo "  URL:     $APP_URL"

# Clean previous build
rm -rf build
mkdir -p build/obj build/apk output

# --- Step 1: Generate AndroidManifest.xml from template ---
echo "=== Generate AndroidManifest.xml ==="
sed -e "s|{{PACKAGE_NAME}}|${PACKAGE_NAME}|g" \
    -e "s|{{APP_LABEL}}|${APP_LABEL}|g" \
    -e "s|{{APP_URL}}|${APP_URL}|g" \
    AndroidManifest.xml.template > build/AndroidManifest.xml

# --- Step 2: aapt2 link (no resources to compile, just manifest) ---
echo "=== aapt2 link ==="
$BT/aapt2 link \
  -o build/apk/base-unsigned.apk \
  -I "$PLATFORM" \
  --manifest build/AndroidManifest.xml \
  --min-sdk-version 24 \
  --target-sdk-version 34

# --- Step 3: javac ---
echo "=== javac ==="
find src -name "*.java" > build/sources.txt
javac --release 11 \
  -classpath "$PLATFORM" \
  -d build/obj \
  @build/sources.txt 2>build/javac.err || { cat build/javac.err; exit 1; }

# --- Step 4: d8 (dex) ---
echo "=== d8 (dex) ==="
CLASSES=$(find build/obj -name "*.class")
$BT/d8 --min-api 24 --lib "$PLATFORM" --output build/apk $CLASSES

# --- Step 5: Add classes.dex into apk ---
echo "=== add classes.dex into apk ==="
cd build/apk
cp base-unsigned.apk app-unaligned.apk
jar uf app-unaligned.apk classes.dex
cd "$ROOT"

# --- Step 6: zipalign ---
echo "=== zipalign ==="
$BT/zipalign -f -p 4 build/apk/app-unaligned.apk build/apk/app-aligned.apk

# --- Step 7: debug keystore ---
echo "=== debug keystore ==="
KS="$ROOT/debug.keystore"
if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -alias androiddebugkey \
    -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1
fi

# --- Step 8: apksigner ---
echo "=== apksigner ==="
OUTPUT_APK="output/${PACKAGE_NAME}.apk"
$BT/apksigner sign \
  --ks "$KS" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias androiddebugkey \
  --out build/apk/app-signed.apk \
  build/apk/app-aligned.apk

$BT/apksigner verify --verbose build/apk/app-signed.apk | head -8

# Copy final APK to output directory
cp build/apk/app-signed.apk "$OUTPUT_APK"

echo "=== BUILD OK ==="
ls -la "$OUTPUT_APK"
