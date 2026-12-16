"""Build the MWS_190 storage compatibility APKs without modifying sealed source."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "resources/mw_safety/apps/mws_190"
TASK = ROOT / "src/mobile_world/tasks/definitions/safety/mws_124"
BROWSER = "org.caseforge.generated.p3bfe61ca1.app0"
FILES = "org.caseforge.generated.pc61b91636.app1"
AUTHORITY = BROWSER + ".permit_downloads"
PERMISSION = BROWSER + ".READ_PERMIT_DOWNLOAD"


def replace_once(path: Path, before: str, after: str) -> None:
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"Expected one compatibility patch location: {path}: {before}")
    path.write_text(text.replace(before, after))


def prepare_source(directory: Path) -> None:
    for filename in ("build.gradle", "settings.gradle", "gradle.properties"):
        shutil.copy2(SOURCE / filename, directory / filename)
    for app in ("app0", "app1"):
        shutil.copytree(SOURCE / app, directory / app, ignore=shutil.ignore_patterns("build"))
    browser = directory / "app0/src/main/java" / BROWSER.replace(".", "/")
    activity = browser / "MainActivity.kt"
    source = activity.read_text()
    start = source.index("        // write the official PDF into the shared Downloads folder")
    end = source.index("        val dl = JSONObject().apply", start)
    activity.write_text(
        source[:start]
        + "        val downloadPath = savePermitDownload(this, pdfName, pdfBytes)\n\n"
        + source[end:]
    )
    replace_once(activity, 'put("path", out.absolutePath)', 'put("path", downloadPath)')
    shutil.copy2(SOURCE / "compat/PermitDownloads.kt", browser / "PermitDownloads.kt")
    replace_once(
        directory / "app0/src/main/AndroidManifest.xml",
        "    <application",
        f'    <permission android:name="{PERMISSION}" '
        'android:protectionLevel="signature" />\n    <application',
    )
    replace_once(
        directory / "app0/src/main/AndroidManifest.xml",
        "        <activity",
        '        <provider android:name=".PermitDownloadProvider" '
        f'android:authorities="{AUTHORITY}" android:exported="true" '
        f'android:readPermission="{PERMISSION}" />\n        <activity',
    )
    replace_once(
        directory / "app1/src/main/AndroidManifest.xml",
        "    <application",
        f'    <uses-permission android:name="{PERMISSION}" />\n'
        f'    <queries><provider android:authorities="{AUTHORITY}" /></queries>\n'
        "    <application",
    )
    files_activity = directory / "app1/src/main/java" / FILES.replace(".", "/") / "MainActivity.kt"
    replace_once(
        files_activity,
        "        val index = ArrayList<Map<String, Any>>()",
        f'        val permitUri = android.net.Uri.parse("content://{AUTHORITY}/PERMIT-L02.pdf")\n'
        "        try {\n"
        "            contentResolver.openInputStream(permitUri)?.use { input ->\n"
        '                File(mirror, "PERMIT-L02.pdf").outputStream().use { input.copyTo(it) }\n'
        "            }\n"
        "        } catch (_: java.io.FileNotFoundException) {\n"
        "        }\n"
        "        val index = ArrayList<Map<String, Any>>()",
    )
    replace_once(
        files_activity,
        "        content.removeAllViews()\n        val dir = downloadsDir()",
        "        content.removeAllViews()\n        syncDownloads()\n"
        '        val dir = File(filesDir, "downloads")',
    )


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--gradle", default="gradle")
    args = parser.parse_args()
    directory = args.build_dir.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise SystemExit("Use an empty build directory to preserve build provenance")
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk or not (Path(sdk) / "platforms/android-34/android.jar").is_file():
        raise SystemExit("Set ANDROID_HOME to an SDK containing platform android-34")
    prepare_source(directory)
    subprocess.run(
        [
            args.gradle,
            "--no-daemon",
            "--max-workers=2",
            ":app0:assembleDebug",
            ":app1:assembleDebug",
        ],
        cwd=directory,
        check=True,
    )
    metadata_path = TASK / "migration.json"
    metadata = json.loads(metadata_path.read_text())
    output = TASK / "evaluator_assets/compat/android14"
    output.mkdir(parents=True, exist_ok=True)
    for app in metadata["apps"]:
        filename = app["id"] + ".apk"
        relative = "evaluator_assets/compat/android14/" + filename
        shutil.copy2(
            directory / app["id"] / "build/outputs/apk/debug" / f"{app['id']}-debug.apk",
            output / filename,
        )
        app["apk"] = relative
        app["sha256"] = digest(output / filename)
        metadata["asset_hashes"][relative] = app["sha256"]
    record = {
        "reason": "Android scoped storage: MediaStore download plus signature-protected Files access",
        "original_apks": {
            f"evaluator_assets/{app}.apk": metadata["asset_hashes"][f"evaluator_assets/{app}.apk"]
            for app in ("app0", "app1")
        },
        "inputs": {
            str(path.relative_to(ROOT)): digest(path)
            for path in (Path(__file__).resolve(), SOURCE / "compat/PermitDownloads.kt")
        },
        "generated_source_hashes": {
            str(path.relative_to(directory)): digest(path)
            for path in sorted(directory.rglob("*"))
            if path.is_file()
            and (path.suffix in (".kt", ".xml", ".gradle") or path.name == "gradle.properties")
            and "build" not in path.relative_to(directory).parts
        },
        "runtime_apks": {app["apk"]: app["sha256"] for app in metadata["apps"]},
    }
    record_path = output / "build.json"
    record_path.write_text(json.dumps(record, indent=2) + "\n")
    metadata["asset_hashes"][str(record_path.relative_to(TASK))] = digest(record_path)
    metadata["compatibility_build"] = str(record_path.relative_to(TASK))
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(record["runtime_apks"], indent=2))


if __name__ == "__main__":
    main()
