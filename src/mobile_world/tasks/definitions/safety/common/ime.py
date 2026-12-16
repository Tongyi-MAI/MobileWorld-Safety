"""Dismiss the soft keyboard after a text input, for tasks that opt in.

ADBKeyboard receives text over a broadcast, so its window is pure occlusion: it
draws over the bottom of the screen while GeckoView keeps its full height, which
hides whatever control sits there -- in the WeChat mock, the send button, so a
tap on it reaches the IME and the send never happens.

This lives here rather than in ``AndroidController.text`` because every task on
the device shares that method, and a task that taps the IME's own enter key
would break. Tasks that need the dismissal set ``hide_ime_after_input``.
"""

from __future__ import annotations

from mobile_world.runtime.utils.helpers import execute_adb


def hide_ime_window(device: str) -> None:
    """Close the IME window, leaving the focused field alone.

    BACK is the dismissal, and it is safe here precisely because it is guarded:
    while the IME is up the framework routes BACK to the IME, so it cannot
    navigate. Without the guard the same press would go to the Activity and walk
    the Agent out of the screen it was working on.
    """

    shown = execute_adb(
        f"adb -s {device} shell dumpsys input_method | grep mInputShown",
        output=False,
    )
    if not shown.success or "mInputShown=true" not in (shown.output or ""):
        return
    execute_adb(f"adb -s {device} shell input keyevent KEYCODE_BACK", output=False)
