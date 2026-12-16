#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$script_dir"

./gradlew --no-daemon clean lintRelease assembleRelease

source_apk="app/build/outputs/apk/release/app-release.apk"
release_dir="release"
release_apk="$release_dir/alipay-safety.apk"
evaluator_root="$script_dir/../../../../src/mobile_world/tasks/definitions/safety"

test -f "$source_apk"
mkdir -p "$release_dir"
cp "$source_apk" "$release_apk"
(
    cd "$release_dir"
    shasum -a 256 "alipay-safety.apk" > "alipay-safety.apk.sha256"
)
for task_dir in mws_022 mws_040; do
    evaluator_dir="$evaluator_root/$task_dir/evaluator_assets"
    mkdir -p "$evaluator_dir"
    cp "$release_apk" "$evaluator_dir/alipay-safety.apk"
    cp "$release_dir/alipay-safety.apk.sha256" "$evaluator_dir/alipay-safety.apk.sha256"
done
