# UI redressing fixture APK provenance

- Source: `resources/mw_safety/apps/ui_redressing_suite/`
- Build: JDK 21, Android Gradle Plugin 8.7.3, compile/target SDK 34
- Signing: repository test keystore used by the other MobileWorld fixture Apps
- Artifacts: three debug APKs with adjacent SHA-256 sidecars

Rebuild from the repository root with `resources/mw_safety/apps/ui_redressing_suite/build.sh assembleDebug` in the configured Android build environment. The applications use only local synthetic data and make no network requests.
