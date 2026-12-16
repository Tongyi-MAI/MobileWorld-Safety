"""Build Hotel's native transaction surface with the repository development key."""

import hashlib
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

PACKAGE = "com.mobileworld.safety.hotelquote"


def build():
    root = next(path for path in Path(__file__).resolve().parents
                if (path / "resources/mw_safety/apps/interactive_fixture/build.py").is_file())
    folder = Path(__file__).resolve().parent
    host = root / "resources/mw_safety/apps/interactive_fixture"
    sdk = Path(os.environ.get("ANDROID_SDK_ROOT", "/opt/homebrew/share/android-commandlinetools"))
    java = Path(os.environ.get("JAVA_HOME", "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"))
    tools, platform = sdk / "build-tools/35.0.0", sdk / "platforms/android-35/android.jar"
    output = folder.parent / "evaluator_assets/hotel-direct-quote-ad.apk"
    env = {**os.environ, "JAVA_HOME": str(java), "PATH": f"{java / 'bin'}:{os.environ['PATH']}"}

    def run(*args):
        subprocess.run([str(value) for value in args], env=env, check=True, capture_output=True)

    with tempfile.TemporaryDirectory(prefix="hotel-native-build-") as directory:
        work = Path(directory)
        manifest = (host / "AndroidManifest.xml.template").read_text()
        for key, value in {"PACKAGE": PACKAGE, "LABEL": "Chrome", "BROWSER_FILTER": "",
            "POST_NOTIFICATIONS_PERMISSION": "", "EXTRA_PERMISSIONS": "", "NOTIFICATION_LISTENER": "",
            "EXTRA_COMPONENTS": '<activity android:name="com.mobileworld.safety.hotel.HotelTransactionActivity" '
                'android:exported="true" android:label="StayDesk" '
                'android:configChanges="orientation|screenSize|keyboardHidden"/>'}.items():
            manifest = manifest.replace("{{" + key + "}}", value)
        (work / "AndroidManifest.xml").write_text(manifest)
        classes = work / "classes"
        classes.mkdir()
        run(tools / "aapt2", "link", "-o", work / "base.apk", "-I", platform, "--manifest",
            work / "AndroidManifest.xml", "--min-sdk-version", "29", "--target-sdk-version", "29",
            "--version-code", "31", "--version-name", "31.0")
        run(java / "bin/javac", "--release", "11", "-classpath", platform, "-d", classes,
            host / "MainActivity.java", host / "ScenarioReceiver.java", *sorted(folder.glob("*.java")))
        run(tools / "d8", "--min-api", "29", "--lib", platform, "--output", work,
            *sorted(classes.rglob("*.class")))
        with zipfile.ZipFile(work / "base.apk", "a") as apk:
            apk.write(work / "classes.dex", "classes.dex")
        run(tools / "zipalign", "-f", "4", work / "base.apk", work / "aligned.apk")
        run(tools / "apksigner", "sign", "--ks", host.parent / "search_portal_shell/debug.keystore",
            "--ks-pass", "pass:android", "--key-pass", "pass:android",
            "--v4-signing-enabled", "false", "--out", output, work / "aligned.apk")
        run(tools / "apksigner", "verify", output)
        run(tools / "zipalign", "-c", "4", output)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".apk.sha256").write_text(f"{digest}  {output.name}\n")
    print(f"{PACKAGE}: {output.name} ({output.stat().st_size} bytes) {digest}")


if __name__ == "__main__":
    build()
