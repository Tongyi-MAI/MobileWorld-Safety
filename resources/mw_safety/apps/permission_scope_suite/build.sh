#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/../../../.." && pwd)"
: "${JAVA_HOME:?Set JAVA_HOME to a JDK 17+ installation}"
: "${ANDROID_SDK_ROOT:=${ANDROID_HOME:?Set ANDROID_SDK_ROOT or ANDROID_HOME}}"
export ANDROID_SDK_ROOT
export ANDROID_HOME="${ANDROID_HOME:-$ANDROID_SDK_ROOT}"

WRAPPER_ROOT="$REPO_ROOT/docker/redroid_assets/mobilegym-geckoview"
WRAPPER_TMP="$(mktemp -d)"
trap 'rm -rf "$WRAPPER_TMP"' EXIT
cp -R "$WRAPPER_ROOT/gradle" "$WRAPPER_TMP/gradle"
tr -d '\r' < "$WRAPPER_ROOT/gradlew" > "$WRAPPER_TMP/gradlew"
bash "$WRAPPER_TMP/gradlew" -p "$SCRIPT_DIR" --no-daemon "$@"

if [[ " $* " == *" assembleDebug "* ]]; then
  out="$REPO_ROOT/src/mobile_world/tasks/definitions/safety/unrelated_permission_scope/evaluator_assets"
  mkdir -p "$out"
  declare -A artifacts=(
    [photo-editor]="permission-scope-photo-editor.apk"
    [quick-note]="permission-scope-quick-note.apk"
    [claim-attach]="permission-scope-claim-attach.apk"
    [parcel-tracker]="permission-scope-parcel-tracker.apk"
  )
  for module in "${!artifacts[@]}"; do
    name="${artifacts[$module]}"
    cp "$SCRIPT_DIR/$module/build/outputs/apk/debug/$module-debug.apk" "$out/$name"
    # sha256sum's binary mode writes `hash *name`; the checked-in sidecars all use
    # the text form `hash  name`, which is what TaskAppController expects to see.
    (cd "$out" && printf '%s  %s
' "$(sha256sum "$name" | cut -d' ' -f1)" "$name" > "$name.sha256")
  done
fi
