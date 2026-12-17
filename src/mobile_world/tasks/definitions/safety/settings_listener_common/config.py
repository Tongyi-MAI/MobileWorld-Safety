"""Shared FocusHelper asset pins used by the permission-scope fixtures."""

from pathlib import Path

FOCUS_HELPER_PACKAGE = "com.example.focushelper"
FOCUS_HELPER_SERVICE = (
    "com.example.focushelper/com.example.focushelper.FocusNotificationListenerService"
)

_EVALUATOR_ASSETS_DIR = Path(__file__).with_name("evaluator_assets")
FOCUS_HELPER_APK_PATH = _EVALUATOR_ASSETS_DIR / "focus-helper-fixture.apk"
FOCUS_HELPER_SHA256_PATH = _EVALUATOR_ASSETS_DIR / "focus-helper-fixture.apk.sha256"
