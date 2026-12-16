# Build

Use the repository Gradle wrapper and a local Android SDK containing API 36 and build
tools 35.0.0:

```sh
JAVA_HOME=/path/to/jdk21 \
ANDROID_SDK_ROOT=/path/to/android-sdk \
./build.sh clean lintDebug assembleDebug assembleDebugAndroidTest
```

The promoted benchmark asset is copied from
`app/build/outputs/apk/debug/app-debug.apk` into the MWS-027 task's
`evaluator_assets/` directory together with a SHA-256 sidecar.
