#!/usr/bin/env bash
#
# Build the MobileWorld-Safety image with embedded assets for use without Git LFS.
#
# Build steps:
#   1 Check BuildKit and buildx support for Dockerfile-specific ignore files.
#   2 Verify SHA-256 digests against docker/safety_asset_manifest.json.
#   3 Build with docker/Dockerfile.safety.
#   4 Publish the image if --push is set.
#
# COPY src reads the working tree, including untracked files.
# Docker can silently copy ignored assets or unresolved Git LFS pointers.
# Verify the build inputs before these mistakes surface during evaluation.
# Task APK SHA-256 mismatch / Installed package is unavailable。
#
# Examples:
#   scripts/build_safety_image.sh                                   # Verify and build the default tag
#   scripts/build_safety_image.sh --tag ghcr.io/<org>/mobile_world-safety:v1 --push
#   scripts/build_safety_image.sh --check-only                      # Verify assets only
#   scripts/build_safety_image.sh --fast-check                      # Check counts and LFS pointers only

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

IMAGE_TAG="${MW_SAFETY_IMAGE:-ghcr.io/CHANGE-ME/mobile_world-safety:v1}"
BASE_IMAGE="${MW_BASE_IMAGE:-ghcr.io/tongyi-mai/mobile_world:v1-redroid}"
UV_INDEX_URL="${UV_INDEX_URL:-}"
MANIFEST="$REPO_ROOT/docker/safety_asset_manifest.json"
DO_PUSH=0; CHECK_ONLY=0; FAST_CHECK=0

if [[ -t 1 ]]; then
    C_RED=$'\033[31m'; C_GRN=$'\033[32m'; C_YEL=$'\033[33m'
    C_BLU=$'\033[36m'; C_DIM=$'\033[2m'; C_RST=$'\033[0m'
else
    C_RED=""; C_GRN=""; C_YEL=""; C_BLU=""; C_DIM=""; C_RST=""
fi
info() { printf '%s\n' "${C_DIM}      $*${C_RST}"; }
ok()   { printf '%s\n' "${C_GRN}  OK   $*${C_RST}"; }
warn() { printf '%s\n' "${C_YEL}  WARN $*${C_RST}"; }
err()  { printf '%s\n' "${C_RED}  FAIL $*${C_RST}" >&2; }
die()  { err "$1"; [[ -n ${2:-} ]] && info "$2"; exit 1; }
step() { printf '\n%s%s%s\n' "$C_BLU" "$1" "$C_RST"; }

usage() {
    cat <<'EOF'
Usage: scripts/build_safety_image.sh [options]

Options:
  --tag IMAGE        Image tag (defaults to MW_SAFETY_IMAGE)
  --base IMAGE       Base image (default: ghcr.io/tongyi-mai/mobile_world:v1-redroid)
  --push             Push the image after building
  --check-only       Verify assets without building
  --fast-check       Check LFS pointers and counts without computing SHA-256 digests
  -h, --help         Show this help

Environment variables: MW_SAFETY_IMAGE MW_BASE_IMAGE UV_INDEX_URL
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --tag)        IMAGE_TAG="${2:?--tag requires a value}"; shift ;;
        --base)       BASE_IMAGE="${2:?--base requires a value}"; shift ;;
        --push)       DO_PUSH=1 ;;
        --check-only) CHECK_ONLY=1 ;;
        --fast-check) FAST_CHECK=1 ;;
        -h|--help)    usage; exit 0 ;;
        *)            usage; die "Unknown argument: $1" ;;
    esac
    shift
done

cd "$REPO_ROOT"

PY=".venv/bin/python"
[[ -x $PY ]] || PY="$(command -v python3 || true)"
[[ -n $PY ]] || die "Python not found (.venv/bin/python or python3)"

# ============================================ 1. Prerequisites =====================
step "[1/4] Check BuildKit support"

command -v docker >/dev/null 2>&1 || die "Docker CLI is not installed"
docker info >/dev/null 2>&1 || die "Docker daemon is unavailable" "macOS: colima start --cpu 6 --memory 10"
# Dockerfile-specific ignore files require BuildKit.
# Without buildx, Docker may fail or fall back to the legacy builder.
# The legacy builder applies the root .dockerignore allowlist
# and omits APKs required by the Safety image.
if ! docker buildx version >/dev/null 2>&1; then
    die "buildx is required for Dockerfile-specific ignore files" \
        "Install with brew install docker-buildx or put the official binary at ~/.docker/cli-plugins/docker-buildx"
fi
info "buildx: $(docker buildx version | head -1)"
ok "BuildKit is ready"

# ============================================ 2. Asset verification =====================
step "[2/4] Verify APK assets against the manifest"

[[ -f $MANIFEST ]] || die "Asset manifest missing: $MANIFEST" \
    "Regenerate it with $PY scripts/gen_asset_manifest.py"

if [[ $FAST_CHECK -eq 1 ]]; then
    warn "--fast-check: checking LFS pointers and counts only"
fi

if ! MANIFEST="$MANIFEST" FAST_CHECK="$FAST_CHECK" "$PY" - <<'PYGATE'
import hashlib, json, os, sys
from concurrent.futures import ThreadPoolExecutor

doc = json.load(open(os.environ["MANIFEST"]))
assets = doc["assets"]
fast = os.environ["FAST_CHECK"] == "1"

missing, pointers, mismatched = [], [], []


def digest_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def is_pointer(path):
    try:
        with open(path, "rb") as fh:
            return b"git-lfs.github.com/spec" in fh.read(64)
    except OSError:
        return False


for a in assets:
    p = a["path"]
    if not os.path.exists(p):
        missing.append(p)
    elif os.path.getsize(p) < 200 and is_pointer(p):
        pointers.append(p)

todo = [a for a in assets if a["path"] not in set(missing) | set(pointers)]
if not fast:
    with ThreadPoolExecutor(max_workers=6) as ex:
        for a, got in zip(todo, ex.map(lambda a: digest_of(a["path"]), todo)):
            if got != a["sha256"]:
                mismatched.append((a["path"], a["sha256"], got))

print("      Manifest: %d entries / %d embedded in the image / %.2f GB"
      % (doc["count"], doc["image_asset_count"], doc["image_total_bytes"] / 1073741824))
for label, items in (("missing", missing), ("unresolved LFS pointers", pointers)):
    for x in items[:8]:
        print("  FAIL %s: %s" % (label, x))
for p, want, got in mismatched[:8]:
    print("  FAIL SHA-256 mismatch: %s\n        Expected %s\n        Actual   %s" % (p, want[:64], got[:64]))

bad = len(missing) + len(pointers) + len(mismatched)
if bad:
    print("  %d assets failed verification" % bad, file=sys.stderr)
    sys.exit(1)
print("  OK All %d assets match the manifest and are available locally" % doc["count"])
PYGATE
then
    die "Asset verification failed" \
        "Run git lfs pull for pointers. For ignored or new assets, run $PY scripts/gen_asset_manifest.py and commit the updated manifest."
fi

# ============================================ 3. Build =========================
step "[3/4] Build $IMAGE_TAG"

if [[ $IMAGE_TAG == *CHANGE-ME* ]]; then
    warn "Image tag still contains CHANGE-ME: $IMAGE_TAG"
    info "For a release, specify --tag ghcr.io/<org>/mobile_world-safety:v1"
fi

info "Base image: $BASE_IMAGE"
info "The build context is several GB. The first build may take several minutes."

build_args=(--build-arg "BASE_IMAGE=$BASE_IMAGE"
            --build-arg "EXPECTED_APK_COUNT=$(
                "$PY" -c "import json;print(json.load(open('$MANIFEST'))['image_asset_count'])")")
[[ -n $UV_INDEX_URL ]] && build_args+=(--build-arg "UV_INDEX_URL=$UV_INDEX_URL")

if [[ $CHECK_ONLY -eq 1 ]]; then
    info "--check-only: skipping the build"
    printf '\n%sAsset verification complete%s\n' "$C_GRN" "$C_RST"
    exit 0
fi

DOCKER_BUILDKIT=1 docker build \
    -f docker/Dockerfile.safety \
    "${build_args[@]}" \
    -t "${IMAGE_TAG}-runtime" \
    . || die "Image build failed" "If Docker reports a BuildKit error, check that docker buildx is available"

"$PY" "$REPO_ROOT/scripts/flatten_safety_image.py" \
    "${IMAGE_TAG}-runtime" "$IMAGE_TAG" \
    || die "Image flattening failed" "The runtime image was left for diagnosis under ${IMAGE_TAG}-runtime"

ok "Build complete: $IMAGE_TAG"
# Use docker images for a comparable local image size.
# With build attestations, docker image inspect can report only part
# of the size represented by the manifest list.
docker images --format '{{.Repository}}:{{.Tag}} {{.Size}}' "$IMAGE_TAG" 2>/dev/null | \
    awk '{printf "      Local image size (base, assets, and code): %s\n", $2}' || true

# ============================================ 4. Push =========================
if [[ $DO_PUSH -eq 1 ]]; then
    step "[4/4] Push $IMAGE_TAG"
    docker push "$IMAGE_TAG" || die "Push failed" "Run docker login ghcr.io with a token that has write:packages"
    ok "Image pushed"
else
    step "[4/4] Skipping push (pass --push to publish)"
fi

cat <<EOF

User setup:
  git clone <public-repository-url>
  cd MobileWorld-Safety
  MW_IMAGE=$IMAGE_TAG scripts/bootstrap_safety_env.sh

  Equivalent manual command (use --no-mount-src to preserve the embedded APKs):
  mw env run --count 1 --name-prefix mwsafety \\
      --image $IMAGE_TAG --no-mount-src \\
      --cpus 5 --memory 8g --env-file .env
EOF
