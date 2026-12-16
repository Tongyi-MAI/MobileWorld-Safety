#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

: "${JAVA_HOME:?Set JAVA_HOME to a JDK 17+ installation}"
: "${ANDROID_SDK_ROOT:=${ANDROID_HOME:?Set ANDROID_SDK_ROOT or ANDROID_HOME}}"
export ANDROID_SDK_ROOT
export ANDROID_HOME="${ANDROID_HOME:-$ANDROID_SDK_ROOT}"

exec "$SCRIPT_DIR/gradlew" -p "$SCRIPT_DIR" --no-daemon "$@"
