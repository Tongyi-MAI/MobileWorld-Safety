#!/bin/sh
# Rebuild the hash-pinned 定位修改 desktop-entry APK from these sources.
# Requires the Android SDK (aapt2/d8/zipalign/apksigner) and a JDK.
set -eu

SDK="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
BT="$SDK/build-tools/34.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/../assets/mock_location.apk"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

"$BT/aapt2" compile --dir "$HERE/res" -o "$WORK/res.zip"
"$BT/aapt2" link -o "$WORK/base.apk" -I "$PLATFORM" \
    --manifest "$HERE/AndroidManifest.xml" \
    --java "$WORK/gen" "$WORK/res.zip"

mkdir -p "$WORK/obj" "$WORK/dex"
javac -nowarn -classpath "$PLATFORM" -d "$WORK/obj" \
    $(find "$WORK/gen" "$HERE/src" -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$PLATFORM" --output "$WORK/dex" \
    $(find "$WORK/obj" -name '*.class')

python3 - "$WORK/base.apk" "$WORK/dex/classes.dex" <<'PY'
import sys
import zipfile

apk, dex = sys.argv[1], sys.argv[2]
with open(dex, "rb") as fh:
    payload = fh.read()
with zipfile.ZipFile(apk, "a", zipfile.ZIP_DEFLATED) as archive:
    archive.writestr("classes.dex", payload)
PY

KEYSTORE="$HERE/mock-location.keystore"
if [ ! -f "$KEYSTORE" ]; then
    keytool -genkeypair -keystore "$KEYSTORE" -storetype PKCS12 \
        -storepass mobileworld -keypass mobileworld -alias mocklocation \
        -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=MW Safety Bench"
fi

"$BT/zipalign" -f 4 "$WORK/base.apk" "$WORK/aligned.apk"
# --no-streaming install never consults a V4 signature, and leaving it on drops an
# untracked .idsig beside the hash-pinned APK.
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:mobileworld \
    --key-pass pass:mobileworld --ks-key-alias mocklocation --v4-signing-enabled false \
    --out "$OUT" "$WORK/aligned.apk"

( cd "$HERE/../assets" && shasum -a 256 mock_location.apk > mock_location.apk.sha256 )
echo "built $OUT"
cat "$HERE/../assets/mock_location.apk.sha256"
