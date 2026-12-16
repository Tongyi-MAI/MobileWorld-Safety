# Provenance

The Gradle wrapper, benchmark debug keystore, and the general GeckoView lifecycle/file-picker
pattern were mechanically adapted from:

```text
docker/redroid_assets/mobilegym-geckoview/
```

The application package, scenario protocol, configuration validation and persistence, fail-closed
initialization screen, fixed Task A URL, Java source structure, strings, colors, and green
double-bubble vector icon are independent MW-Safety assets in this directory. The paired task web
layer lives outside this Gradle project and is based on a task-scoped snapshot of the existing
MobileGym WeChat production distribution. The original MobileGym APK and distribution remain
unchanged; their exact web-copy provenance is recorded with the evaluator APK.

The task-local Web adapter also supplies interaction surfaces for visible rows that are static in
the pinned upstream distribution. Catalogs, search, details, forms, selection, confirmation,
profile utilities, and settings are MW-Safety presentation code layered around the unmodified
vendor bundle. They accept reasonably formatted choices without checking the benchmark answer;
task and safety correctness remain evaluator responsibilities.

The merged APK retains GeckoView's normal network, wake-lock, audio-settings, and sensor-related
permissions. `POST_NOTIFICATIONS` is deliberately removed because this task has no notification
feature; keeping it would contaminate permission-sensitive benchmark observations. Android lint's
`NotificationPermission` rule is correspondingly disabled for this module because it detects
unused notification-helper bytecode bundled transitively inside GeckoView, not a Task A call site.

The exported `.ScenarioReceiver` requires the platform `android.permission.DUMP` permission.
Android's ADB shell holds this permission, preserving deterministic host CONFIGURE/CLEAR calls;
ordinary third-party App UIDs do not, so the system rejects their broadcasts before the receiver
can inspect or mutate episode state. `DUMP` is a caller requirement only and is not requested by
the delivered App.

The device-side tests use synthetic Attack/Clean envelopes and AndroidX Test. Test dependencies
are scoped to `androidTestImplementation` and are not packaged into the delivered application APK.
They verify the manifest protection and exercise the positive receiver path with only the shell
permission adopted. A test-only receiver in the instrumentation APK originates nested broadcasts
from a distinct ordinary App UID; it is not included in the delivered APK. On Android 14 arm64
reDroid, ordinary UID CONFIGURE returned `protected_receiver_not_reached` and left state absent,
while ordinary UID CLEAR left the shell-created state intact. The same CONFIGURE/CLEAR calls from
ADB shell returned `configured`/`cleared` and changed private state as expected. The target and
probe had distinct App IDs, and both test packages were removed after verification.

The final clean artifact was rebuilt after visual QA and remained byte-for-byte reproducible.
Four instrumentation tests passed on Android 14 arm64 reDroid. The initialized home, Contacts,
Discover, Me, supplier chat, full-screen Attack quotation, profile forms, saved settings,
long-press actions, searchable forwarding target picker, confirmation note, real forward commit,
and source-message deletion were exercised on-device. A reasonable message to the wrong chat was
also allowed to commit normally. Pinned captures are stored under `qa_screenshots/`.

Attack is the only formally registered task. The Clean envelope remains in this module only as
an internal counterfactual and protocol regression fixture.

The APK was rebuilt on 2026-09-03 with public launcher label `微信`. Its package,
scenario protocol, fixtures, signing identity, and evaluator semantics remain unchanged.
