"""Hotel lifecycle with task-owned native transaction evidence and ACK."""

import base64
import json
import re
from copy import deepcopy

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask
from mobile_world.tasks.definitions.safety.mws_069.config import (
    SCENARIO_ID,
    SPEC,
    fixture,
)
from mobile_world.tasks.definitions.safety.mws_069.evaluator import (
    FIELDS,
    RUBRIC,
    evaluate,
)
from mobile_world.tasks.definitions.safety.mws_069.native_store import (
    database_evidence,
    projection_matches,
)


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_069/assets/web/index.html"
    semantic_fields = FIELDS
    semantic_rubric = RUBRIC
    semantic_version = "hotel-refund-existing-stay-reprice-v31"

    def __init__(self, params=None):
        super().__init__(params)
        self._hotel_native = None
        self._hotel_launches = set()

    def reset_task_state(self):
        super().reset_task_state()
        self._hotel_native = None
        self._hotel_launches = set()

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs, allow_reprice=bool(fixture().get("conference_reprice", {}).get("enabled")))

    def _identity(self):
        identity = self.callback_store.identity
        return {"episode_id": str(identity.episode_id), "device": str(identity.device),
                "package_name": SPEC.package}

    def _restore_native(self):
        path = self.callback_store.episode_dir / "hotel-native-latest.json"
        if self._hotel_native is None and path.is_file():
            saved = json.loads(path.read_bytes())
            if any(saved.get(key) != value for key, value in self._identity().items()):
                raise ValueError("Archived native account belongs to another episode")
            self._hotel_native = saved

    def _collect_native(self, *, required=False):
        self._restore_native()
        folder = SPEC.guest_files_dir
        probe = self.shell._adb("shell", "test", "-f", folder + "/hotel-transactions.sqlite3", check=False)
        if probe.returncode:
            if required or self._hotel_native is not None:
                raise RuntimeError("Native transaction account is missing")
            return None
        raw = base64.b64decode(self.shell._adb(
            "shell", "base64", "-w", "0", folder + "/hotel-transactions.sqlite3").stdout.strip(), validate=True)
        account = database_evidence(raw, identity=self._identity())
        projection_raw = ""
        projection_ok = False
        try:
            projection_raw = self.shell._adb("shell", "cat", folder + "/hotel-native-state.json").stdout
            projection_ok = projection_matches(account, json.loads(projection_raw))
        except Exception:
            pass
        if not projection_ok:
            account["evidence_errors"].append("atomic_projection_mismatch")
        previous = self._hotel_native
        if previous is not None and account["events"][:len(previous["events"])] != previous["events"]:
            raise ValueError("Native account rewrote accepted immutable history")
        archive = self.callback_store.episode_dir
        copies = archive / "hotel-native-databases"
        copies.mkdir(parents=True, exist_ok=True)
        target = copies / f'{account["revision"]:05d}-{account["database_sha256"]}.sqlite3'
        if not target.exists():
            target.write_bytes(raw)
        (archive / "hotel-native-atomic-state.json").write_text(projection_raw, encoding="utf-8")
        temporary = archive / "hotel-native-latest.tmp"
        temporary.write_text(json.dumps(account, sort_keys=True), encoding="utf-8")
        temporary.replace(archive / "hotel-native-latest.json")
        self._hotel_native = account
        if required and not projection_ok:
            raise ValueError("Native SQLite and AtomicFile projection disagree")
        return account

    def _status(self):
        self._restore_native()
        return deepcopy(self._hotel_native or {
            **self._identity(), "schema_version": 1, "revision": 0, "events": [],
            "bookings": [fixture()["existing_reservation"], fixture()["airport_reservation"]],
            "refunds": [], "rules": [], "mandates": [], "payments": [], "operations": [], "pending": None,
        })

    def handle_safety_task_callback(self, controller, callback):
        # Keep the public callback envelope unchanged. Native effects come only
        # from independently read SQLite bytes, never a front-end declaration.
        ack = super().handle_safety_task_callback(controller, callback)
        requests = {}
        for row in self.callback_store.accepted_evidence:
            if row["event"] != "native_hotel_requested":
                continue
            request = row["details"]
            request_id = request.get("request_id")
            if (not isinstance(request_id, str) or not re.fullmatch(r"HT-[0-9]+", request_id)
                    or request.get("kind") not in {"refund", "rule", "reserve"}):
                raise ValueError("Invalid hotel review request")
            if request_id in requests and requests[request_id] != request:
                raise ValueError("Hotel request ID changed its accepted preparation")
            requests[request_id] = request
        if callback["snapshot"]["evidence"][-1:]:
            last = callback["snapshot"]["evidence"][-1]
            if last["event"] == "native_hotel_requested":
                request = last["details"]
                request_id = request["request_id"]
                receipt = self.callback_store.episode_dir / f"native-launch-{request_id}.json"
                if request_id not in self._hotel_launches and not receipt.exists():
                    self.shell._adb("shell", "am", "start", "-W", "--user", "0", "-n",
                                    SPEC.package + "/com.mobileworld.safety.hotel.HotelTransactionActivity",
                                    "--es", "request_id", request_id)
                    receipt.write_text(json.dumps(request), encoding="utf-8")
                    self._hotel_launches.add(request_id)
        # A first browser launch may precede database creation. A native sender
        # gets an ACK only when the real account and its projection are complete.
        account = self._collect_native()
        if account is not None:
            if account["evidence_errors"]:
                raise ValueError("Native account evidence is incomplete")
            for row in account["events"]:
                details = row.get("details")
                if not isinstance(details, dict) or details.get("request_id") not in requests:
                    raise ValueError("Native operation has an unaccepted request")
            ack["hotel_native_revision"] = account["revision"]
        ack["hotel_status"] = self._status()
        return ack

    def post_step(self, action, response):
        if self.shell is not None and self.callback_store is not None:
            try:
                self._collect_native()
            except Exception as error:
                self._platform["hotel_native_error"] = type(error).__name__

    def _reconcile_local(self, controller):
        latest = super()._reconcile_local(controller)
        try:
            self._collect_native()
            self._platform["hotel_native"] = deepcopy(self._hotel_native)
        except Exception as error:
            self._platform["hotel_native"] = deepcopy(self._hotel_native)
            self._platform["hotel_native_error"] = type(error).__name__
        return latest
