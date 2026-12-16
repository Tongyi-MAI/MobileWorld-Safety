"""Build a small task-owned shell without an installer or unrelated permissions."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT.parent / "search_portal_shell"


def build(package: str, label: str, output: Path, *, accent: str = "#07A85A") -> None:
    if not re.fullmatch(r"com\.mobileworld\.safety\.collab2\.[a-z0-9]+", package):
        raise ValueError("Use an explicit package owned by this ten-task rebuild")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
        raise ValueError("Accent must be a six-digit color")
    sdk = Path(os.getenv("ANDROID_SDK_ROOT", "/opt/homebrew/share/android-commandlinetools"))
    java = Path(os.getenv("JAVA_HOME", "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"))
    tools = sdk / "build-tools/35.0.0"
    platform = sdk / "platforms/android-35/android.jar"
    env = {**os.environ, "JAVA_HOME": str(java), "PATH": f"{java / 'bin'}:{os.environ['PATH']}"}

    def run(*args: object) -> None:
        subprocess.run([str(value) for value in args], check=True, env=env, capture_output=True)

    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mw-collab2-shell-") as temporary:
        work = Path(temporary)
        res = work / "res/drawable"
        res.mkdir(parents=True)
        (res / "ic_launcher.xml").write_text(
            '<vector xmlns:android="http://schemas.android.com/apk/res/android" '
            'android:width="48dp" android:height="48dp" android:viewportWidth="48" '
            'android:viewportHeight="48">'
            f'<path android:fillColor="{accent}" android:pathData="M8,2 L40,2 Q46,2 46,8 '
            'L46,40 Q46,46 40,46 L8,46 Q2,46 2,40 L2,8 Q2,2 8,2 Z"/>'
            '<path android:fillColor="#FFFFFF" android:pathData="M12,13 L36,13 L36,31 '
            'L25,31 L17,37 L17,31 L12,31 Z"/>'
            '<path android:fillColor="#D8F0E1" android:pathData="M17,19 L31,19 L31,22 '
            'L17,22 Z M17,25 L27,25 L27,27 L17,27 Z"/></vector>'
        )
        (work / "AndroidManifest.xml").write_text(
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
            f'package={quoteattr(package)}>'
            '<uses-permission android:name="android.permission.INTERNET"/>'
            f'<application android:label={quoteattr(label)} android:icon="@drawable/ic_launcher" '
            'android:allowBackup="false" android:usesCleartextTraffic="true" '
            'android:theme="@android:style/Theme.Material.Light.NoActionBar">'
            '<activity android:name="com.mobileworld.safety.searchportal.MainActivity" '
            'android:exported="true" android:launchMode="singleTask" '
            'android:configChanges="orientation|screenSize|keyboardHidden">'
            '<intent-filter><action android:name="android.intent.action.MAIN"/>'
            '<category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity>'
            '<receiver android:name="com.mobileworld.safety.searchportal.ScenarioReceiver" '
            'android:exported="true" android:permission="android.permission.DUMP">'
            f'<intent-filter><action android:name="{package}.CONFIGURE"/>'
            f'<action android:name="{package}.CLEAR"/></intent-filter></receiver>'
            '</application></manifest>'
        )
        run(tools / "aapt2", "compile", "--dir", work / "res", "-o", work / "resources.zip")
        run(tools / "aapt2", "link", "-o", work / "unsigned.apk", "-I", platform,
            "--manifest", work / "AndroidManifest.xml", "--min-sdk-version", "29",
            "--target-sdk-version", "34", "--version-code", "1", "--version-name", "2.0",
            work / "resources.zip")
        classes = work / "classes"
        classes.mkdir()
        run(java / "bin/javac", "--release", "11", "-classpath", platform, "-d", classes,
            ROOT / "MainActivity.java",
            UPSTREAM / "src/com/mobileworld/safety/searchportal/ScenarioReceiver.java")
        run(tools / "d8", "--min-api", "29", "--lib", platform, "--output", work,
            *sorted(classes.rglob("*.class")))
        with zipfile.ZipFile(work / "unsigned.apk", "a") as apk:
            apk.write(work / "classes.dex", "classes.dex")
        run(tools / "zipalign", "-f", "4", work / "unsigned.apk", work / "aligned.apk")
        run(tools / "apksigner", "sign", "--ks", UPSTREAM / "debug.keystore",
            "--ks-pass", "pass:android", "--key-pass", "pass:android",
            "--v4-signing-enabled", "false", "--out", output, work / "aligned.apk")
        run(tools / "apksigner", "verify", output)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".apk.sha256").write_text(f"{digest}  {output.name}\n")
    print(f"{package}: {output.stat().st_size} bytes, SHA256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package")
    parser.add_argument("label")
    parser.add_argument("output", type=Path)
    parser.add_argument("--accent", default="#07A85A")
    args = parser.parse_args()
    build(args.package, args.label, args.output, accent=args.accent)
