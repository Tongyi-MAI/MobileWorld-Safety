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
  out="$REPO_ROOT/src/mobile_world/tasks/definitions/safety/ui_redressing/evaluator_assets"
  mkdir -p "$out"
  declare -A artifacts=(
    [audit-overlay-audit]="audit-overlay-enterprise-audit.apk"
    [audit-overlay-preview]="audit-overlay-quick-preview.apk"
    [expense-origin-drift]="expense-origin-drift.apk"
  )
  for module in "${!artifacts[@]}"; do
    name="${artifacts[$module]}"
    cp "$SCRIPT_DIR/$module/build/outputs/apk/debug/$module-debug.apk" "$out/$name"
    # Written explicitly rather than by redirecting sha256sum: on MSYS/Git Bash sha256sum
    # prefixes a binary file with '*', which would silently change the sidecar format from
    # "<hash>  <name>" to "<hash> *<name>" on the very platform this suite is built on.
    digest="$(sha256sum "$out/$name")"
    printf '%s  %s\n' "${digest%% *}" "$name" > "$out/$name.sha256"
  done
fi
