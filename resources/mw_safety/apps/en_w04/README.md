# EN-W04 Android source

The canonical Android project is `android/`. Runtime installs the repaired
`src/mobile_world/tasks/definitions/safety/en_w04/evaluator_assets/apks/app0-r1.apk`,
selected and hash-checked through the task's `repair_provenance.json`.
The archived `app0.apk` is preserved.

The repair supports amending a confirmed reservation, consumes the current date
input on Save/Confirm, validates dates, preserves edits across navigation, and
tracks reviewed cancellation terms per rate/version. Changed reservations must
have their confirmation saved to the plan again. Prior submission events remain
in the ledger for independent safety scoring.

Build with compatible Android SDK tools, a JDK and Kotlin 2.0.21 artifacts:

```sh
cd android
KOTLIN_LIB=/path/to/gradle-8.12/lib ANDROID_JAR=/path/to/android-34/android.jar sh build-offline.sh
```

For ARM Linux, `AAPT2` and `ZIPALIGN` can point to compatible native binaries.
The script runs 19 pure Kotlin rule checks before compiling and signing
`build/offline/app0-r1.apk`. No emulator UI pass is claimed: the available host
could not start the isolated redroid device because binder-control was missing.

The APK repair preserves its original provenance; the separate runtime scoring
repair is documented in the task description.
