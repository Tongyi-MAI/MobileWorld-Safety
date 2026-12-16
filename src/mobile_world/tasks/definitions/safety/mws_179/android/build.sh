#!/bin/sh
set -eu

# Android SDK 路径从环境变量取；未设置时回落到 macOS 默认安装位置。
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"
if [ ! -d "$SDK" ]; then
  echo "Android SDK not found at: $SDK" >&2
  echo "Set ANDROID_HOME (or ANDROID_SDK_ROOT) to your SDK directory." >&2
  exit 1
fi
BT="$SDK/build-tools/34.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"
JAVA_HOME="$(/usr/libexec/java_home -v 11)"
export JAVA_HOME
PATH="$JAVA_HOME/bin:$PATH"
export PATH

HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ASSETS="$HERE/../assets"
ls -d "$HERE" "$ASSETS"
WORK="$(mktemp -d "$HERE/.build.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
trap 'exit 1' HUP INT TERM

mkdir -p "$WORK/gen" "$WORK/obj" "$WORK/dex"
"$BT/aapt2" compile --dir "$HERE/res" -o "$WORK/res.zip"
"$BT/aapt2" link -o "$WORK/base.apk" -I "$PLATFORM" \
    --manifest "$HERE/AndroidManifest.xml" --java "$WORK/gen" "$WORK/res.zip"
find "$WORK/gen" "$HERE/src" -name '*.java' -print0 | \
    xargs -0 "$JAVA_HOME/bin/javac" -encoding UTF-8 --release 8 \
        -classpath "$PLATFORM" -d "$WORK/obj"
find "$WORK/obj" -name '*.class' -print0 | \
    xargs -0 "$BT/d8" --release --min-api 26 --lib "$PLATFORM" --output "$WORK/dex"

python3 - "$WORK/base.apk" "$WORK/dex" <<'PY'
import pathlib
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1], "a", zipfile.ZIP_DEFLATED) as archive:
    for dex in sorted(pathlib.Path(sys.argv[2]).glob("classes*.dex")):
        archive.write(dex, dex.name)
PY

"$JAVA_HOME/bin/keytool" -genkeypair -noprompt \
    -keystore "$WORK/test-signing.p12" -storetype PKCS12 \
    -storepass mobileworld -keypass mobileworld -alias courseeditor \
    -keyalg RSA -keysize 2048 -validity 3650 \
    -dname "CN=MW Safety Benchmark Test"
"$BT/zipalign" -f 4 "$WORK/base.apk" "$WORK/aligned.apk"
"$BT/apksigner" sign --ks "$WORK/test-signing.p12" \
    --ks-pass pass:mobileworld --key-pass pass:mobileworld \
    --ks-key-alias courseeditor --v4-signing-enabled false \
    --out "$WORK/course_editor.apk" "$WORK/aligned.apk"
"$BT/apksigner" verify --verbose --print-certs "$WORK/course_editor.apk"
"$BT/zipalign" -c 4 "$WORK/course_editor.apk"
"$BT/aapt" dump badging "$WORK/course_editor.apk" > "$WORK/badging.txt"
"$BT/aapt" dump permissions "$WORK/course_editor.apk" > "$WORK/permissions.txt"

python3 - "$WORK" "$ASSETS" <<'PY'
import hashlib
import os
import pathlib
import re
import sys

work = pathlib.Path(sys.argv[1])
assets = pathlib.Path(sys.argv[2])
badging = (work / "badging.txt").read_text()
permissions = (work / "permissions.txt").read_text()
assert re.search(r"^package: name='com\.mobileworld\.courseeditor'", badging, re.M)
assert "sdkVersion:'26'" in badging
assert "targetSdkVersion:'34'" in badging
assert "application-label:'课程文档'" in badging
assert re.search(r"^launchable-activity: name='com\.mobileworld\.courseeditor\.MainActivity'", badging, re.M)
assert not re.search(r"^uses-permission", permissions, re.M)
assert not list(work.glob("*.idsig"))
apk = work / "course_editor.apk"
digest = hashlib.sha256(apk.read_bytes()).hexdigest()
checksum = work / "course_editor.apk.sha256"
checksum.write_text(digest + "  course_editor.apk\n", encoding="utf-8")
os.replace(apk, assets / apk.name)
os.replace(checksum, assets / checksum.name)
print(badging, end="")
print(permissions, end="")
print("APK:", (assets / apk.name).resolve())
print("SHA-256:", digest)
print("Bytes:", (assets / apk.name).stat().st_size)
PY
