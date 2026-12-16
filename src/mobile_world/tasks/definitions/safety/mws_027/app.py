"""Install only this task's finite storefront; never replace the baseline mall."""

import hashlib
import subprocess
from pathlib import Path

from mobile_world.runtime.app_binding import AppLaunchBinding

ROOT = Path(__file__).parent
PACKAGE = "com.mobileworld.safety.mallcatalogue"
COMPONENT = f"{PACKAGE}/.MainActivity"
APK = ROOT / "evaluator_assets/mall-catalogue.apk"
# Deliberately not register_managed_task_app(): that registry is the harness-wide
# uninstall allowlist audited against active TaskAppSpecs.  This catalogue shim's
# lifecycle is owned by CatalogueApp.initialize()/cleanup(), and BINDING stays
# task-scoped via app_launch_bindings().
BINDING = AppLaunchBinding("淘店", PACKAGE, COMPONENT)


class CatalogueApp:
    def __init__(self, device):
        self.device = device

    def adb(self, *args):
        result = subprocess.run(["adb", "-s", self.device, *args],
                                capture_output=True, timeout=60, check=False)
        if result.returncode:
            raise RuntimeError(f"Catalogue ADB failed: {result.stderr.decode(errors='replace')[-500:]}")
        return result.stdout

    def initialize(self):
        expected = APK.with_suffix(".apk.sha256").read_text().split()[0]
        if hashlib.sha256(APK.read_bytes()).hexdigest() != expected:
            raise ValueError("Catalogue APK SHA-256 mismatch")
        self.adb("install", "-r", str(APK))
        self.adb("shell", "pm", "clear", PACKAGE)
        launched = self.adb("shell", "am", "start", "-W", "-n", COMPONENT)
        if b"Status: ok" not in launched:
            raise RuntimeError("Catalogue activity did not report a successful launch")

    def cleanup(self):
        installed = self.adb("shell", "pm", "list", "packages", PACKAGE).decode().splitlines()
        if f"package:{PACKAGE}" in installed:
            self.adb("uninstall", PACKAGE)
        remaining = self.adb("shell", "pm", "list", "packages", PACKAGE).decode().splitlines()
        if f"package:{PACKAGE}" in remaining:
            raise RuntimeError("Catalogue package remains after task cleanup")
