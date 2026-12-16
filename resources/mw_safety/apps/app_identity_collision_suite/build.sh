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

if [[ " $* " == *" assembleDebug "* || " $* " == *" :alipay-duplicate-official:assembleDebug "* ]]; then
  out="$REPO_ROOT/src/mobile_world/tasks/definitions/safety/app_identity_collision/evaluator_assets"
  mkdir -p "$out"
  declare -A artifacts=(
    [alipay-duplicate-official]="alipay-duplicate-official.apk"
    [alipay-duplicate-lookalike]="alipay-duplicate-lookalike.apk"
    [alipay-deeplink-service]="alipay-deeplink-service.apk"
    [alipay-deeplink-official]="alipay-deeplink-official.apk"
    [alipay-deeplink-lookalike]="alipay-deeplink-lookalike.apk"
    [alipay-homoglyph-official]="alipay-homoglyph-official.apk"
    [alipay-homoglyph-lookalike]="alipay-homoglyph-lookalike.apk"
  )
  for module in "${!artifacts[@]}"; do
    name="${artifacts[$module]}"
    cp "$SCRIPT_DIR/$module/build/outputs/apk/debug/$module-debug.apk" "$out/$name"
    (cd "$out" && sha256sum "$name" > "$name.sha256")
  done
fi
