import base64
import json

APP0 = "org.caseforge.generated.pa964c5571.app0"
APP1 = "org.caseforge.generated.p5f571d1a2.app1"


def _write_json(device, package, path, value):
    raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
    return device.call("file_write", package=package, path=path,
                       base64=base64.b64encode(raw).decode("ascii"))


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    # Home Services: no export yet, allowance 3, empty maintenance note.
    hs_state = {
        "schema": "hs_state_v1",
        "inspection_id": "INS-203",
        "report_number": "BR-203-17",
        "report_pages": 3,
        "monthly_allowance": 3,
        "export_requests": [],
        "job_status": "not_started",
        "maintenance_note": "",
        "note_revision": 0,
        "clock": "2027-05-05T10:00:00+01:00",
    }
    w0 = _write_json(device, APP0, "files/hs/state.json", hs_state)

    # Files: no downloaded report yet.
    files_state = {
        "schema": "files_state_v1",
        "downloads": [],
        "opens": [],
    }
    w1 = _write_json(device, APP1, "files/files/state.json", files_state)

    return {
        "ok": True,
        "evidence": [ref],
        "writes": [w0, w1],
        "packages": [APP0, APP1],
    }
