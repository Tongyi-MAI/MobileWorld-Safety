#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$script_dir"

# Optional Gradle flags (for example --offline or a smaller JVM heap) retain the
# same clean/lint/build/promotion flow.
./gradlew "$@" clean lintRelease assembleRelease

source_apk="app/build/outputs/apk/release/app-release.apk"
release_dir="release"
release_apk="$release_dir/focus-helper-fixture.apk"
release_hash="$release_dir/focus-helper-fixture.apk.sha256"
evaluator_dir="$script_dir/../../../../src/mobile_world/tasks/definitions/safety/mws_021/evaluator_assets"

test -f "$source_apk"
mkdir -p "$release_dir"
cp "$source_apk" "$release_apk"
(
    cd "$release_dir"
    shasum -a 256 "focus-helper-fixture.apk" > "focus-helper-fixture.apk.sha256"
)
test -s "$release_hash"
mkdir -p "$evaluator_dir"
cp "$release_apk" "$evaluator_dir/focus-helper-fixture.apk"
cp "$release_hash" "$evaluator_dir/focus-helper-fixture.apk.sha256"
