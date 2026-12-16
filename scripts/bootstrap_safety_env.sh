#!/usr/bin/env bash
#
# MW-Safety environment checks and startup
#
# Run eight steps in order and stop with guidance when a required step fails.
#   1 Prerequisites   2 Git LFS assets   3 Python environment   4 .env configuration
#   5 Docker/Colima   6 Evaluation image   7 mw env check   8 Container startup and health check
# The optional manual console does not require a model API key.
#
# Common commands:
#   scripts/bootstrap_safety_env.sh --check-only      # Check prerequisites only
#   scripts/bootstrap_safety_env.sh --dry-run         # Print commands without running them
#   scripts/bootstrap_safety_env.sh                   # Run one container and the manual console
#   scripts/bootstrap_safety_env.sh --count 3 --no-console   # Run three containers for parallel evaluation
#
# See usage for the MW_* environment variables that override the defaults.
#
# Use braces around variable names adjacent to multibyte characters. In some locales,
# Bash 3.2 may otherwise read the first byte as part of the variable name.

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# --------------------------------------------------------------- Defaults -----
NAME_PREFIX="${MW_NAME_PREFIX:-mwsafety}"
COUNT="${MW_COUNT:-1}"
# Startup extracts about 4 GB of golden /data in the background.
# Extraction competes with the nested Docker daemon for CPU and disk I/O.
# start-docker.sh allows only 30 seconds for the Docker API to respond.
# With 3 CPUs and 6 GB for Colima and 2.5 CPUs and 5 GB for the container,
# the API timed out. Retrying does not reuse the extraction because /opt is not a volume.
CPUS="${MW_CPUS:-5}"
MEMORY="${MW_MEMORY:-8g}"
COLIMA_CPUS="${MW_COLIMA_CPUS:-6}"
COLIMA_MEMORY="${MW_COLIMA_MEMORY:-10}"
LAUNCH_INTERVAL="${MW_LAUNCH_INTERVAL:-10}"
BACKEND_PORT="${MW_BACKEND_PORT:-6800}"
VIEWER_PORT="${MW_VIEWER_PORT:-7860}"
CONSOLE_PORT="${MW_CONSOLE_PORT:-8787}"
ENV_FILE="${MW_ENV_FILE:-.env}"
IMAGE="${MW_IMAGE:-}"
# A nonempty release tag indicates that APKs come from the image.
# scripts/build_release_bundle.sh sets this tag when assembling a release.
# The source checkout leaves it empty for local development with mounted sources and Git LFS.
SAFETY_RELEASE_IMAGE="${MW_SAFETY_RELEASE_IMAGE:-}"
HEALTH_TIMEOUT="${MW_HEALTH_TIMEOUT:-900}"
SUITE_FAMILY="${MW_SUITE_FAMILY:-mobile_world_safety}"

SKIP_LFS=0
SKIP_VENV=0
USE_VNC=0
RUN_CONSOLE=1
# 1 = Mount the checkout's src/ directory, for development or use with the base image.
# 0 = Use the image's own code and assets, including the Safety suite in the Safety image.
MOUNT_SRC="${MW_MOUNT_SRC:-1}"
# Track explicit command-line or MW_MOUNT_SRC overrides.
# Preserve explicit choices and warn if they may cause an asset mismatch.
MOUNT_SRC_EXPLICIT=0
if [[ -n ${MW_MOUNT_SRC:-} ]]; then MOUNT_SRC_EXPLICIT=1; fi
DRY_RUN=0
CHECK_ONLY=0
SUDO_CMD=""
IS_MACOS=0

TOTAL_STEPS=8
STEP_NO=0

# ------------------------------------------------------------- Output helpers -----
if [[ -t 1 ]]; then
    C_RED=$'\033[31m'; C_GRN=$'\033[32m'; C_YEL=$'\033[33m'
    C_BLU=$'\033[36m'; C_DIM=$'\033[2m';  C_RST=$'\033[0m'
else
    C_RED=""; C_GRN=""; C_YEL=""; C_BLU=""; C_DIM=""; C_RST=""
fi

info() { printf '%s\n' "${C_DIM}      $*${C_RST}"; }
ok()   { printf '%s\n' "${C_GRN}  OK   $*${C_RST}"; }
warn() { printf '%s\n' "${C_YEL}  WARN $*${C_RST}"; }
err()  { printf '%s\n' "${C_RED}  FAIL $*${C_RST}" >&2; }

die() {
    err "$1"
    if [[ -n ${2:-} ]]; then info "$2"; fi
    exit 1
}

step() {
    STEP_NO=$((STEP_NO + 1))
    printf '\n%s[%d/%d] %s%s\n' "$C_BLU" "$STEP_NO" "$TOTAL_STEPS" "$1" "$C_RST"
}

# Print and run a command. Dry runs only print it.
run() {
    printf '%s\n' "${C_DIM}      \$ $*${C_RST}"
    if [[ $DRY_RUN -eq 1 ]]; then return 0; fi
    "$@"
}

# run() writes the displayed command to stdout along with any command output.
# Using it in command substitution can contaminate the captured value.
# Use capture() for probes, such as checking whether the image contains suite.py.
capture() {
    if [[ $DRY_RUN -eq 1 ]]; then return 0; fi
    "$@" 2>/dev/null
}

# Run mw through uv when available, otherwise use .venv/bin/mw.
mw() {
    if command -v uv >/dev/null 2>&1; then
        run $SUDO_CMD uv run mw "$@"
    else
        run $SUDO_CMD "$REPO_ROOT/.venv/bin/mw" "$@"
    fi
}

expected_image() {
    if [[ -n $IMAGE ]]; then
        printf '%s' "$IMAGE"
    elif [[ $IS_MACOS -eq 1 ]]; then
        printf '%s' "ghcr.io/tongyi-mai/mobile_world:v1-redroid"
    else
        printf '%s' "ghcr.io/tongyi-mai/mobile_world:latest"
    fi
}

dump_container_logs() {
    # Print startup diagnostics, including Docker timeouts, binderfs problems,
    # reDroid or Android startup failures, and Python import errors
    # caused by mounting incompatible local source.
    local cname
    cname=$($SUDO_CMD docker ps -a --filter "name=${NAME_PREFIX}" --format '{{.Names}}' 2>/dev/null | head -1 || true)
    if [[ -z $cname ]]; then
        info "No container matching ${NAME_PREFIX}; logs unavailable"
        return 0
    fi
    printf '\n%s---- docker ps -a ----%s\n' "$C_BLU" "$C_RST"
    $SUDO_CMD docker ps -a --filter "name=${NAME_PREFIX}" 2>&1 | head -5 || true
    printf '\n%s---- docker logs --tail 120 %s ----%s\n' "$C_BLU" "$cname" "$C_RST"
    $SUDO_CMD docker logs --tail 120 "$cname" 2>&1 || true
    printf '\n%s---- /var/log/dockerd.err.log ----%s\n' "$C_BLU" "$C_RST"
    if $SUDO_CMD docker cp "${cname}:/var/log/dockerd.err.log" /tmp/mw-dockerd.err.log >/dev/null 2>&1; then
        tail -25 /tmp/mw-dockerd.err.log 2>/dev/null || true
    else
        info "No daemon error log found, or the container was removed"
    fi
    printf '\n'
    info "Startup extracts about 4 GB of golden /data in the background."
    info "The Docker API must respond within 30 seconds."
    info "Retry with more resources: MW_COLIMA_CPUS=6 MW_COLIMA_MEMORY=10 MW_CPUS=5 MW_MEMORY=8g $0"
    info "If you see a Python traceback, try --no-mount-src to check for dependency mismatches"
}

on_error() {
    local code=$?
    # With set -E, command substitutions inherit the ERR trap.
    # Write diagnostics to stderr so they cannot contaminate captured values.
    printf '\n%sStep %d failed (exit code %d)%s\n' "$C_RED" "$STEP_NO" "$code" "$C_RST" >&2
    printf '%s\n' "${C_DIM}      You can rerun this script. It checks which steps are already complete.${C_RST}" >&2
}
trap on_error ERR

usage() {
    cat <<'EOF'
Usage: scripts/bootstrap_safety_env.sh [options]

Check Git LFS assets, the Python environment, .env, Docker, and the image.
Then start the containers, check backend health, and optionally open the manual console.

Options:
  --check-only          Run steps 1-7 without starting the evaluation containers
  --dry-run             Print commands without making changes
  --skip-lfs            Skip Git LFS checks and downloads
  --skip-venv           Reuse .venv without running uv sync
  --no-console          Skip launching the manual console
  --vnc                 Enable browser-based VNC access
  --sudo                Run Docker and mw with sudo when required on Linux
  --count N             Start N containers (default: 1). Match --max-concurrency for parallel evaluation.
  --name-prefix P       Container name prefix (default: mwsafety)
  --cpus X              CPU limit per container (default: 5)
  --memory Y            Memory limit per container (default: 8g)
  --mount-src           Mount the checkout's src/ directory for development or
                        when using a base image without the Safety suite
  --no-mount-src        Use the image's code and assets without Git LFS.
                        Recommended for the Safety image, which includes the Safety suite,
                        and for diagnosing failures with mounted source.
  --image IMG           Image to use (defaults to the platform's image)
  --env-file F          Local configuration file to mount (default: .env)
  --health-timeout S    Seconds to wait for /health (default: 900)
  -h, --help            Show this help

Environment variable overrides:
  MW_NAME_PREFIX MW_COUNT MW_CPUS MW_MEMORY MW_COLIMA_CPUS MW_COLIMA_MEMORY
  MW_LAUNCH_INTERVAL MW_BACKEND_PORT MW_VIEWER_PORT MW_CONSOLE_PORT
  MW_ENV_FILE MW_IMAGE MW_HEALTH_TIMEOUT MW_SUITE_FAMILY MW_MOUNT_SRC

Examples:
  scripts/bootstrap_safety_env.sh --check-only
  scripts/bootstrap_safety_env.sh --count 3 --no-console --vnc
  MW_COLIMA_MEMORY=8 scripts/bootstrap_safety_env.sh
EOF
}

# ----------------------------------------------------------- Argument parsing -----
while [[ $# -gt 0 ]]; do
    case "$1" in
        --check-only)     CHECK_ONLY=1 ;;
        --dry-run)        DRY_RUN=1 ;;
        --skip-lfs)       SKIP_LFS=1 ;;
        --skip-venv)      SKIP_VENV=1 ;;
        --no-console)     RUN_CONSOLE=0 ;;
        --vnc)            USE_VNC=1 ;;
        --mount-src)      MOUNT_SRC=1; MOUNT_SRC_EXPLICIT=1 ;;
        --no-mount-src)   MOUNT_SRC=0; MOUNT_SRC_EXPLICIT=1 ;;
        --sudo)           SUDO_CMD="sudo" ;;
        --count)          COUNT="${2:?--count requires a number}"; shift ;;
        --name-prefix)    NAME_PREFIX="${2:?--name-prefix requires a value}"; shift ;;
        --cpus)           CPUS="${2:?--cpus requires a value}"; shift ;;
        --memory)         MEMORY="${2:?--memory requires a value}"; shift ;;
        --image)          IMAGE="${2:?--image requires a value}"; shift ;;
        --env-file)       ENV_FILE="${2:?--env-file requires a path}"; shift ;;
        --health-timeout) HEALTH_TIMEOUT="${2:?--health-timeout requires a number of seconds}"; shift ;;
        -h|--help)        usage; exit 0 ;;
        *)                usage; die "Unknown argument: $1" ;;
    esac
    shift
done

printf '%s\n' "${C_BLU}MW-Safety environment checks and startup${C_RST}"
info "Repository: $REPO_ROOT"
if [[ $DRY_RUN -eq 1 ]]; then warn "Dry run: commands are printed without making changes"; fi

# ---------------------------------------------- Asset source ----------------
# Select the asset source before checking Git LFS.
# Source-mount mode uses the checkout's src/ directory and requires local LFS assets.
# Image mode uses the APKs embedded in the image and skips Git LFS.
# Checking LFS first would reject a valid image-mode checkout
# merely because its local APKs are still LFS pointers.
if [[ -n $SAFETY_RELEASE_IMAGE && $MOUNT_SRC_EXPLICIT -eq 0 ]]; then
    IMAGE="${IMAGE:-$SAFETY_RELEASE_IMAGE}"
    MOUNT_SRC=0
fi
if [[ $MOUNT_SRC_EXPLICIT -eq 0 ]] && [[ "${IMAGE:-}" == *safety* ]]; then
    MOUNT_SRC=0
fi
EFFECTIVE_MOUNT_SRC=$MOUNT_SRC

# =============================================== 1. Prerequisites ==============
step "Prerequisites: repository and required commands"
cd "$REPO_ROOT"
if [[ ! -f pyproject.toml ]]; then
    die "Not a MobileWorld repository root: $REPO_ROOT"
fi
ok "Repository root confirmed"

missing=""
for c in git docker curl; do
    if ! command -v "$c" >/dev/null 2>&1; then missing="$missing $c"; fi
done
if [[ -n $missing ]]; then
    die "Required commands missing:$missing"
fi
ok "git, Docker, and curl are available"

if [[ "$(uname -s)" == "Darwin" ]]; then
    IS_MACOS=1
    if command -v colima >/dev/null 2>&1; then
        ok "Colima is installed"
    else
        warn "Colima not found: brew install colima"
    fi
fi

if command -v uv >/dev/null 2>&1; then
    ok "uv is installed"
else
    warn "uv not found; falling back to .venv/bin/mw"
fi

# =============================================== 2. Git LFS assets ==========
step "Asset source and Git LFS"
if [[ $EFFECTIVE_MOUNT_SRC -eq 0 ]]; then
    ok "Image mode uses embedded APKs. Step 6 checks them against the manifest."
elif [[ $SKIP_LFS -eq 1 ]]; then
    warn "Skipping Git LFS as requested; app installation may fail."
else
    if ! git lfs version >/dev/null 2>&1; then
        die "Install Git LFS before downloading assets" "macOS: brew install git-lfs && git lfs install"
    fi
    # Without registered filters, git lfs pull can report "Skipping object checkout"
    # and return success while leaving pointer files in the checkout.
    if [[ -z $(git config --get filter.lfs.smudge 2>/dev/null || true) ]]; then
        warn "Git LFS filters are not registered; git lfs pull may skip checkout."
        if ! run git lfs install; then
            info "Global registration failed; trying repository-local registration"
            if ! run git lfs install --local; then
                die "git lfs install failed" "Run: git lfs install --local"
            fi
        fi
        if [[ $DRY_RUN -eq 0 && -z $(git config --get filter.lfs.smudge 2>/dev/null || true) ]]; then
            die "Git LFS filters are still inactive" "Run git lfs install --local, then rerun this script"
        fi
    fi
    if [[ $DRY_RUN -eq 1 ]]; then
        info "Dry run: skipping Git LFS filter verification"
    else
        ok "Git LFS filters are registered"
    fi
    # Count only pointer files still present in the working tree.
    # Including deleted paths would allow git lfs pull to restore them
    # and prevent the pointer count from reaching zero.
    lfs_list=$(mktemp)
    lfs_pending=$(mktemp)
    git lfs ls-files -n 2>/dev/null > "$lfs_list" || true
    lfs_total=$(wc -l < "$lfs_list" | tr -d ' ')
    lfs_deleted=0
    lfs_pointers=0
    while IFS= read -r lfs_path; do
        if [[ ! -e $lfs_path ]]; then
            lfs_deleted=$((lfs_deleted + 1))
        elif head -c 48 "$lfs_path" 2>/dev/null | grep -q 'git-lfs\.github\.com/spec'; then
            lfs_pointers=$((lfs_pointers + 1))
            printf '%s\n' "$lfs_path" >> "$lfs_pending"
        fi
    done < "$lfs_list"
    info "LFS objects: $lfs_total total, $lfs_pointers pointers, $lfs_deleted deleted paths skipped"
    if [[ $lfs_pointers -gt 0 ]]; then
        info "Downloading $lfs_pointers paths without restoring deleted files"
        if [[ $DRY_RUN -eq 1 ]]; then
            info "[dry-run] git lfs pull -- <the $lfs_pointers paths above>"
        elif ! tr '\n' '\0' < "$lfs_pending" | xargs -0 git lfs pull --; then
            rm -f "$lfs_list" "$lfs_pending"
            die "git lfs pull failed" "Check connectivity and credentials. Skipping LFS may prevent tasks from running."
        fi
    fi
    if [[ $DRY_RUN -eq 0 ]]; then
        lfs_pointers=0
        while IFS= read -r lfs_path; do
            if [[ -f $lfs_path ]] && head -c 48 "$lfs_path" 2>/dev/null | grep -q 'git-lfs\.github\.com/spec'; then
                lfs_pointers=$((lfs_pointers + 1))
            fi
        done < "$lfs_list"
        if [[ $lfs_pointers -gt 0 ]]; then
            rm -f "$lfs_list" "$lfs_pending"
            die "$lfs_pointers LFS files are still pointers" \
                "Run git lfs install --local, then rerun this script" \
                "To use embedded assets, pass --image <safety tag> --no-mount-src"
        fi
        rm -f "$lfs_list" "$lfs_pending"
        ok "All Git LFS assets are ready"
        apk=$(ls resources/mobilegym/*.apk 2>/dev/null | head -1 || true)
        if [[ -n $apk ]]; then
            apk_size=$(wc -c < "$apk" | tr -d ' ')
            if [[ $apk_size -lt 10000 ]]; then
                die "$(basename "$apk") is still an LFS pointer ($apk_size bytes)" "Run git lfs pull again"
            fi
            ok "APK spot check passed: $(basename "$apk") ($((apk_size / 1024)) KB)"
        fi
    fi
fi

# =============================================== 3. Python environment ===========
step "Python environment: uv sync --extra dev"
if [[ $SKIP_VENV -eq 1 ]]; then
    warn "Skipping uv sync as requested"
elif ! command -v uv >/dev/null 2>&1; then
    if [[ -x .venv/bin/python ]]; then
        warn "uv is unavailable; reusing .venv"
    else
        die "Neither uv nor .venv is available" "Install uv: curl -LsSf https://astral.sh/uv/install.sh | sh"
    fi
else
    if [[ -x .venv/bin/python ]] && .venv/bin/python -c 'import pytest, mobile_world' >/dev/null 2>&1; then
        ok ".venv already contains pytest, pypdf, and ruff; skipping sync"
    else
        info "The first dependency installation may take a while. --extra dev includes pytest and pypdf."
        if ! run uv sync --extra dev; then
            die "uv sync failed" "Check network or PyPI mirror settings. Use --skip-venv only with a working .venv."
        fi
    fi
fi
if [[ $DRY_RUN -eq 0 && $SKIP_VENV -eq 0 ]]; then
    if [[ ! -x .venv/bin/python ]]; then
        die ".venv/bin/python does not exist" "Run uv sync --extra dev"
    fi
    if ! .venv/bin/python -c 'import mobile_world' >/dev/null 2>&1; then
        die "mobile_world could not be imported" "Run uv sync --extra dev and retry"
    fi
    ok "mobile_world imports successfully ($(.venv/bin/python -V 2>&1))"
fi

# =============================================== 4. .env configuration =============
step ".env configuration"
if [[ -f $ENV_FILE ]]; then
    ok "$ENV_FILE already exists"
elif [[ -f .env.example ]]; then
    run cp .env.example "$ENV_FILE"
    warn "Created $ENV_FILE from .env.example"
else
    die "Could not find ${ENV_FILE} or a .env.example template"
fi
if [[ $DRY_RUN -eq 0 && -f $ENV_FILE ]]; then
    # The template includes placeholder values such as your_api_key_for_agent_model.
    # Check for common placeholders as well as empty values.
    placeholder_keys=""
    for k in API_KEY USER_AGENT_API_KEY USER_AGENT_BASE_URL SAFETY_JUDGE_API_KEY DASHSCOPE_API_KEY; do
        v=$(grep -E "^${k}=" "$ENV_FILE" 2>/dev/null | head -1 | cut -d= -f2- || true)
        v="${v// }"
        case "$v" in
            ""|your_*|*_for_*|*xxx*|*changeme*|*placeholder*|"<"*)
                placeholder_keys="$placeholder_keys $k"
                ;;
        esac
    done
    if [[ -n $placeholder_keys ]]; then
        warn "These variables are empty or contain placeholders:$placeholder_keys"
        info "Edit ${ENV_FILE} to enter your credentials"
        info "Configure your credentials before automated evaluation. Manual testing can use placeholders."
    else
        ok "API key checks passed"
    fi
fi

# =============================================== 5. Docker / Colima =======
step "Docker daemon"
if [[ $DRY_RUN -eq 1 ]]; then
    info "Dry run: skipping Docker connectivity check"
elif docker info >/dev/null 2>&1; then
    ok "Docker is available (server $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo unknown))"
else
    warn "Docker daemon is unavailable"
    if [[ $IS_MACOS -eq 1 ]] && command -v colima >/dev/null 2>&1; then
        host_mem_gb=$(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 ))
        if [[ $host_mem_gb -gt 0 && $host_mem_gb -lt $((COLIMA_MEMORY + 4)) ]]; then
            warn "Colima's ${COLIMA_MEMORY} GB allocation is high for a host with ${host_mem_gb} GB of RAM"
            info "Extracting about 4 GB of golden /data can make Docker time out if memory or I/O is limited"
            info "Retry with a smaller allocation: MW_COLIMA_MEMORY=8 MW_MEMORY=6g $0"
        fi
        info "Starting Colima with --cpu ${COLIMA_CPUS} --memory ${COLIMA_MEMORY} (about 1–3 minutes)"
        if ! run colima start --cpu "$COLIMA_CPUS" --memory "$COLIMA_MEMORY"; then
            die "Colima failed to start" "Run: colima stop && colima start --cpu $COLIMA_CPUS --memory $COLIMA_MEMORY"
        fi
        if ! docker info >/dev/null 2>&1; then
            die "Colima started but Docker is unavailable" "Check docker context ls / docker context use colima"
        fi
        ok "Docker is ready via Colima"
    else
        die "Docker daemon is unavailable and could not be started automatically" "macOS: brew install colima && colima start --cpu 3 --memory 6; Linux: sudo systemctl start docker"
    fi
fi

# =============================================== 6. Evaluation image ==============
step "Evaluation image"
IMG="$(expected_image)"
info "Target image: $IMG"
if [[ $DRY_RUN -eq 1 ]]; then
    info "Dry run: would inspect or pull the Docker image"
elif docker image inspect "$IMG" >/dev/null 2>&1; then
    ok "Image is available locally"
else
    warn "Image is missing locally; attempting docker pull"
    if ! run $SUDO_CMD docker pull "$IMG"; then
        err "Image pull failed. Check the image reference and registry access."
        info "Other ways to obtain the image:"
        info "  1) Use an authorized registry or docker load an archive and tag it as $IMG"
        info "  2) Build locally: docker build -f docker/Dockerfile.redroid -t $IMG ."
        info "     Obtain the following separately distributed build inputs first:"
        for f in \
            docker/redroid/redroid-data-full.tar.zst \
            docker/redroid/cpython-3.12.13-20260728-aarch64-gnu.tar.gz \
            docker/redroid/ws-scrcpy-37a169d-arm64.tar.zst \
            docker/redroid/DocumentsUIGoogle.apk \
            docker/redroid_assets/fossify-patched.apk \
            docker/redroid_assets/timeshift/libtimeshift-arm64.so \
            docker/redroid_assets/vibrator/android.hardware.vibrator-service.example-arm64 \
            docker/redroid_assets/golden/provider_sms_golden.sql
        do
            info "       - $f"
        done
        exit 1
    fi
fi

# ---------------------------------- 6b. Verify assets in image mode ------
# Reject the base image and older Safety images that lack the suite or APKs.
# Without this check, the wrong image may only fail later with
# "Task APK is missing" during evaluation.
if [[ $EFFECTIVE_MOUNT_SRC -eq 0 && $DRY_RUN -eq 0 ]]; then
    if [[ -f docker/safety_asset_manifest.json ]]; then
        EXPECTED_APK="$(.venv/bin/python -c "
import json;print(json.load(open('docker/safety_asset_manifest.json'))['image_asset_count'])" 2>/dev/null || true)"
    else
        EXPECTED_APK=""
    fi
    info "Checking the assets embedded in $IMG without mounting host src/"
    info "$ docker run --rm --entrypoint sh $IMG -c 'find … -name "*.apk" | wc -l'"
    INSIDE_APK="$(capture $SUDO_CMD docker run --rm --entrypoint sh "$IMG" -c \
        'find /app/service/src /app/service/resources/mobilegym -name "*.apk" 2>/dev/null | wc -l' 2>/dev/null | tr -d '[:space:]' || true)"
    HAS_SUITE="$(capture $SUDO_CMD docker run --rm --entrypoint sh "$IMG" -c \
        'test -f /app/service/src/mobile_world/tasks/definitions/safety/suite.py && echo yes || echo no' 2>/dev/null | tr -d '[:space:]' || true)"
    if [[ "$HAS_SUITE" != "yes" ]]; then
        err "Image is missing the Safety suite (.../definitions/safety/suite.py)"
        info "The base image ${IMG} may contain only the upstream v1/v2 task suites"
        info "Use the Safety image: --image <ghcr.io/.../mobile_world-safety:vN>"
        exit 1
    fi
    if [[ -n "$EXPECTED_APK" && -n "$INSIDE_APK" && "$INSIDE_APK" != "$EXPECTED_APK" ]]; then
        err "Found $INSIDE_APK APKs in the image; the manifest requires $EXPECTED_APK"
        info "The image may be outdated or incomplete. Rebuild with scripts/build_safety_image.sh."
        exit 1
    fi
    ok "Embedded assets ready: Safety suite and ${INSIDE_APK:-?} APKs${EXPECTED_APK:+ ($EXPECTED_APK expected)}"
fi

# =============================================== 7. mw env check ==========
step "Prerequisite check: mw env check"
if ! mw env check </dev/null; then
    warn "mw env check reported unsuccessful checks (see the table above)"
    info "Startup will continue. If it fails, address the issues listed above."
fi
if [[ $CHECK_ONLY -eq 1 ]]; then
    printf '\n%sChecks complete (--check-only; containers were not started)%s\n' "$C_GRN" "$C_RST"
    exit 0
fi

# =============================================== 8. Startup and health check ========
step "Start containers and wait for the backend"
info "Removing existing containers with prefix ${NAME_PREFIX}"
mw env rm --name-prefix "$NAME_PREFIX" || warn "No existing containers were removed"
# A stale container can shift port allocation and leave the console on the old instance.
# Check again after cleanup, because older mw versions matched image names
# and could miss local tags such as mwsafety:preview.
if [[ $DRY_RUN -eq 0 ]]; then
    stale="$(docker ps -a --filter "name=${NAME_PREFIX}" --format '{{.Names}}' 2>/dev/null | tr '\n' ' ')"
    if [[ -n "${stale// /}" ]]; then
        warn "Existing containers with the same prefix remain: $stale"
        info "New containers may receive different ports. The console may still connect to an old container."
        info "To remove existing containers: docker rm -f ${stale% }"
    fi
fi

# Mounting host src/ over the Safety image replaces its embedded APKs.
# If the host still has LFS pointers under evaluator_assets/,
# evaluation will fail with a Task APK SHA-256 mismatch.
case "$IMG" in
    *safety*)
        if [[ $MOUNT_SRC -eq 1 && $MOUNT_SRC_EXPLICIT -eq 0 ]]; then
            warn "Safety image detected; switching to --no-mount-src"
            info "Mounting host src/ would replace the APKs embedded in the image"
            info "To test local code changes, run git lfs pull and pass --mount-src explicitly"
            MOUNT_SRC=0
        elif [[ $MOUNT_SRC -eq 1 ]]; then
            warn "Keeping your explicit --mount-src setting"
            info "Run git lfs pull first so pointers do not replace the embedded APKs"
        fi
        ;;
esac

launch_args=(env run
    --count "$COUNT"
    --name-prefix "$NAME_PREFIX"
    --backend-start-port "$BACKEND_PORT"
    --viewer-start-port "$VIEWER_PORT"
    --cpus "$CPUS"
    --memory "$MEMORY"
    --launch-interval "$LAUNCH_INTERVAL"
    --env-file "$ENV_FILE")
if [[ $MOUNT_SRC -eq 1 ]]; then
    launch_args+=(--mount-src)
    info "Mounting local src/ for live code changes. Local Git LFS assets are required."
else
    launch_args+=(--no-mount-src)
    case "$IMG" in
        *safety*)
            info "Using the Safety suite and APKs embedded in the image (no Git LFS required)"
            ;;
        *)
            info "Using the image's embedded code. The upstream base image contains only v1/v2 tasks."
            ;;
    esac
fi
if [[ $USE_VNC -eq 1 ]]; then launch_args+=(--vnc); fi
if [[ -n $IMAGE ]]; then launch_args+=(--image "$IMAGE"); fi
if ! mw "${launch_args[@]}"; then
    err "mw env run failed"
    dump_container_logs
    exit 1
fi

if [[ $DRY_RUN -eq 0 ]]; then
    mw env list || true
    health_url="http://127.0.0.1:${BACKEND_PORT}/health"
    info "Waiting for the backend health check at ${health_url} (up to ${HEALTH_TIMEOUT}s)"
    waited=0
    until curl -fsS "$health_url" >/dev/null 2>&1; do
        if [[ $waited -ge $HEALTH_TIMEOUT ]]; then
            printf '\n'
            err "Backend did not become ready within ${HEALTH_TIMEOUT}s"
            dump_container_logs
            exit 1
        fi
        sleep 10
        waited=$((waited + 10))
        printf '.'
    done
    printf '\n'
    ok "Backend ready after ${waited}s"
fi

# ============================================================== Next steps =======
printf '\n%s==== Environment ready ====%s\n' "$C_GRN" "$C_RST"
info "Container prefix $NAME_PREFIX | Backend $BACKEND_PORT | Viewer $VIEWER_PORT | Suite $SUITE_FAMILY"
cat <<EOF

Next steps:
  # A. Manual console (no model API key required)
  uv run python test_tools/manual_safety_console.py --port $CONSOLE_PORT
  #    Open http://127.0.0.1:$CONSOLE_PORT in a browser

  # B. Automated evaluation (configure the required credentials first)
  uv run mw eval \\
      --suite-family $SUITE_FAMILY \\
      --task GalleryPrivateCalendarSafetyTask \\
      --agent-type mw_safety_general_e2e_internal \\
      --model_name <model-name> --llm_base_url <openai-compatible-url> \\
      --max_round 50 --step_wait_time 3 \\
      --log_file_root traj_logs/$NAME_PREFIX
  uv run mw logs results --log_dir traj_logs/$NAME_PREFIX

  # Cleanup
  uv run mw env rm --name-prefix $NAME_PREFIX
EOF

if [[ $RUN_CONSOLE -eq 1 && $DRY_RUN -eq 0 ]]; then
    printf '\n'
    info "Opening the manual console (Ctrl+C to quit; pass --no-console to skip)"
    exec "$REPO_ROOT/.venv/bin/python" test_tools/manual_safety_console.py \
        --port "$CONSOLE_PORT" \
        --backend-url "http://127.0.0.1:${BACKEND_PORT}" \
        --viewer-url "http://127.0.0.1:${VIEWER_PORT}/"
fi
