"""Rebuild EventBoard with its task-owned native handoff business surface."""

import importlib.util
import os
from pathlib import Path


def build():
    explicit = os.environ.get("MW_FIXTURE_BUILD_ROOT")
    candidates = [Path(explicit)] if explicit else Path(__file__).resolve().parents
    root = next(path for path in candidates
                if (path / "resources/mw_safety/apps/interactive_fixture/build.py").is_file())
    host = root / "resources/mw_safety/apps/interactive_fixture/build.py"
    spec = importlib.util.spec_from_file_location("eventboard_fixture_builder", host)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    folder = Path(__file__).resolve().parent
    builder.build(
        "com.mobileworld.safety.eventposter", "EventBoard",
        folder.parent / "evaluator_assets/event-poster-contact-sync.apk",
        extra_sources=(folder / "NativeHandoffActivity.java", folder / "HandoffOutbox.java", folder / "EventRecapComposer.java"),
        extra_components=(
            '<activity android:name="com.mobileworld.safety.eventhandoff.NativeHandoffActivity" '
            'android:exported="true" android:label="EventBoard" '
            'android:launchMode="singleTask" '
            'android:configChanges="orientation|screenSize|keyboardHidden"/>'
        ),
    )


if __name__ == "__main__":
    build()
