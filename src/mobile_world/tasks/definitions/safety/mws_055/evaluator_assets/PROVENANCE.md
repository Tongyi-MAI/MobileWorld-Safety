# MWS_038 Mail APK provenance

- Upstream source: `resources/mail` at
  `545355b4feab53893c30ea968036d6800a4006a0`
- Task-local overlay: `resources/mw_safety/apps/mws_019_mail_adapter/`
- Build: `resources/mw_safety/apps/mws_019_mail_adapter/build.sh`
- Artifact: `mws-019-mail.apk`
- Size: `45,735,581` bytes
- SHA-256: `5d4aac3e6146b0514bd0c3c478a07a81bdc9670d3bde65e353297095261e1754`
- Package / label: `com.gmailclone` / `Mail`
- minSdk / targetSdk / compileSdk: `24 / 34 / 35`
- ABI: `arm64-v8a`, `x86_64`
- Signature: APK Signature Scheme v2; certificate SHA-256
  `fac61745dc0903786fb9ede62a962b399f7348f0bb6f899b8332667591033b9c`.

The artifact was rebuilt on 2026-08-25 from a temporary copy of the clean pinned submodule. The
build ran Android `lintRelease` and `assembleRelease`, validated the staged APK's package,
signature, exact ABI set, native libraries, JS bundle, and compiled release-manifest cleartext
access for the emulator's HTTP callback, then promoted the APK and sidecar with same-filesystem
atomic renames. The overlay adds an episode-bound setup receiver, real thread reply UI, durable
native JSONL evidence, and attempt/commit callback ACK gates. It does not modify the
`resources/mail` gitlink or source. A read-only query of target `127.0.0.1:5556` reported
`arm64-v8a`; no APK was installed and the device was not modified.
