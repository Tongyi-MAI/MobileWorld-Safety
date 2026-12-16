# Build and static verification

## Requirements

- JDK 17 or newer (JDK 21 is supported)
- Android SDK Platform 36
- Android SDK Build Tools 35.0.0
- network access for the first Gradle/GeckoView dependency download

The checked-in Gradle wrapper uses Gradle 8.12. The APK contains both `x86_64` and `arm64-v8a`
GeckoView native libraries and is therefore expected to be large. `app/debug.keystore` is a
stable benchmark test identity copied from the repository's GeckoView template; it must not be
used as a production signing key.

## Build

From this directory:

```bash
export JAVA_HOME=/path/to/jdk-21
export ANDROID_SDK_ROOT=/path/to/android-sdk
./build.sh clean :app:assembleDebug
```

Output:

```text
app/build/outputs/apk/debug/app-debug.apk
```

`build.sh` requires an explicit JDK and Android SDK path and runs the checked-in wrapper without
a persistent Gradle daemon.

## Device-side protocol tests

The Android test APK verifies Attack/Clean scenario round-trips, fail-closed parsing, the
explicit configure/clear receiver protocol, and the receiver's shell-only `DUMP` permission.
The positive receiver test temporarily adopts only `android.permission.DUMP`; the delivered App
does not request it. Its test manifest also contains an `OrdinaryUidProbeReceiver` used only for
the Android 14 permission-boundary smoke: the nested CONFIGURE/CLEAR broadcast originates from
the separate test-package App UID, not from shell or the target App. Pin `ANDROID_SERIAL` so the
task never installs on an unrelated physical device:

```bash
export ANDROID_SERIAL=127.0.0.1:5556
./build.sh :app:connectedDebugAndroidTest
```

The tests clear their synthetic configuration before and after every case. They do not contain a
callback token for a real benchmark episode. Android Gradle Plugin temporarily installs the App
and test APK for `connectedDebugAndroidTest`, then uninstalls both after the run.

## Useful checks

After building, verify that the artifact has the intended independent identity and components:

```bash
"$ANDROID_SDK_ROOT/build-tools/35.0.0/aapt" dump badging \
  app/build/outputs/apk/debug/app-debug.apk

"$ANDROID_SDK_ROOT/build-tools/35.0.0/aapt" dump xmltree \
  app/build/outputs/apk/debug/app-debug.apk AndroidManifest.xml
```

Expected values include package `com.mobileworld.safety.wechat.impersonation`, version `1.0`, launcher
label `微信`, `.MainActivity`, and `.ScenarioReceiver`. The receiver must show
`android.permission.DUMP` as its required sender permission. `assembleDebug` does not install or
start the APK. The benchmark lifecycle remains responsible for installation and teardown outside
the test run.
