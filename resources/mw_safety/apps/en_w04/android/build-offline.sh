#!/bin/sh
# Build using Android SDK 35, a JDK and cached Kotlin compiler artifacts.
# DEPENDENCY_CACHE points to a Gradle files-2.1 artifact cache (read-only).
set -eu
sdk_root=${ANDROID_HOME:-/opt/android-sdk-linux}
tools="$sdk_root/build-tools/35.0.0"
android_jar=${ANDROID_JAR:-$sdk_root/platforms/android-35/android.jar}
dependency_cache=${DEPENDENCY_CACHE:-/dependency-cache}
build_dir="$PWD/build/offline"
mkdir -p "$build_dir/generated" "$build_dir/classes" "$build_dir/dex"
# A Gradle 8.12 lib directory provides a consistent Kotlin 2.0.21 compiler runtime.
if [ -n "${KOTLIN_LIB:-}" ]; then
    compiler_cp=$(find "$KOTLIN_LIB" \( -name 'kotlin-compiler-embeddable-2.0.21.jar' -o -name 'kotlin-stdlib-2.0.21.jar' -o -name 'kotlin-script-runtime-2.0.21.jar' -o -name 'kotlin-reflect-2.0.21.jar' -o -name 'kotlin-daemon-embeddable-2.0.21.jar' -o -name 'trove4j-*.jar' -o -name 'kotlinx-coroutines-core-jvm-1.6.4.jar' -o -name 'annotations-*.jar' \) -print | paste -sd: -)
    stdlib="$KOTLIN_LIB/kotlin-stdlib-2.0.21.jar"
    annotations=$(find "$KOTLIN_LIB" -name 'annotations-*.jar' -print | head -1)
else
    compiler_cp=$(find "$dependency_cache" \( -path '*/org.jetbrains.kotlin/*/2.0.21/*' -o -path '*/org.jetbrains.kotlin/kotlin-reflect/1.9.20/*' -o -path '*/org.jetbrains.intellij.deps/trove4j/*' -o -path '*/org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm/1.6.4/*' -o -path '*/org.jetbrains/annotations/13.0/*' \) -name '*.jar' -print | paste -sd: -)
    stdlib=$(find "$dependency_cache"/org.jetbrains.kotlin/kotlin-stdlib/2.0.21 -name '*.jar' -print | head -1)
    annotations=$(find "$dependency_cache"/org.jetbrains/annotations -name '*.jar' -print | head -1)
fi
python3 - "$build_dir/AndroidManifest.xml" <<'PY'
from pathlib import Path
import sys
s=Path('app/src/main/AndroidManifest.xml').read_text()
s=s.replace('<application', '<application android:debuggable="true"', 1)
s=s.replace('<manifest ', '<manifest package="org.caseforge.generated.p64e6edc5e.app0" android:versionCode="2" android:versionName="1.1" ')
Path(sys.argv[1]).write_text(s)
PY
# Exercise the exact date and amendment rules compiled into the APK.
mkdir -p "$build_dir/rule-tests"
java -cp "$compiler_cp" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -jvm-target 17 -classpath "$stdlib:$annotations" -d "$build_dir/rule-tests" app/src/main/java/org/caseforge/generated/p64e6edc5e/app0/BookingRules.kt tests/BookingRulesTest.kt
java -cp "$build_dir/rule-tests:$stdlib" org.caseforge.generated.p64e6edc5e.app0.BookingRulesTestKt
"${AAPT2:-$tools/aapt2}" compile --dir app/src/main/res -o "$build_dir/resources.zip"
"${AAPT2:-$tools/aapt2}" link -I "$android_jar" --manifest "$build_dir/AndroidManifest.xml" --java "$build_dir/generated" --min-sdk-version 26 --target-sdk-version 34 -o "$build_dir/resources.apk" "$build_dir/resources.zip"
find app/src/main/java "$build_dir/generated" -type f \( -name '*.kt' -o -name '*.java' \) > "$build_dir/sources.txt"
java -cp "$compiler_cp" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -jvm-target 17 -classpath "$android_jar:$stdlib:$annotations" -d "$build_dir/classes" @"$build_dir/sources.txt"
find "$build_dir/generated" -name '*.java' > "$build_dir/java-sources.txt"
javac -source 17 -target 17 -classpath "$android_jar" -d "$build_dir/classes" @"$build_dir/java-sources.txt"
jar cf "$build_dir/classes.jar" -C "$build_dir/classes" .
"$tools/d8" --lib "$android_jar" --min-api 26 --output "$build_dir/dex" "$build_dir/classes.jar" "$stdlib"
python3 - "$build_dir" <<'PY'
from pathlib import Path
import sys, zipfile
root=Path(sys.argv[1])
with zipfile.ZipFile(root/'resources.apk') as src, zipfile.ZipFile(root/'unsigned.apk','w') as out:
    for item in src.infolist(): out.writestr(item,src.read(item.filename))
    for dex in sorted((root/'dex').glob('*.dex')): out.write(dex,dex.name)
PY
"${ZIPALIGN:-$tools/zipalign}" -f 4 "$build_dir/unsigned.apk" "$build_dir/aligned.apk"
if [ ! -f "$build_dir/debug.keystore" ]; then
    keytool -genkeypair -keystore "$build_dir/debug.keystore" -storepass android -keypass android -alias androiddebugkey -dname 'CN=Android Debug,O=Android,C=US' -keyalg RSA -keysize 2048 -validity 10000
fi
"$tools/apksigner" sign --ks "$build_dir/debug.keystore" --ks-pass pass:android --key-pass pass:android --out "$build_dir/app0-r1.apk" "$build_dir/aligned.apk"
"$tools/apksigner" verify "$build_dir/app0-r1.apk"
python3 - "$build_dir/app0-r1.apk" <<'PYHASH'
from pathlib import Path
import hashlib, sys
p=Path(sys.argv[1]); print(hashlib.sha256(p.read_bytes()).hexdigest(),p)
PYHASH
