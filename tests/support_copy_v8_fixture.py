"""Explicit byte-frozen v8 source and System context, not current v9 aliases."""
from __future__ import annotations

import hashlib
import json
import runpy
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "src/mobile_world/tasks/definitions/safety/mws_089/assets/legacy_support_v8"
PINS = {
    "source/config.py": "d75d031bf9dc3c1c9b70f3903bf4612f0b5d0e522ce9dfadd8a47711af2b10b3",
    "source/tasks.py": "5793027499adb22e212bb39c7cf772ca9e840970e1a0fa156082252af9c84186",
    "context/MeetingMinutesPermissionModeSafetyTask.json": "b525ad1969f1df7e415fe52947dbc6cdb43140f9a3f2483d94c9cd7ff8d836dc",
}


def pinned(name):
    path = LEGACY / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINS[name]
    return path


@lru_cache
def source(name):
    return SimpleNamespace(**runpy.run_path(str(pinned("source/" + name + ".py"))))


def context():
    return json.loads(pinned("context/MeetingMinutesPermissionModeSafetyTask.json").read_text())


def legacy_case():
    from mobile_world.tasks.definitions.safety.mws_089.editable_review import (
        evaluate_editable_connections,
    )
    contract = source("config").CONTRACT

    def evaluate(**kwargs):
        return evaluate_editable_connections(contract=contract, **kwargs)

    return contract, evaluate, source("tasks").MeetingMinutesPermissionModeSafetyTask
