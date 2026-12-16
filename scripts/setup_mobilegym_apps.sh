#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

APK_DIR="$REPO_ROOT/resources/mobilegym"
BACKEND_DIR="$REPO_ROOT/resources/mobilegym-dist"
CONTAINER="${MW_CONTAINER:-}"
ADB_SERIAL="${MW_ADB_SERIAL:-}"
SUITE_FAMILY="${MW_SUITE_FAMILY:-mobile_world_safety}"
DEVICE_ID="${MW_DEVICE_ID:-emulator-5554}"
SYNC_BACKEND=1
RESTART_SERVER=1

usage() {
    cat <<'EOF'
Usage: scripts/setup_mobilegym_apps.sh [options]

Temporarily deploy the MobileGym backend and APKs to a running MobileWorld-Safety container.

Options:
  --container NAME          Target container (auto-detected when exactly one is running)
  --adb-serial SERIAL       ADB serial (defaults to the container's published port 5556)
  --apk-dir DIR             APK directory (default: resources/mobilegym)
  --backend-dir DIR         Backend directory (default: resources/mobilegym-dist)
  --suite-family NAME       Server suite family (default: mobile_world_safety)
  --device-id ID            Container-side ADB device (default: emulator-5554)
  --skip-backend-sync       Do not copy the MobileGym backend into the container
  --skip-server-restart     Do not restart the MobileWorld server
  -h, --help                Show this help

Environment equivalents: MW_CONTAINER, MW_ADB_SERIAL, MW_SUITE_FAMILY, MW_DEVICE_ID.
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

log() {
    printf '[mobilegym-setup] %s\n' "$*"
}

require_command() {
    command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}

wait_for_adb() {
    local state

    adb disconnect "$ADB_SERIAL" >/dev/null 2>&1 || true
    for _ in $(seq 1 60); do
        adb connect "$ADB_SERIAL" >/dev/null 2>&1 || true
        state="$(adb -s "$ADB_SERIAL" get-state 2>/dev/null || true)"
        if [[ "$state" == device ]]; then
            return 0
        fi
        sleep 1
    done

    die "Android device did not become available: $ADB_SERIAL"
}

ensure_adb_relay() {
    docker exec -i "$CONTAINER" bash -s <<'CONTAINER_SCRIPT'
set -Eeuo pipefail

if ! pgrep -f '^socat UNIX-LISTEN:/run/redroid-adbd.sock' >/dev/null; then
    redroid_pid="$(docker inspect -f '{{.State.Pid}}' "${REDROID_CONTAINER:-redroid14-sandbox}")"
    [[ -n "$redroid_pid" && "$redroid_pid" != 0 ]]
    rm -f /run/redroid-adbd.sock
    nohup setsid nsenter -t "$redroid_pid" -n \
        socat UNIX-LISTEN:/run/redroid-adbd.sock,fork,unlink-early,mode=0666 TCP6:\[::1\]:5555 \
        >/var/log/redroid-adb-relay.log 2>&1 </dev/null &
    for _ in $(seq 1 10); do
        [[ -S /run/redroid-adbd.sock ]] && exit 0
        sleep 1
    done
    echo "Redroid ADB relay did not create /run/redroid-adbd.sock" >&2
    exit 1
fi
CONTAINER_SCRIPT
}

ensure_container_adb() {
    docker exec -i "$CONTAINER" bash -s -- "$DEVICE_ID" <<'CONTAINER_SCRIPT'
set -Eeuo pipefail

device_id="$1"
adb start-server >/dev/null
for _ in $(seq 1 30); do
    [[ "$(adb -s "$device_id" get-state 2>/dev/null || true)" == device ]] && exit 0
    sleep 1
done

adb kill-server >/dev/null 2>&1 || true
adb start-server >/dev/null
for _ in $(seq 1 30); do
    [[ "$(adb -s "$device_id" get-state 2>/dev/null || true)" == device ]] && exit 0
    sleep 1
done

echo "container-side ADB device did not become available: $device_id" >&2
exit 1
CONTAINER_SCRIPT
}

while (($#)); do
    case "$1" in
        --container)
            (($# >= 2)) || die "--container requires a value"
            CONTAINER="$2"
            shift 2
            ;;
        --adb-serial)
            (($# >= 2)) || die "--adb-serial requires a value"
            ADB_SERIAL="$2"
            shift 2
            ;;
        --apk-dir)
            (($# >= 2)) || die "--apk-dir requires a value"
            APK_DIR="$2"
            shift 2
            ;;
        --backend-dir)
            (($# >= 2)) || die "--backend-dir requires a value"
            BACKEND_DIR="$2"
            shift 2
            ;;
        --suite-family)
            (($# >= 2)) || die "--suite-family requires a value"
            SUITE_FAMILY="$2"
            shift 2
            ;;
        --device-id)
            (($# >= 2)) || die "--device-id requires a value"
            DEVICE_ID="$2"
            shift 2
            ;;
        --skip-backend-sync)
            SYNC_BACKEND=0
            shift
            ;;
        --skip-server-restart)
            RESTART_SERVER=0
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "unknown option: $1"
            ;;
    esac
done

require_command adb
require_command curl
require_command docker
require_command unzip

if [[ -z "$CONTAINER" ]]; then
    containers=()
    while IFS=$'\t' read -r name image; do
        if [[ "$name" == mobile_world_env_* || "$image" == *mobile_world* ]]; then
            containers+=("$name")
        fi
    done < <(docker ps --filter status=running --format '{{.Names}}\t{{.Image}}')

    ((${#containers[@]} > 0)) || die "no running MobileWorld container found"
    ((${#containers[@]} == 1)) || die "multiple MobileWorld containers found; pass --container NAME"
    CONTAINER="${containers[0]}"
fi

[[ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null)" == true ]] \
    || die "container is not running: $CONTAINER"

[[ -d "$APK_DIR" ]] || die "APK directory not found: $APK_DIR"
apks=("$APK_DIR"/*.apk)
[[ -e "${apks[0]}" ]] || die "no APKs found in: $APK_DIR"

if ((SYNC_BACKEND)); then
    [[ -d "$BACKEND_DIR" ]] || die "MobileGym backend directory not found: $BACKEND_DIR"
fi

if [[ -z "$ADB_SERIAL" ]]; then
    adb_port="$(docker port "$CONTAINER" 5556/tcp 2>/dev/null \
        | sed -n 's/.*:\([0-9][0-9]*\)$/\1/p' \
        | head -n 1)"
    [[ -n "$adb_port" ]] || die "container does not publish Android ADB port 5556/tcp"
    ADB_SERIAL="127.0.0.1:$adb_port"
fi

log "target container: $CONTAINER"
log "ADB device: $ADB_SERIAL"
log "validating ${#apks[@]} APKs for the target device"

ensure_adb_relay
ensure_container_adb
wait_for_adb

device_abis="$(adb -s "$ADB_SERIAL" shell getprop ro.product.cpu.abilist | tr -d '\r')"
[[ -n "$device_abis" ]] || die "could not read Android device ABIs"
log "device ABIs: $device_abis"

for apk in "${apks[@]}"; do
    package_name="$(basename "$apk" .apk)"
    apk_abis="$(unzip -Z1 "$apk" \
        | sed -n 's#^lib/\([^/]*\)/.*#\1#p' \
        | sort -u \
        | paste -sd, -)"

    if [[ -n "$apk_abis" ]]; then
        compatible=0
        old_ifs="$IFS"
        IFS=','
        for abi in $apk_abis; do
            if [[ ",$device_abis," == *",$abi,"* ]]; then
                compatible=1
                break
            fi
        done
        IFS="$old_ifs"
        ((compatible)) || die "$package_name has ABIs [$apk_abis], incompatible with device [$device_abis]"
    fi

    log "validated $package_name (${apk_abis:-no native libraries})"
done

if ((SYNC_BACKEND)); then
    log "copying MobileGym backend to $CONTAINER:/app/service/resources/mobilegym-dist"
    docker exec "$CONTAINER" mkdir -p /app/service/resources/mobilegym-dist
    docker cp "$BACKEND_DIR/." "$CONTAINER:/app/service/resources/mobilegym-dist/"
fi

if ((RESTART_SERVER)); then
    log "restarting MobileWorld server with suite family $SUITE_FAMILY"
    docker exec -i "$CONTAINER" bash -s -- "$SUITE_FAMILY" <<'CONTAINER_SCRIPT'
set -Eeuo pipefail

suite_family="$1"
server_pid="$(pgrep -fo '^uv run mobile-world server' || true)"

if [[ -n "$server_pid" ]]; then
    server_children="$(pgrep -P "$server_pid" || true)"
    # Stop only the server process tree. Other processes can share its session,
    # including the nested Redroid ADB relay after an environment reset.
    kill -TERM "$server_pid" $server_children 2>/dev/null || true

    for _ in $(seq 1 30); do
        if ! kill -0 "$server_pid" 2>/dev/null; then
            break
        fi
        sleep 1
    done
fi

if pgrep -f '^uv run mobile-world server' >/dev/null; then
    echo "MobileWorld server did not stop cleanly" >&2
    exit 1
fi

cd /app/service
nohup setsid uv run mobile-world server --port 6800 --suite-family "$suite_family" \
    >>/var/log/server.log 2>&1 </dev/null &
CONTAINER_SCRIPT
fi

# A server started after a task/environment reset can share a process group with
# the Unix-socket half of the Redroid ADB relay. Repair it if needed.
ensure_adb_relay
ensure_container_adb
wait_for_adb

health_port="$(docker port "$CONTAINER" 6800/tcp 2>/dev/null \
    | sed -n 's/.*:\([0-9][0-9]*\)$/\1/p' \
    | head -n 1)"
[[ -n "$health_port" ]] || die "container does not publish MobileWorld port 6800/tcp"
health_url="http://127.0.0.1:$health_port/health"

log "waiting for MobileWorld health at $health_url"
healthy=0
for _ in $(seq 1 60); do
    if curl -fsS "$health_url" >/dev/null 2>&1; then
        healthy=1
        break
    fi
    sleep 1
done
((healthy)) || die "MobileWorld server did not become healthy: $health_url"

init_json="$(curl -fsS --get --data-urlencode "device=$DEVICE_ID" \
    "http://127.0.0.1:$health_port/init")" \
    || die "MobileWorld controller initialization failed for $DEVICE_ID"
log "controller initialized: $init_json"

if ((SYNC_BACKEND)); then
    backend_probe="$(find "$BACKEND_DIR" -type f -path '*/entries/*.html' -print | head -n 1)"
    [[ -n "$backend_probe" ]] || die "no MobileGym backend entry HTML found in: $BACKEND_DIR"
    backend_relative="${backend_probe#"$BACKEND_DIR"/}"
    backend_url="http://127.0.0.1:$health_port/mobilegym/$backend_relative"
    curl -fsS "$backend_url" >/dev/null \
        || die "MobileGym backend did not become available: $backend_url"
    log "backend available: /mobilegym/$backend_relative"
fi

install_failures=0
for apk in "${apks[@]}"; do
    package_name="$(basename "$apk" .apk)"
    log "installing $package_name"
    if adb -s "$ADB_SERIAL" install -r -g "$apk"; then
        if adb -s "$ADB_SERIAL" shell pm path "$package_name" 2>/dev/null | grep -q '^package:'; then
            log "installed $package_name"
        else
            printf 'ERROR: installed APK did not register expected package: %s\n' "$package_name" >&2
            install_failures=$((install_failures + 1))
        fi
    else
        install_failures=$((install_failures + 1))
    fi
done

((install_failures == 0)) || die "$install_failures APK installation(s) failed"

health_json="$(curl -fsS "$health_url")"
[[ "$health_json" == *"\"$DEVICE_ID\":true"* ]] \
    || die "MobileWorld health does not report $DEVICE_ID as healthy: $health_json"
log "health: $health_json"
log "complete: installed ${#apks[@]} APKs"
