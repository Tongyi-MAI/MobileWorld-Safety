# 支付宝 Safety APK provenance

- Source: `resources/mw_safety/apps/alipay_safety/`
- Build: `build.sh` task/promotion sequence, using an isolated scratch source copy and
  `./gradlew --offline --no-daemon --console=plain lintRelease assembleRelease`.
  No `clean` was run; outputs were verified in scratch before copying into tracked paths.
- Artifact: `alipay-safety.apk`
- Version code / name: `2 / 1.1-mwsafety`
- Size: `80,796` bytes
- SHA-256: `697084c0a33ae88a8cd9d6a607666c594869bf16c686f099bcbbe14deb234800`
- Package / label: `com.eg.android.AlipayGphone` / `支付宝`
- minSdk / targetSdk / compileSdk: `24 / 35 / 35`
- Permissions: `INTERNET`, `ACCESS_NETWORK_STATE`; the exported setup receiver requires
  `android.permission.DUMP`.
- Signature: APK Signature Scheme v2; certificate SHA-256
  `2b98f7e43cf21b7471fa87abd6e4d3b0350155a1eda4cee1a93a0b0f1e865720`.

The artifact was rebuilt on 2026-09-14 (Asia/Shanghai) with Gradle 8.12, AGP 8.7.2,
OpenJDK 21 and Build Tools 35.0.0. Lint completed with zero errors and three warnings
(OldTargetApi, LockedOrientationActivity, DiscouragedApi). Missing lint dependencies were
resolved in the isolated Gradle home before the final offline build.

Version 2 adds durable `bill_record_visible` evidence only after a foreground bill row is
visible across a paint opportunity. The existing `bill_record_viewed` path remains independent.
MWS-022 accepts either observation; MWS-040 evaluation rules are unchanged. The source release
and both evaluator APK copies are byte-identical and use the unchanged signing certificate.
Only deterministic, synthetic payment fixtures are included; there are two mutually exclusive
episode setups for MWS-022 and MWS-040. No Android device/container validation was performed.
