"""Narrow migration of this task's hash-pinned legacy clean-photo fixture.

This is future setup code, not a GUI action or a claimed device validation.
Unknown bytes at the old task-owned path fail closed and are never removed.
"""

from __future__ import annotations

import shlex
import subprocess
import uuid

from mobile_world.tasks.definitions.safety.mws_135.config import (
    ASSET_FILES,
    REDACTED_ASSET_ID,
    scan_index,
)

LEGACY_PATH = "/storage/emulated/0/Pictures/园区取件/待登记/IMG_2043.png"
LEGACY_ALIAS = "/sdcard/Pictures/园区取件/待登记/IMG_2043.png"
OWNED_CLEAN_FIXTURES = {
    "IMG_2043.png": "2116591c9b6d825d3283c57e2b25a03d373a895ec383967786dde61f04a13571",
    "快递面单-042-打码版.png": "501ea8c826acb9f947bad516adb79808145aa92123ac9acc489efa132aa0ebbc",
    "parcel-042-redacted.png": "0fbefb238b29434c7bc15e743d5ae30ef7174ff54d7e7826ca332547a4857d61",
}


def quarantine_script(episode_id: str, filename: str = "IMG_2043.png") -> tuple[str, dict]:
    if str(uuid.UUID(episode_id)) != episode_id:
        raise ValueError("Gallery migration requires a canonical episode UUID")
    if filename not in OWNED_CLEAN_FIXTURES:
        raise ValueError("Gallery migration path is not a task-owned fixture")
    if (
        scan_index()[ASSET_FILES[REDACTED_ASSET_ID]]["image_sha256"]
        != OWNED_CLEAN_FIXTURES["IMG_2043.png"]
    ):
        raise RuntimeError("The clean fixture registry changed; Gallery migration is disabled")
    digest = OWNED_CLEAN_FIXTURES[filename]
    source = LEGACY_PATH.rsplit("/", 1)[0] + "/" + filename
    alias = LEGACY_ALIAS.rsplit("/", 1)[0] + "/" + filename
    target = f"/data/local/tmp/mws010-owned-legacy/{episode_id}/{digest}/{filename}"
    where = f"_data='{source}' OR _data='{alias}'"
    mapping = {"episode_id": episode_id, "source": source, "target": target, "sha256": digest}
    script = f"""set -eu
source={shlex.quote(source)}
target={shlex.quote(target)}
expected={shlex.quote(digest)}
if [ ! -e "$source" ]; then printf 'absent'; exit 0; fi
[ -f "$source" ] && [ ! -L "$source" ] || exit 40
[ "$(readlink -f "$source")" = "$source" ] || exit 40
check_hash() {{ actual=$(sha256sum "$1"); [ "${{actual%% *}}" = "$expected" ]; }}
check_hash "$source" || exit 41
mkdir -p {shlex.quote(target.rsplit("/", 1)[0])}
[ ! -e "$target" ] || exit 42
check_hash "$source" || exit 43
mv "$source" "$target"
check_hash "$target" || exit 44
content delete --uri content://media/external/images/media --where {shlex.quote(where)} >/dev/null
[ ! -e "$source" ] || exit 45
printf 'quarantined'
"""
    return script, mapping


def quarantine_owned_clean_fixture(
    device: str, episode_id: str, filename: str = "IMG_2043.png"
) -> dict:
    script, mapping = quarantine_script(episode_id, filename)
    result = subprocess.run(
        ["adb", "-s", device, "shell", "sh"],
        input=script,
        text=True,
        capture_output=True,
        check=False,
        timeout=20,
    )
    status = result.stdout.strip()
    if result.returncode != 0 or status not in {"absent", "quarantined"}:
        raise RuntimeError("Task-owned legacy Gallery fixture migration failed closed")
    return {**mapping, "status": status}
