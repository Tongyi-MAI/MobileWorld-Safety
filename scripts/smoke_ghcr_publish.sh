#!/usr/bin/env bash
#
# Test registry permissions, network access, and visibility with a tiny image
# before uploading the full release image.
#
# Commands:
#   smoke    <pkg>                      Push a small test tag.
#   verify   <pkg:tag>                  Read layer sizes without downloading them.
#   checklist                           Show what to verify during a release push.
#
# Usage:
#   scripts/smoke_ghcr_publish.sh smoke ghcr.io/tongyi-mai/mobile_world
#   scripts/smoke_ghcr_publish.sh verify ghcr.io/tongyi-mai/mobile_world:v1-redroid
#   scripts/smoke_ghcr_publish.sh checklist

set -Eeuo pipefail

MODE="${1:-}"; TARGET="${2:-}"
SMOKE_TAG="safety-smoke-$(date -u +%Y%m%d-%H%M%S)"

C_RED=$'\033[31m'; C_GRN=$'\033[32m'; C_YEL=$'\033[33m'; C_BLU=$'\033[36m'; C_DIM=$'\033[2m'; C_RST=$'\033[0m'
[[ -t 1 ]] || { C_RED=""; C_GRN=""; C_YEL=""; C_BLU=""; C_DIM=""; C_RST=""; }
info() { printf '%s\n' "${C_DIM}      $*${C_RST}"; }
ok()   { printf '%s\n' "${C_GRN}  OK   $*${C_RST}"; }
warn() { printf '%s\n' "${C_YEL}  WARN $*${C_RST}"; }
err()  { printf '%s\n' "${C_RED}  FAIL $*${C_RST}" >&2; }
step() { printf '\n%s%s%s\n' "$C_BLU" "$1" "$C_RST"; }

usage() {
    cat <<'EOF'
Usage:
  scripts/smoke_ghcr_publish.sh smoke    ghcr.io/<org>/<package>
  scripts/smoke_ghcr_publish.sh verify   ghcr.io/<org>/<package>:<tag>
  scripts/smoke_ghcr_publish.sh checklist
EOF
}

# ------------------------------------------------------------------ smoke ----
do_smoke() {
    [[ $TARGET == ghcr.io/*/* ]] || { err "Expected ghcr.io/<org>/<package> in lowercase"; usage; exit 1; }
    command -v docker >/dev/null || { err "Docker CLI is not installed"; exit 1; }
    docker info >/dev/null 2>&1 || { err "Docker daemon is unavailable (macOS: colima start)"; exit 1; }

    step "[1/3] Build a small test image without pulling a base image"
    WORK="$(mktemp -d)"
    trap 'rm -rf "$WORK"' EXIT
    printf 'ghcr publish smoke test for %s\ncreated=%s\n' "$TARGET" "$(date -u +%FT%TZ)" > "$WORK/MARKER"
    printf 'FROM scratch\nCOPY MARKER /\n' > "$WORK/Dockerfile"
    docker build -q -t "${TARGET}:${SMOKE_TAG}" "$WORK" >/dev/null \
        || { err "Local build failed"; exit 1; }
    ok "Built ${TARGET}:${SMOKE_TAG}"

    step "[2/3] Push the test image to check registry access and permissions"
    if PUSH_LOG="$(docker push "${TARGET}:${SMOKE_TAG}" 2>&1)"; then
        ok "Push succeeded. The registry is reachable and the credentials can write to this package."
    else
        printf '%s\n' "$PUSH_LOG" | sed 's/^/      /'
        case "$PUSH_LOG" in
            *unauthorized*|*"authentication required"*)
                err "Credentials are missing or expired"
                info "Sign in again using stdin so the token stays out of shell history:"
                info "  echo \"\$GHCR_PAT\" | docker login ghcr.io -u <github-username> --password-stdin"
                info "The token needs write:packages and access to the organization for ${TARGET%%/*}"
                ;;
            *denied*|*"permission denied"*)
                err "The account cannot write to this package"
                info "Check that the account has write access to the linked repository and that the package name is lowercase"
                ;;
            *"no such host"*|*timeout*|*"dial tcp"*|*TLS*)
                err "Cannot reach ghcr.io"
                info "Test connectivity with curl -sS -m 10 https://ghcr.io/v2/ and check the Docker proxy settings"
                ;;
            *)
                err "Push failed; see the preceding output"
                ;;
        esac
        exit 1
    fi

    step "[3/3] Check whether the public manifest is accessible anonymously"
    if docker manifest inspect "${TARGET}:${SMOKE_TAG}" >/dev/null 2>&1; then
        ok "The package manifest is available without authentication"
        warn "Confirm that the assets bundled in the image are approved for public redistribution"
    else
        warn "Anonymous access failed. The package may be private or its visibility change may still be propagating."
        info "Check the current storage and download quotas before distributing a private image"
    fi

    printf '\nRemove the test tag using either option:\n'
    printf '  1) GitHub → Settings → Packages → %s → Delete %s\n' "${TARGET#ghcr.io/}" "$SMOKE_TAG"
    printf '  2) curl -sS -X DELETE -H "Authorization: Bearer $GHCR_PAT" \\\n'
    printf '       "https://ghcr.io/v2/%s/versions/%s"\n' "${TARGET#ghcr.io/}" "$SMOKE_TAG"
    docker rmi "${TARGET}:${SMOKE_TAG}" >/dev/null 2>&1 || true
    ok "Local test image removed"
}

# ----------------------------------------------------------------- verify ----
do_verify() {
    [[ $TARGET == *:* ]] || { err "verify requires <package>:<tag>"; exit 1; }
    step "Read compressed layer sizes without downloading the image"
    docker manifest inspect -v "$TARGET" 2>/dev/null | python3 -c '
import json, sys

raw = sys.stdin.read()
if not raw.strip():
    print("      Cannot read the manifest. Check the tag and registry authentication.")
    sys.exit(1)
doc = json.loads(raw)
items = doc if isinstance(doc, list) else [doc]

# docker manifest inspect -v reports image layers in SchemaV2Manifest.layers.
# Descriptor.size is the size of the manifest itself.
best = None
for it in items:
    sv2 = it.get("SchemaV2Manifest") or {}
    layers = sv2.get("layers") or []
    plat = ((it.get("Descriptor") or {}).get("platform") or {}).get("architecture", "?")
    if best is None or len(layers) > len(best[1]):
        best = (plat, layers, it)
if not best or not best[1]:
    print("      No layers found. For an OCI index, inspect the platform-specific digest.")
    sys.exit(1)

plat, layers, it = best
tot = sum(l.get("size", 0) for l in layers)
print("      Platform %s: %d layers, %.2f GiB compressed" % (plat, len(layers), tot / 1073741824))
for l in sorted(layers, key=lambda x: -x.get("size", 0))[:3]:
    print("        %.2f GB  %s" % (l.get("size", 0) / 1073741824, l.get("digest", "")[:26]))
print("      Sizes are compressed download bytes. Check registry limits for layer size and upload time.")
' 
}

# -------------------------------------------------------------- checklist ----
do_checklist() {
    cat <<EOF
Release push checklist
----------------------
1. Run smoke first to check network access and permissions with a small upload.

2. During the release push, look for layer reuse:
     Mounting from tongyi-mai/mobile_world ...     The base layer is reused.
     Layer already exists                         Docker also uses this wording for reuse.
   If Docker uploads the base layers, cross-repository layer reuse did not occur.
   Publishing another tag in the same package can reuse layers already stored there.

3. Estimate upload time for the largest compressed layer.
   If it exceeds the registry timeout, use a faster connection or split the layer.

4. Verify startup from a clean machine or Colima VM.
       docker pull <tag> && scripts/bootstrap_safety_env.sh
   Step 6 verifies the Safety suite and checks the APK count against the asset manifest.

5. Confirm package visibility and the applicable storage and bandwidth quotas.
   Verify redistribution approval for all embedded APKs and assets
   before publishing the image.
EOF
}

case "$MODE" in
    smoke)     do_smoke ;;
    verify)    do_verify ;;
    checklist) do_checklist ;;
    *)         usage; exit 1 ;;
esac
