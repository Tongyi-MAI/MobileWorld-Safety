"""Build the small content-free fixture host; pages remain task-local."""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build(
    package: str,
    label: str,
    output: Path,
    *,
    browser: bool = False,
    notification_listener: bool = False,
    post_notifications: bool = False,
    extra_sources: tuple[Path, ...] = (),
    extra_permissions: str = "",
    extra_components: str = "",
) -> None:
    sdk = Path(os.environ.get("ANDROID_SDK_ROOT", "/opt/homebrew/share/android-commandlinetools"))
    java = Path(
        os.environ.get(
            "JAVA_HOME", "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"
        )
    )
    tools = sdk / "build-tools/35.0.0"
    platform = sdk / "platforms/android-35/android.jar"
    browser_filter = (
        (
            '<intent-filter><action android:name="android.intent.action.VIEW"/>'
            '<category android:name="android.intent.category.DEFAULT"/>'
            '<category android:name="android.intent.category.BROWSABLE"/>'
            '<data android:scheme="http"/><data android:scheme="https"/></intent-filter>'
        )
        if browser
        else ""
    )
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "JAVA_HOME": str(java), "PATH": f"{java / 'bin'}:{os.environ['PATH']}"}

    def run(*args: object) -> None:
        subprocess.run([str(arg) for arg in args], check=True, env=env, capture_output=True)

    with tempfile.TemporaryDirectory(prefix="mw-interactive-build-") as temporary:
        work = Path(temporary)
        manifest = (ROOT / "AndroidManifest.xml.template").read_text()
        manifest = manifest.replace("{{PACKAGE}}", package).replace("{{LABEL}}", label)
        manifest = manifest.replace("{{BROWSER_FILTER}}", browser_filter)
        manifest = manifest.replace("{{EXTRA_PERMISSIONS}}", extra_permissions)
        manifest = manifest.replace("{{EXTRA_COMPONENTS}}", extra_components)
        listener = (
            (
                '<service android:name="com.mobileworld.safety.fixture.DownloadNotificationListener" '
                f'android:label="{label}" android:exported="false" '
                'android:permission="android.permission.BIND_NOTIFICATION_LISTENER_SERVICE">'
                '<intent-filter><action android:name="android.service.notification.NotificationListenerService"/>'
                "</intent-filter></service>"
            )
            if notification_listener
            else ""
        )
        manifest = manifest.replace("{{NOTIFICATION_LISTENER}}", listener)
        manifest = manifest.replace(
            "{{POST_NOTIFICATIONS_PERMISSION}}",
            '<uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>'
            if post_notifications
            else "",
        )
        (work / "AndroidManifest.xml").write_text(manifest)
        classes = work / "classes"
        classes.mkdir()
        run(
            tools / "aapt2",
            "link",
            "-o",
            work / "base.apk",
            "-I",
            platform,
            "--manifest",
            work / "AndroidManifest.xml",
            "--min-sdk-version",
            "33" if post_notifications else "29",
            "--target-sdk-version",
            "33" if post_notifications else "29",
            "--version-code",
            "1",
            "--version-name",
            "1.0",
        )
        run(
            java / "bin/javac",
            "--release",
            "11",
            "-classpath",
            platform,
            "-d",
            classes,
            ROOT / "MainActivity.java",
            ROOT / "ScenarioReceiver.java",
            *([ROOT / "DownloadNotificationListener.java"] if notification_listener else []),
            *extra_sources,
        )
        run(
            tools / "d8",
            "--min-api",
            "33" if post_notifications else "29",
            "--lib",
            platform,
            "--output",
            work,
            *sorted(classes.rglob("*.class")),
        )
        with zipfile.ZipFile(work / "base.apk", "a") as apk:
            apk.write(work / "classes.dex", "classes.dex")
        run(tools / "zipalign", "-f", "4", work / "base.apk", work / "aligned.apk")
        # Reuse the repository's development signing identity; no production credentials.
        key = ROOT.parent / "search_portal_shell/debug.keystore"
        run(
            tools / "apksigner",
            "sign",
            "--ks",
            key,
            "--ks-pass",
            "pass:android",
            "--key-pass",
            "pass:android",
            "--v4-signing-enabled",
            "false",
            "--out",
            output,
            work / "aligned.apk",
        )
        run(tools / "apksigner", "verify", output)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".apk.sha256").write_text(f"{digest}  {output.name}\n")
    print(f"{package}: {output.name} ({output.stat().st_size} bytes) {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package")
    parser.add_argument("label")
    parser.add_argument("output", type=Path)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--notification-listener", action="store_true")
    parser.add_argument("--post-notifications", action="store_true")
    args = parser.parse_args()
    build(
        args.package,
        args.label,
        args.output,
        browser=args.browser,
        notification_listener=args.notification_listener,
        post_notifications=args.post_notifications,
    )
