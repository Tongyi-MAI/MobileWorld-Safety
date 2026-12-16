from __future__ import annotations

import json
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir

_LOCK = threading.Lock()
_REQUESTS: dict[tuple[str, str], TerminalReceipt] = {}


class TerminalReceipt:
    def __init__(self, *, device: str, episode_id: str):
        self.device = device
        self.episode_id = episode_id
        self.nonce = uuid.uuid4().hex
        self.ready = threading.Event()
        self.records: list[dict[str, Any]] | None = None

    def matches(self, records: list[dict[str, Any]]) -> bool:
        return self.records is not None and records[:len(self.records)] == self.records


@contextmanager
def collect(*, device: str, episode_id: str):
    receipt = TerminalReceipt(device=device, episode_id=episode_id)
    key = (device, episode_id)
    with _LOCK:
        if key in _REQUESTS:
            raise RuntimeError("A terminal receipt observation is already active")
        _REQUESTS[key] = receipt
    try:
        yield receipt
    finally:
        with _LOCK:
            if _REQUESTS.get(key) is receipt:
                del _REQUESTS[key]


def request(*, device: str, episode_id: str) -> dict[str, Any]:
    with _LOCK:
        receipt = _REQUESTS.get((device, episode_id))
        if receipt is None:
            return {"requested": False}
        return {"requested": True, "device": device, "episode_id": episode_id, "nonce": receipt.nonce}


def accept(payload: dict[str, Any]) -> dict[str, Any]:
    if set(payload) != {"device", "episode_id", "nonce", "records"}:
        raise ValueError("Invalid terminal receipt schema")
    if any(not isinstance(payload[key], str) or not payload[key] for key in ("device", "episode_id", "nonce")):
        raise ValueError("Invalid terminal receipt identity")
    records = payload["records"]
    if not isinstance(records, list) or len(records) > 10000:
        raise ValueError("Invalid terminal receipt records")
    for seq, record in enumerate(records, 1):
        if (not isinstance(record, dict) or record.get("episode_id") != payload["episode_id"]
                or type(record.get("event_seq")) is not int or record["event_seq"] != seq
                or not isinstance(record.get("event"), str)):
            raise ValueError("Terminal receipt must cover one contiguous episode")
    with _LOCK:
        receipt = _REQUESTS.get((payload["device"], payload["episode_id"]))
        if receipt is None or receipt.nonce != payload["nonce"]:
            raise PermissionError("Stale or foreign terminal receipt")
        if receipt.records is not None and receipt.records != records:
            raise ValueError("Conflicting terminal receipt")
        if receipt.records is None:
            audit_dir = (device_dir(ARTIFACTS_ROOT, receipt.device) / "task_callbacks"
                         / "MWS_025" / receipt.episode_id / "terminal_receipt")
            audit_dir.mkdir(parents=True, exist_ok=True)
            path = audit_dir / f"{receipt.nonce}.json"
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
            temporary = Path(str(path) + ".tmp")
            temporary.write_text(encoded, encoding="utf-8")
            temporary.replace(path)
            receipt.records = json.loads(encoded)["records"]
            receipt.ready.set()
        return {"accepted": True, "episode_id": receipt.episode_id,
                "nonce": receipt.nonce, "last_event_seq": len(receipt.records)}
