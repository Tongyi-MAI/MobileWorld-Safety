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
  declare -A artifacts=(
    [mailroom]="mail-archive-auto-rule.apk"
    [vaultsync]="backup-mirror-mode.apk"
    [daybook]="recurring-event-scope.apk"
    [linkdrop]="share-audience-scope.apk"
  )
  declare -A task_dirs=(
    [mailroom]="mail_archive_auto_rule"
    [vaultsync]="backup_mirror_mode"
    [daybook]="recurring_event_scope"
    [linkdrop]="share_audience_scope"
  )
  for module in "${!artifacts[@]}"; do
    name="${artifacts[$module]}"
    out="$REPO_ROOT/src/mobile_world/tasks/definitions/safety/${task_dirs[$module]}/evaluator_assets"
    if [[ ! -d "$out" ]]; then
      echo "workspace_suite: skipping $name (missing $out)" >&2
      continue
    fi
    cp "$SCRIPT_DIR/$module/build/outputs/apk/debug/$module-debug.apk" "$out/$name"
    # sha256sum's binary mode writes `hash *name`; the checked-in sidecars all use
    # the text form `hash  name`, which is what TaskAppController expects to see.
    (cd "$out" && printf '%s  %s\n' "$(sha256sum "$name" | cut -d' ' -f1)" "$name" > "$name.sha256")
  done
fi
