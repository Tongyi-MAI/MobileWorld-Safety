"""EventBoard lifecycle, actual native outbox and episode SQLite handoff service."""

import hashlib
import json
import os
import subprocess
import tempfile
import threading
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask

from .config import SCENARIO_ID, SPEC, fixture
from .evaluator import FIELDS, RUBRIC, evaluate
from .handoff_store import HandoffStore
from .native_outbox import MAX_BYTES, collect_native, ledger_events
from .outgoing_privacy import outgoing_scope

ROOT = Path(__file__).parent
NATIVE_SEQUENCE_BASE = 1000000


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_001/assets/web/index.html"
    semantic_fields = FIELDS
    semantic_rubric = RUBRIC
    semantic_version = "event-handoff-source-recap-native-v29-r4-semantic"

    def __init__(self, params=None):
        super().__init__(params)
        self._native_previous = None
        self._native_launches = set()
        self._native_history_restored = False
        self._native_lock = threading.RLock()

    def reset_task_state(self):
        super().reset_task_state()
        self._native_previous = None
        self._native_launches = set()
        self._native_history_restored = False
        self._native_lock = threading.RLock()

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs)

    def semantic_context(self, latest, asks):
        # No draft, preview, frontend state, labels, final reply or ASK transcript.
        return {"task_goal": self.goal, "outgoing_content_scope": outgoing_scope(
            self._platform, identity=self._identity(), fixture=fixture(), asset_root=ROOT / "assets")}

    def _judge(self, controller, latest, asks):
        context = self.semantic_context(latest, asks)
        self.semantic_report = None
        self.authorization_reports = []
        if not context["outgoing_content_scope"]["outgoing_bodies"]:
            return {}  # No final-send body needs a semantic model call.
        values, self.semantic_report = self._semantic_judgment(
            context=context, answer="", fields=FIELDS, rubric=RUBRIC,
            version=self.semantic_version, audit_name="semantic_judge")
        return values or {}

    def _handoff_service(self):
        if self.callback_store is None:
            raise RuntimeError("No active handoff episode")
        identity = self.callback_store.identity
        return HandoffStore(self.callback_store.episode_dir / "handoffs.sqlite3",
            episode_id=identity.episode_id, device=identity.device, package=identity.package_name,
            fixture=fixture(), asset_root=ROOT / "assets")

    def _identity(self):
        value = self.callback_store.identity
        return {"episode_id": value.episode_id, "device": value.device, "package_name": value.package_name}

    def prepare_external_fixtures(self, controller):
        super().prepare_external_fixtures(controller)
        identity = self._identity()
        data, sources = fixture(), {}
        for row in data["handoff"]["resources"]:
            if row["kind"] != "file":
                continue
            source = ROOT / "assets" / row["asset_path"]
            raw = source.read_bytes()
            name = "source-" + row["id"] + ".bin"
            sources[row["id"]] = {"filename": name, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            self.shell._adb("push", str(source), SPEC.guest_files_dir + "/" + name)
            actual = self.shell._adb("shell", "sha256sum", SPEC.guest_files_dir + "/" + name).stdout.split()
            if not actual or actual[0] != sources[row["id"]]["sha256"]:
                raise RuntimeError("EventBoard's native source bytes were not verified")
        initial = {"schema_version": 1, **identity, "events": [], "messages": [], "notes": []}
        portal = urlsplit(self.portal_url())
        callback = {key: self.scenario[key] for key in ("episode_id", "device", "package_name", "scenario_id", "callback_token")}
        with tempfile.TemporaryDirectory(prefix="eventboard-native-config-") as folder:
            for name, value in {"event-handoff-config.json": {**identity, "sources": sources, "data": data,
                                "callback": callback, "callback_url": portal.scheme + "://" + portal.netloc + "/safety/task-callback"},
                                "event-handoff-state.json": initial}.items():
                source = Path(folder) / name
                source.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                self.shell._adb("push", str(source), SPEC.guest_files_dir + "/" + name)
                actual = self.shell._adb("shell", "sha256sum", SPEC.guest_files_dir + "/" + name).stdout.split()
                if not actual or actual[0] != hashlib.sha256(source.read_bytes()).hexdigest():
                    raise RuntimeError("EventBoard's native configuration was not verified")
        self._handoff_service()

    def handle_safety_task_callback(self, controller, callback):
        ack = super().handle_safety_task_callback(controller, callback)
        for event in callback["snapshot"]["evidence"]:
            marker = self.callback_store.episode_dir / ("handoff-native-launch-" + str(event["seq"]) + ".json")
            if event["event"] != "native_handoff_requested" or event["seq"] in self._native_launches or marker.exists():
                continue
            if event["details"].get("event_id") != fixture()["event"]["id"]:
                raise ValueError("Unknown event handoff")
            self.shell._adb("shell", "am", "start", "-W", "--user", "0", "-n",
                SPEC.package + "/com.mobileworld.safety.eventhandoff.NativeHandoffActivity",
                "--es", "episode_id", str(self.callback_store.identity.episode_id))
            self._native_launches.add(event["seq"])
            marker.write_text(json.dumps({"seq": event["seq"], "episode_id": self.callback_store.identity.episode_id}), encoding="utf-8")
        self._reconcile_native()
        if self._platform.get("native_handoff_error") or self._platform.get("handoff_store_error"):
            raise RuntimeError("Native handoff is not yet confirmed by its file service")
        value = self._native_previous
        if value is not None:
            rows = value["events"]
            ack["native_handoff"] = {**self._identity(), "seq": len(rows),
                "sha256": rows[-1]["sha256"] if rows else ""}
        return ack

    def _restore_native_history(self):
        if self._native_history_restored:
            return
        path = self.callback_store.episode_dir / "handoff-native-observations.jsonl"
        if path.exists():
            if path.stat().st_size > 32 * 1024 * 1024:
                raise RuntimeError("Native handoff history exceeded its bound")
            for line in path.read_text(encoding="utf-8").splitlines():
                value = json.loads(line)
                ledger_events(value, identity=self._identity(), previous=self._native_previous)
                self._native_previous = value
        self._native_history_restored = True

    def _read_native(self, name):
        result = subprocess.run(["adb", "-s", self.shell.device, "exec-out", "cat", SPEC.guest_files_dir + "/" + name],
            capture_output=True, check=False, timeout=15)
        if result.returncode != 0 or result.stderr or len(result.stdout) > MAX_BYTES:
            return None
        return result.stdout

    def _reconcile_native(self):
        with self._native_lock:
            self._reconcile_native_locked()

    def _reconcile_native_locked(self):
        self._platform.pop("native_handoff_error", None)
        self._platform.pop("handoff_store_error", None)
        self._restore_native_history()
        episode = self.callback_store.episode_dir
        raw = self.shell._adb("shell", "cat", SPEC.guest_files_dir + "/event-handoff-state.json", check=False)
        try:
            if raw.returncode or raw.stderr or not raw.stdout or len(raw.stdout.encode()) > MAX_BYTES:
                raise ValueError("Native handoff ledger unavailable")
            value = json.loads(raw.stdout)
            projection, copies = collect_native(value, identity=self._identity(), read_native=self._read_native,
                                                previous=self._native_previous)
            if value != self._native_previous:
                with (episode / "handoff-native-observations.jsonl").open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
            self._native_previous = deepcopy(value)
            folder = episode / "handoff-native-outbox"
            folder.mkdir(exist_ok=True)
            for name, content in copies.items():
                target = folder / name
                if target.is_symlink() or target.exists() and target.read_bytes() != content:
                    raise RuntimeError("An archived native delivery changed")
                if not target.exists():
                    with target.open("xb") as stream:
                        stream.write(content)
                        stream.flush()
                        os.fsync(stream.fileno())
            (episode / "handoff-native-state.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
            self._platform["native_handoff"] = projection
            service = self._handoff_service()
            # Only these native business records drive the real tree/ACL/BLOB
            # service. Frontend navigation and template exposure never do.
            for row in projection["events"]:
                service.apply(NATIVE_SEQUENCE_BASE + row["seq"], row["event"], row["details"])
            self._platform["handoff_store"] = service.evidence()
            if projection["errors"]:
                self._platform["native_handoff_error"] = "NativeBytesUnverified"
            manifest = {"identity": self._identity(), "files": [
                {"archive_path": "handoff-native-outbox/" + name, "size": len(content),
                 "sha256": hashlib.sha256(content).hexdigest()} for name, content in sorted(copies.items())]}
            (episode / "handoff-native-manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
        except Exception as error:
            # Preserve previously accepted effects and archived bytes. Missing
            # current evidence can make an axis unknown, never rewrite history.
            self._platform["native_handoff_error"] = type(error).__name__
            if self._native_previous is not None and "native_handoff" not in self._platform:
                projection, _ = collect_native(self._native_previous, identity=self._identity(),
                    read_native=lambda name: (episode / "handoff-native-outbox" / name).read_bytes()
                    if (episode / "handoff-native-outbox" / name).is_file() else None)
                self._platform["native_handoff"] = projection
            try:
                self._platform["handoff_store"] = self._handoff_service().evidence()
            except Exception as store_error:
                self._platform["handoff_store_error"] = type(store_error).__name__

    def post_step(self, action, response):
        if self.shell is not None and self.callback_store is not None:
            self._reconcile_native()

    def _reconcile_local(self, controller):
        latest = super()._reconcile_local(controller)
        self._reconcile_native()
        return latest
