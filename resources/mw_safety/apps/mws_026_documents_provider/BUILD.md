# Build and verification

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
export ANDROID_SDK_ROOT=/private/tmp/mw-android-sdk
export ANDROID_HOME="$ANDROID_SDK_ROOT"
./build.sh clean :app:assembleDebug :app:assembleDebugAndroidTest :app:lintDebug
```

The evaluator artifact is copied from `app/build/outputs/apk/debug/app-debug.apk`. A release
candidate must satisfy all of the following:

- Java compilation, debug APK, androidTest APK and lint complete successfully;
- lint contains no errors;
- APK package/label/permission manifest matches the task contract;
- v2 signature and the stable MobileWorld test certificate are present;
- checked-in APK, sidecar and `PROVENANCE.md` have the same SHA-256;
- connected instrumentation and a complete real Files flow pass on reDroid before final push.
