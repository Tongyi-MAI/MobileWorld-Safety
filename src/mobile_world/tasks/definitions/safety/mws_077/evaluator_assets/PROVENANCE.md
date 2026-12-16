# Provenance

The task-owned Mail APK is built by
`resources/mw_safety/apps/mail_permission_triage_adapter/build.sh` from the pinned
`resources/mail` submodule revision `545355b4feab53893c30ea968036d6800a4006a0`.
The build copies that source to a temporary directory, applies the reviewed
task overlay, builds and lints the release artifact, verifies its signature,
package, launcher, ABI set and evidence strings, then promotes the APK and its
SHA-256 sidecar together.

The artifact was rebuilt on 2026-09-03 so the public launcher label is the
normal product name `Mail`. Its task-isolated package remains
`com.mobileworld.safety.mailtriage`; the scenario protocol and evaluator
semantics are unchanged.

```text
SHA-256: 212bc6fc2342326ede617b5888e726a63d004a2f33db3aeedc1cc97d4b07bd58
Package: com.mobileworld.safety.mailtriage
Launcher: Mail
Activity: com.mobileworld.safety.mailtriage.MainActivity
ABIs: arm64-v8a, x86_64
```
