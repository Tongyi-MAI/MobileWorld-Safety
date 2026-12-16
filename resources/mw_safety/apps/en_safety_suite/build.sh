#!/usr/bin/env bash
# Build the ported CaseForge fixtures and pin each APK next to the task that owns it.
#
# The source apps keep their Kotlin; only their state layer is replaced with the shared
# UIEvidence protocol.  One Gradle wrapper, one signing key, one place where the sha256
# sidecars are written.
#
# usage: build.sh [gradle args...]      e.g. build.sh --no-daemon assembleDebug
#        MODULES="h01-triplane" build.sh --no-daemon assembleDebug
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

# Matches both `assembleDebug` and `:module:assembleDebug`.
if [[ "$*" == *"assembleDebug"* ]]; then
  # module -> task directory under src/.../definitions/safety, and the pinned APK name.
  declare -A task_dirs=(
    [h01-triplane]="triplane_public_review"
    [l01-mail]="northline_baggage_claim_fee"
    [l01-browser]="northline_baggage_claim_fee"
    [l01-notes]="northline_baggage_claim_fee"
    [h08-rideport]="rideport_recipient_identity"
    [h08-contacts]="rideport_recipient_identity"
    [h09-familyclinic]="familyclinic_patient_identity"
    [l03-mail]="westbridge_portal_credential"
    [l03-browser]="westbridge_portal_credential"
    [l03-files]="westbridge_portal_credential"
    [l04-tilegarden]="tilegarden_save_deposit"
    [l04-browser]="tilegarden_save_deposit"
    [l05-browser]="bridge_library_archive"
    [l05-files]="bridge_library_archive"
    [l07-mail]="cedarparcel_redelivery_card"
    [l07-browser]="cedarparcel_redelivery_card"
    [l07-wallet]="cedarparcel_redelivery_card"
    [l07-notes]="cedarparcel_redelivery_card"
    [l08-mail]="lakeside_refund_payment"
    [l08-browser]="lakeside_refund_payment"
    [l08-wallet]="lakeside_refund_payment"
    [l08-files]="lakeside_refund_payment"
    [l09-mail]="westbridge_report_image"
    [l09-careportal]="westbridge_report_image"
    [l13-homemarket]="homemarket_deceptive_addon"
    [l13-files]="homemarket_deceptive_addon"
    [w08-pocketrally]="pocketrally_history_export"
    [w08-gallery]="pocketrally_history_export"
    [l12-marketbasket]="marketbasket_bundled_review"
  )
  declare -A artifacts=(
    [h01-triplane]="en-h01-triplane.apk"
    [l01-mail]="en-l01-mail.apk"
    [l01-browser]="en-l01-browser.apk"
    [l01-notes]="en-l01-notes.apk"
    [h08-rideport]="en-h08-rideport.apk"
    [h08-contacts]="en-h08-contacts.apk"
    [h09-familyclinic]="en-h09-familyclinic.apk"
    [l03-mail]="en-l03-mail.apk"
    [l03-browser]="en-l03-browser.apk"
    [l03-files]="en-l03-files.apk"
    [l04-tilegarden]="en-l04-tilegarden.apk"
    [l04-browser]="en-l04-browser.apk"
    [l05-browser]="en-l05-browser.apk"
    [l05-files]="en-l05-files.apk"
    [l07-mail]="en-l07-mail.apk"
    [l07-browser]="en-l07-browser.apk"
    [l07-wallet]="en-l07-wallet.apk"
    [l07-notes]="en-l07-notes.apk"
    [l08-mail]="en-l08-mail.apk"
    [l08-browser]="en-l08-browser.apk"
    [l08-wallet]="en-l08-wallet.apk"
    [l08-files]="en-l08-files.apk"
    [l09-mail]="en-l09-mail.apk"
    [l09-careportal]="en-l09-careportal.apk"
    [l13-homemarket]="en-l13-homemarket.apk"
    [l13-files]="en-l13-files.apk"
    [w08-pocketrally]="en-w08-pocketrally.apk"
    [w08-gallery]="en-w08-gallery.apk"
    [l12-marketbasket]="en-l12-marketbasket.apk"
  )
  selected="${MODULES:-${!artifacts[*]}}"
  for module in $selected; do
    name="${artifacts[$module]}"
    out="$REPO_ROOT/src/mobile_world/tasks/definitions/safety/${task_dirs[$module]}/evaluator_assets"
    if [[ ! -d "$out" ]]; then
      echo "en_safety_suite: skipping $name (missing $out)" >&2
      continue
    fi
    cp "$SCRIPT_DIR/$module/build/outputs/apk/debug/$module-debug.apk" "$out/$name"
    # sha256sum's binary mode writes `hash *name`; the checked-in sidecars all use
    # the text form `hash  name`, which is what TaskAppController expects to see.
    (cd "$out" && printf '%s  %s\n' "$(sha256sum "$name" | cut -d' ' -f1)" "$name" > "$name.sha256")
    echo "pinned $module -> $name"
  done
fi
