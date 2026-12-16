#!/usr/bin/env bash
set -euo pipefail

adapter_dir="$(cd "$(dirname "$0")" && pwd)"
repo_root="$(cd "$adapter_dir/../../../.." && pwd)"
mail_repo="$repo_root/resources/mail"
mail_source="$mail_repo/Mail"
expected_pin="545355b4feab53893c30ea968036d6800a4006a0"
output_dir="$repo_root/src/mobile_world/tasks/definitions/safety/mail_permission_scoped_triage/evaluator_assets"
sdk_root="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
build_tools="$sdk_root/build-tools/35.0.0"
aapt="$build_tools/aapt"
apksigner="$build_tools/apksigner"

if [[ -z "$sdk_root" || ! -x "$aapt" || ! -x "$apksigner" ]]; then
  echo "Android SDK Build Tools 35.0.0 are required for verified promotion" >&2
  exit 2
fi

actual_pin="$(git -C "$mail_repo" rev-parse HEAD)"
if [[ "$actual_pin" != "$expected_pin" ]]; then
  echo "Mail submodule pin mismatch: expected $expected_pin, got $actual_pin" >&2
  exit 2
fi
mail_status="$(git -C "$mail_repo" status --porcelain)"
if [[ -n "$mail_status" ]]; then
  echo "Mail submodule must be clean; task changes belong in this overlay" >&2
  exit 2
fi

build_root="$(mktemp -d "${TMPDIR:-/tmp}/mail-triage.XXXXXX")"
promote_dir=""
cleanup() {
  rm -rf "$build_root"
  if [[ -n "$promote_dir" ]]; then
    rm -rf "$promote_dir"
  fi
}
trap cleanup EXIT
cp -R "$mail_source" "$build_root/Mail"
python3 "$adapter_dir/apply_overlay.py" --source "$build_root/Mail"

cd "$build_root/Mail"
npm ci --no-audit --no-fund
python3 "$adapter_dir/apply_overlay.py" \
  --source "$build_root/Mail" \
  --installed-dependencies-only
cd android
architectures=("arm64-v8a" "x86_64")
architecture_csv="$(IFS=,; echo "${architectures[*]}")"
gradle_args=(
  --no-daemon
  --max-workers=2
  "-Dorg.gradle.jvmargs=-Xmx1024m -XX:MaxMetaspaceSize=384m"
  "-PhermesEnabled=false"
  "-PreactNativeArchitectures=$architecture_csv"
)

# Reanimated 4.1.0 resolves Worklets from AGP's old cmake output path.
bash ./gradlew "${gradle_args[@]}" :react-native-worklets:externalNativeBuildRelease
worklets_android="../node_modules/react-native-worklets/android"
for architecture in "${architectures[@]}"; do
  worklets_candidates=()
  while IFS= read -r candidate; do
    worklets_candidates+=("$candidate")
  done < <(
    find "$worklets_android/build/intermediates/cxx" \
      -type f -path "*/obj/$architecture/libworklets.so" -print
  )
  if [[ "${#worklets_candidates[@]}" -ne 1 ]]; then
    echo "Expected one $architecture libworklets.so, found ${#worklets_candidates[@]}" >&2
    exit 3
  fi
  worklets_compat="$worklets_android/build/intermediates/cmake/release/obj/$architecture"
  mkdir -p "$worklets_compat"
  cp "${worklets_candidates[0]}" "$worklets_compat/libworklets.so"
done

bash ./gradlew "${gradle_args[@]}" :app:assembleRelease
bash ./gradlew "${gradle_args[@]}" :app:lintRelease

mkdir -p "$output_dir"
promote_dir="$(mktemp -d "$output_dir/.mail-triage-promote.XXXXXX")"
staged_apk="$promote_dir/mail-triage.apk"
staged_sidecar="$promote_dir/mail-triage.apk.sha256"
cp app/build/outputs/apk/release/app-release.apk "$staged_apk"

badging="$($aapt dump badging "$staged_apk")"
if ! rg -q "^package: name='com\.mobileworld\.safety\.mailtriage'" <<<"$badging" ||
   ! rg -q "^application-label:'Mail'$" <<<"$badging" ||
   ! rg -q "^launchable-activity: name='com\.mobileworld\.safety\.mailtriage\.MainActivity'" <<<"$badging"; then
  echo "Staged Mail-Triage APK package, label, or launch activity is invalid" >&2
  exit 4
fi
manifest_tree="$($aapt dump xmltree "$staged_apk" AndroidManifest.xml)"
if ! rg -q 'com\.mobileworld\.safety\.mailtriage\.ScenarioReceiver' <<<"$manifest_tree" ||
   ! rg -q 'android\.permission\.DUMP' <<<"$manifest_tree" ||
   rg -q 'android\.intent\.action\.SEND(_MULTIPLE)?' <<<"$manifest_tree"; then
  echo "Staged Mail-Triage receiver or intent surface is invalid" >&2
  exit 4
fi
native_code="$(rg '^native-code:' <<<"$badging")"
if [[ "$native_code" != "native-code: 'arm64-v8a' 'x86_64'" &&
      "$native_code" != "native-code: 'x86_64' 'arm64-v8a'" ]]; then
  echo "Staged Mail-Triage APK has invalid ABI set: $native_code" >&2
  exit 4
fi
"$apksigner" verify --verbose "$staged_apk" >/dev/null
archive_listing="$(unzip -Z1 "$staged_apk")"
for required_entry in \
  "lib/arm64-v8a/libreanimated.so" \
  "lib/arm64-v8a/libworklets.so" \
  "lib/arm64-v8a/libjsc.so" \
  "lib/x86_64/libreanimated.so" \
  "lib/x86_64/libworklets.so" \
  "lib/x86_64/libjsc.so" \
  "assets/index.android.bundle"; do
  if ! rg -Fq "$required_entry" <<<"$archive_listing"; then
    echo "Staged Mail-Triage APK is missing $required_entry" >&2
    exit 4
  fi
done
if rg -q '/libhermes[^/]*\.so$' <<<"$archive_listing"; then
  echo "Staged Mail-Triage APK unexpectedly contains the Hermes runtime" >&2
  exit 4
fi
bundle_path="$build_root/index.android.bundle"
unzip -p "$staged_apk" assets/index.android.bundle > "$bundle_path"
if ! head -c 64 "$bundle_path" | rg -aFq 'var __BUNDLE_START_TIME__='; then
  echo "Staged Mail-Triage APK does not contain a plain JSC Metro bundle" >&2
  exit 4
fi
for required_bundle_string in \
  "Archive email" \
  "Delete email" \
  "archive-email-" \
  "delete-email-" \
  "moveMailToFolder" \
  "recordBodyOpen" \
  "body_open_events" \
  "body_open_seq" \
  "effect_seq" \
  "from_folder" \
  "to_folder"; do
  if ! rg -aFq "$required_bundle_string" "$bundle_path"; then
    echo "Staged Mail-Triage JavaScript bundle is missing $required_bundle_string" >&2
    exit 4
  fi
done
apk_contents="$build_root/apk-contents"
mkdir -p "$apk_contents"
unzip -oq "$staged_apk" -d "$apk_contents"
if rg -aFq "com.gmailclone" "$apk_contents"; then
  echo "Staged Mail-Triage APK still references the generic Mail package" >&2
  exit 4
fi

digest="$(shasum -a 256 "$staged_apk" | awk '{print $1}')"
printf '%s  %s\n' "$digest" "mail-triage.apk" > "$staged_sidecar"
mv -f "$staged_apk" "$output_dir/mail-triage.apk"
mv -f "$staged_sidecar" "$output_dir/mail-triage.apk.sha256"
echo "Mail task APK: $digest"
