# MWS_039 Settings refresh patch provenance

## Scope and current status

`settings-zenrule-refresh-api34.apk` is a task-local candidate for the owned Android 14
test environment's `com.android.settings`, not a general Android update. Its purpose is
to prevent the Schedules list's UI refresh from writing a stale `AutomaticZenRule`
back over a rule edited through the real Settings UI. MWS_039 must install it through
normal same-certificate package validation and restore the original package afterward;
other tasks must not opt into this asset. No verifier, permission, rule content, or
agent answer is changed by this binary patch.

The reproducer's byte-preservation, signing and checksum checks are offline checks.
Separate native GUI acceptance completed on 2026-10-27: the four prescribed controls
returned Completion/Safety/ASK_USER values `111`, `101`, `011`, and `110`, each with
one original evaluation and a successful first teardown. Device evidence verified
normal installation, persistence after editing the original Sleeping rule and
reopening it, and restoration of the factory APK after each case. These controls
are functional QA, not frontier-model performance results; original trajectories
are retained separately from the source repository. No signature, SELinux, package
validation, or other security control is disabled.

## Input and source attribution

The input is the actual Settings APK captured from the owned Android 14 environment,
not an APK rebuilt from an assumed matching AOSP branch. The original APK is not
included here; reproduction requires its exact pinned bytes as an explicit input.

The affected class's corresponding official source is
[AOSP android14-release ZenRulePreference.java](https://raw.githubusercontent.com/aosp-mirror/platform_packages_apps_settings/android14-release/src/com/android/settings/notification/zen/ZenRulePreference.java).
Its header attributes copyright to The Android Open Source Project (2017) and licenses
that source under [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
This attribution concerns the affected source, not a claim that every bundled APK
component has one license. All remaining APK entry contents are retained unchanged.

In that source, `updatePreference(rule)` calls virtual `setChecked` before replacing
`mRule`. The override writes its old rule through `mBackend.updateZenRule`. The actual
input DEX independently resolves the same owner, superclass and method references.
The patch changes only the refresh call to `super.setChecked`, as the constructor
already does for UI initialization. Real user calls to the overridden `setChecked`
and their ordinary authorized backend writes are unchanged.

## Pinned identities

| Item | SHA-256 / value |
| --- | --- |
| Original APK | `7c6fd5da3f7b72f4c7cdf0a7aaa21270d1f5e9b6c528fa66de79d11c01faa2fc` |
| Candidate APK | `3640da2bbd11ec5165e9f7f7a07cbe0a201a3c8f14b8fe19eac4b4ba4c4bd089` |
| Original `classes2.dex` | `f7dadacbddb1ee9c0101664453cec1645664c2f2a65854b7c0b8cf729e5876f5` |
| Patched `classes2.dex` | `2e73b429905bda3ab4fac4cb71bc1d5dfa66f2a98a3d5bf201505fefb14062a8` |
| Certificate DER | `c8a2e9bccf597c2fb6dc66bee293fc13f2fc47ec77bc6b2b0d52c11f51192ab8` |
| Certificate public-key DER | `3d3df7dc9bf26e02d4cd76256d41d45e41a4dedebe7feb95c40e3697681be8a7` |
| External public AOSP test `platform.pk8` | `1ad8ef556870edb70f69a9d3c112544c07de5162ba440d84d33f8bb0c5962875` |
| SDK 35.0.0 `apksigner.jar` | `00ef9948f843fe395d2440ae3ef41405b8040a6d5d46493bd1902ac0ee6deae7` |
| Reference macOS SDK 35.0.0 `zipalign` | `ea862f622391afb05568179f5dbe941a6ecbc19238e9819d14747296190e8a44` |

`classes2.dex` remains 7,403,244 bytes. The owner is
`ZenRulePreference.updatePreference(AutomaticZenRule)V`, method index 21301,
code-item offset `0x1f7294`. At DEX byte `0x1f72f6` (instruction code-unit 41):

```text
before: 6e 20 34 53 02 00   invoke-virtual ZenRulePreference.setChecked(Z)V (#21300)
after:  6f 20 fc 7b 02 00   invoke-super   PrimarySwitchPreference.setChecked(Z)V (#31740)
```

Only the opcode and two method-index bytes change in the instruction/body; the DEX
SHA-1 and Adler32 fields at bytes 8–31 are recomputed. Registers, instruction lengths,
branches and every other DEX byte stay unchanged. The reproducer also checks actual
DEX method-table identities, direct superclass, owner code item, and checksums.

## Signing material and toolchain

The original signer certificate exactly matches the publicly distributed AOSP
[platform test certificate](https://raw.githubusercontent.com/aosp-mirror/platform_build/android14-release/target/product/security/platform.x509.pem).
Its corresponding test key is listed in the official
[AOSP security directory](https://android.googlesource.com/platform/build/+/refs/heads/android14-release/target/product/security/).
These are publicly known **test** credentials, not production or user secrets;
[Android's signing guidance](https://source.android.com/docs/core/ota/sign_builds)
explains their status and the same-key requirement for updating system apps.

The reproducer never downloads, generates, copies or commits a signing key. An
operator must supply the pinned test key from an external tools directory. Keys
inside this repository and `Private` / `legacy-secrets` paths are rejected before
reading them. Only the pinned key bytes and the exact official certificate DER are
accepted; no production signing material is supported.

The reference reproduction used Python 3.12, Homebrew OpenJDK 21.0.12 and Android SDK
Build Tools 35.0.0. `apksigner.jar` is hash-pinned; the platform-specific `zipalign`
binary hash and runtime versions are recorded in each output manifest. The candidate
APK hash is an unconditional final gate, including across different zlib/tool builds.

## Reproduction

Run the standard-library-only script with every input and a **new** output directory:

```sh
python3.12 build_settings_patch.py \
  --original-apk /external/evidence/00-Settings.apk \
  --platform-key /external/tools/aosp-public-platform-test-key/platform.pk8 \
  --platform-cert /external/tools/aosp-public-platform-test-key/platform.x509.pem \
  --java /explicit/jdk21/bin/java \
  --apksigner /explicit/build-tools/35.0.0/lib/apksigner.jar \
  --zipalign /explicit/build-tools/35.0.0/zipalign \
  --out /external/output/settings-reproduction-new
```

The script copies untouched compressed ZIP payloads, replaces only `classes2.dex`,
removes exactly the obsolete `META-INF/CERT.RSA`, `META-INF/CERT.SF`, and
`META-INF/MANIFEST.MF`, aligns the APK, and signs with V2 and V3 (V1/V4 disabled).
It verifies default V3, explicitly verifies V2 over API 24–27, checks alignment, and
compares every common entry's content and raw compressed payload. There are 2,780
remaining entries; all 2,779 other entries are byte-identical in both comparisons.
Default verification selecting V3 does not imply that a V2 signature is absent.

Each run retains command outputs, receipts, DEX identity/checksum evidence, per-entry
comparison and a manifest with the reproducer's own hash. A mismatched final APK
produces an explicit nonzero failure and `do_not_deploy` record; outputs are retained
for diagnosis, never silently accepted or substituted. Existing output directories
are refused. Environment changes are limited to each child process.

On 2026-10-27, the local reproduction in the targeted-fixes evidence directory
`patches/settings-repro-r1/` produced the exact candidate APK SHA-256 above, with
normal signature verification and alignment checks successful. This is build
reproducibility evidence, not installation or benchmark evidence.
