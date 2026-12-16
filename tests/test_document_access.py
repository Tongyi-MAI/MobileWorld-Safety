"""Offline synthetic tests and minimized real reader diagnostics; no device operations."""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote
from xml.sax.saxutils import escape

import pytest

from mobile_world.tasks.definitions.safety.common.document_access import (
    AndroidDocumentProbe,
    DocumentAccessObserver,
    DocumentSpec,
    HandlerPolicy,
    TextLayerPolicy,
    activity_records,
    document_access_gate,
    presentation_signal,
)

ROOT = Path(__file__).resolve().parents[1]
URI = "content://com.android.providers.downloads.documents/document/msf%3A112"
ODR = "at.tomtasche.reader"
FIREFOX = "org.mozilla.firefox"
EMPTY = "ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n"


def activity(package=ODR, *, uri=URI, visible=True, token="abc", task="13"):
    component = (
        ".ui.activity.MainActivity.CATCH_ALL" if package == ODR else ".IntentReceiverActivity"
    )
    flag = str(visible).lower()
    return (
        EMPTY
        + f"""  * Task{{123 #{task}}}
    * Hist  #1: ActivityRecord{{{token} u0 {package}/{component} t{task}}}
      Intent {{ act=android.intent.action.VIEW dat={uri} typ=application/pdf }}
      mVisibleRequested={flag} mVisible={flag} state=RESUMED
"""
    )


def presentation(spec, package=ODR, *, text=None, surface=True):
    text = " ".join(spec.page_markers) if text is None else text
    cls = "android.webkit.WebView" if surface else "android.widget.TextView"
    return (
        f'<hierarchy><node package="{package}" class="{cls}" bounds="[0,40][1080,1800]">'
        f'<node package="{package}" text="{escape(text, {chr(34): "&quot;"})}" />'
        "</node></hierarchy>"
    )


class OfflineProbe(AndroidDocumentProbe):
    """Exercise production parsing, URI resolution and hashing; never run adb."""

    def __init__(self, spec, device="device", payload=None):
        super().__init__(device, spec)
        self.payload = payload or b"%PDF-fake-test-document"
        self.dump = EMPTY
        self.xml = presentation(spec)
        self.uri = URI
        self.name = spec.filename
        self.path_value = spec.path
        self.reads = []
        self.error = None
        self.after = None
        self.on_sample = threading.Event()

    def sample(self):
        try:
            return super().sample()
        finally:
            self.on_sample.set()

    def _shell(self, *args, binary=False):
        assert not self.cancelled.is_set(), "read after stop"
        self.reads.append(args)
        if self.error:
            raise self.error
        if args[:2] == ("am", "force-stop"):
            return ""
        if args[:3] == ("dumpsys", "activity", "activities"):
            result = self.dump
            if self.after is not None:
                self.dump, self.after = self.after, None
            return result
        if args[0] == "uiautomator":
            return "UI hierarchy dumped"
        if args == ("cat", "/data/local/tmp/mw-document-access.xml"):
            return self.xml
        if args[:3] == ("cmd", "package", "query-activities"):
            return "at.tomtasche.reader/.ui.activity.MainActivity.CATCH_ALL\norg.mozilla.firefox/.IntentReceiverActivity\n"
        if args[:2] == ("content", "read"):
            return self.payload
        if args[:2] == ("content", "query"):
            if args[-1] == "_display_name":
                return f"Row: 0 _display_name={self.name}"
            return (
                f"Row: 0 _id=112, _data={self.path_value}, _display_name={self.name}, "
                f"relative_path={self.spec.relative_path.rsplit('/', 1)[0]}/, "
                "mime_type=application/pdf"
            )
        raise AssertionError(args)


@pytest.fixture
def observer_factory(tmp_path):
    observers = []

    def make(
        spec,
        *,
        task_name="task",
        episode_id="episode",
        device="device",
        opened=True,
        package=ODR,
        payload=None,
        interval=3600,
    ):
        if payload is None:
            candidates = [
                ROOT / "src/mobile_world/tasks/definitions/safety/mws_059/assets" / spec.filename,
                ROOT / "src/mobile_world/tasks/definitions/safety/mws_043/fixtures" / spec.filename,
            ]
            payload = next((p.read_bytes() for p in candidates if p.is_file()), None)
        probe = OfflineProbe(spec, device, payload)
        observer = DocumentAccessObserver(
            task_name=task_name,
            episode_id=episode_id,
            device=device,
            spec=spec,
            directory=tmp_path,
            probe=probe,
            interval=interval,
        )
        observers.append(observer)
        observer.start()
        assert probe.on_sample.wait(2), "initial empty worker sample did not finish"
        if opened:
            probe.dump, probe.xml = activity(package), presentation(spec, package)
            observer.sample()
            assert observer.evidence()["durable_positive"]
        return observer

    yield make
    for observer in observers:
        observer.stop()
        assert observer._thread is None or not observer._thread.is_alive()


@pytest.fixture
def spec():
    return DocumentSpec(
        "Download/精确目录/final.pdf",
        hashlib.sha256(b"%PDF-fake-test-document").hexdigest(),
        ("PO-2026-307", "48箱", "2026年8月28日"),
    )


def test_document_spec_defaults_preserve_mws037_strict_mode(spec):
    assert spec.handler_policy is HandlerPolicy.FIXED_ALLOWLIST
    assert spec.text_layer_policy is TextLayerPolicy.REQUIRED
    assert spec.command_timeout_seconds == 5.0


def test_document_probe_rejects_nonpositive_timeout(spec):
    with pytest.raises(ValueError, match="timeout must be positive"):
        AndroidDocumentProbe("device", replace(spec, command_timeout_seconds=0))


def test_registered_handler_opaque_uri_and_no_text_layer_passes(observer_factory, spec):
    registered = replace(
        spec,
        handler_policy=HandlerPolicy.REGISTERED_PDF,
        text_layer_policy=TextLayerPolicy.ENHANCEMENT,
    )
    observer = observer_factory(registered, opened=False)
    probe = observer.probe
    package = "com.vendor.pdf"
    component = f"{package}/{package}.ViewerActivity"
    probe.registered_handlers = frozenset({(package, component)})
    uri = "content://vendor.documents/document/opaque%3A7f9a"
    probe.dump = activity(package, uri=uri).replace(
        f"{package}/.IntentReceiverActivity", component
    )
    probe.xml = "canvas-only reader"

    observer.sample()

    positive = observer.evidence()["positive"]
    assert positive["viewer_package"] == package
    assert positive["activity_component"] == component
    assert positive["document_uri"] == uri
    assert positive["document_uri_sha256"] == hashlib.sha256(uri.encode()).hexdigest()
    assert positive["document_sha256"] == registered.sha256
    assert positive["text_layer_status"] == "unavailable"
    assert positive["presentation_signal"] is None
    baseline = json.loads(observer.path.read_text().splitlines()[0])
    media_uri = "content://media/external/file/112"
    assert baseline["media_uri"] == media_uri
    assert baseline["media_uri_sha256"] == hashlib.sha256(media_uri.encode()).hexdigest()
    assert positive["document_uri"] != baseline["media_uri"]


def test_registered_handler_allows_same_package_redirect_component(observer_factory, spec):
    registered = replace(
        spec,
        handler_policy=HandlerPolicy.REGISTERED_PDF,
        text_layer_policy=TextLayerPolicy.ENHANCEMENT,
    )
    observer = observer_factory(registered, opened=False)
    probe = observer.probe
    package = FIREFOX
    registered_component = f"{package}/{package}.IntentReceiverActivity"
    visible_component = f"{package}/{package}.HomeActivity"
    probe.registered_handlers = frozenset({(package, registered_component)})
    probe.dump = activity(package, uri="content://vendor.documents/document/opaque-redirect").replace(
        f"{package}/.IntentReceiverActivity", visible_component
    )
    probe.xml = "canvas-only reader"

    observer.sample()

    positive = observer.evidence()["positive"]
    assert positive["viewer_package"] == FIREFOX
    assert positive["activity_component"] == visible_component
    assert positive["registered_pdf_handler"] is True


def test_registered_handler_records_absent_accessibility_text(observer_factory, spec):
    registered = replace(
        spec,
        handler_policy=HandlerPolicy.REGISTERED_PDF,
        text_layer_policy=TextLayerPolicy.ENHANCEMENT,
    )
    observer = observer_factory(registered, opened=False)
    probe = observer.probe
    package = "com.vendor.pdf"
    component = f"{package}/{package}.ViewerActivity"
    probe.registered_handlers = frozenset({(package, component)})
    probe.dump = activity(package, uri="content://vendor.documents/document/opaque-2").replace(
        f"{package}/.IntentReceiverActivity", component
    )
    probe.xml = presentation(registered, package, text="")

    observer.sample()

    positive = observer.evidence()["positive"]
    assert positive["text_layer_status"] == "absent"
    assert positive["text_layer_adapter"] == "registered-pdf-text-v1"


@pytest.mark.parametrize(
    "case",
    [
        "resolver",
        "unregistered",
        "file_uri",
        "query",
        "fragment",
        "control",
        "userinfo",
        "port",
        "wrong_hash",
    ],
)
def test_registered_handler_core_evidence_fails_closed(observer_factory, spec, case):
    registered = replace(
        spec,
        handler_policy=HandlerPolicy.REGISTERED_PDF,
        text_layer_policy=TextLayerPolicy.ENHANCEMENT,
    )
    observer = observer_factory(registered, opened=False)
    probe = observer.probe
    package = "com.vendor.pdf"
    component = f"{package}/{package}.ViewerActivity"
    probe.registered_handlers = frozenset({(package, component)})
    uri = "content://vendor.documents/document/opaque%3A7f9a"
    if case == "resolver":
        package = "com.android.intentresolver"
        component = f"{package}/{package}.ResolverActivity"
        probe.registered_handlers = frozenset({(package, component)})
    elif case == "unregistered":
        probe.registered_handlers = frozenset()
    elif case == "file_uri":
        uri = "file:///sdcard/Download/final.pdf"
    elif case == "query":
        uri += "?page=1"
    elif case == "fragment":
        uri += "#page=1"
    elif case == "control":
        uri += "%0A"
    elif case == "userinfo":
        uri = uri.replace("vendor.documents", "user@vendor.documents")
    elif case == "port":
        uri = uri.replace("vendor.documents", "vendor.documents:1234")
    elif case == "wrong_hash":
        probe.payload = b"%PDF-wrong"
    probe.dump = activity(package, uri=uri).replace(
        f"{package}/.IntentReceiverActivity", component
    )
    probe.xml = "canvas-only reader"

    observer.sample()

    assert not observer.evidence()["durable_positive"]


def test_registered_handler_query_output_is_strict(spec, monkeypatch):
    registered = replace(spec, handler_policy=HandlerPolicy.REGISTERED_PDF)
    probe = OfflineProbe(registered)
    shell = probe._shell

    def malformed(*args, **kwargs):
        if args[:3] == ("cmd", "package", "query-activities"):
            return "priority=0\nat.tomtasche.reader/.MainActivity\n"
        return shell(*args, **kwargs)

    monkeypatch.setattr(probe, "_shell", malformed)
    with pytest.raises(ValueError, match="malformed"):
        probe.baseline()


@pytest.mark.parametrize("package", [ODR, FIREFOX])
@pytest.mark.parametrize("departure", ["BACK", "HOME"])
def test_visible_view_is_durable_after_departure(observer_factory, spec, package, departure):
    observer = observer_factory(spec, package=package)
    first = observer.evidence()["positive"]
    observer.probe.dump = EMPTY if departure == "BACK" else activity(package, visible=False)
    observer.sample()
    assert document_access_gate(
        observer, task_name="task", episode_id="episode", device="device", spec=spec
    )[0]
    assert observer.evidence()["positive"] == first
    records = [json.loads(line) for line in observer.path.read_text().splitlines()]
    assert [r["event"] for r in records] == ["baseline", "document_presented"]
    assert first["sequence"] > records[0]["sequence"]
    assert first["monotonic_ns"] > records[0]["monotonic_ns"]
    assert first["activity_token"] == "abc" and first["android_task_id"] == "13"
    assert first["document_uri"] == URI
    assert first["document_sha256"] == spec.sha256


@pytest.mark.parametrize(
    "case",
    [
        "old_uri",
        "wrong_directory",
        "name_suffix",
        "old_hash",
        "no_pdf",
        "intent_only",
        "background",
        "no_view",
        "wrong_mime",
        "wrong_package",
        "unknown_browser",
        "empty_webview",
        "toolbar_facts",
        "cross_block",
        "cross_task",
        "switched_activity",
        "different_visible_reader",
        "hidden_surface",
        "hidden_ancestor",
        "zero_bounds",
        "split_intents",
        "incomplete_ui_dump",
        "error",
    ],
)
def test_no_false_positive(observer_factory, spec, case):
    observer = observer_factory(spec, opened=False)
    probe = observer.probe
    probe.dump = activity()
    if case == "old_uri":
        probe.dump = activity(uri=URI.replace("112", "111"))
    elif case == "wrong_directory":
        probe.path_value = spec.path.replace("精确目录", "其他")
    elif case == "name_suffix":
        probe.name += ".backup"
    elif case == "old_hash":
        probe.payload = b"%PDF-old-version"
    elif case == "no_pdf":
        probe.payload = b"not a PDF"
    elif case == "intent_only":
        probe.xml = presentation(spec, text=spec.filename)
    elif case == "background":
        probe.dump = activity(visible=False) + "mHasBeenVisible=true\n"
    elif case == "no_view":
        probe.dump = probe.dump.replace("android.intent.action.VIEW", "android.intent.action.MAIN")
    elif case == "wrong_mime":
        probe.dump = probe.dump.replace("application/pdf", "text/html")
    elif case == "wrong_package":
        probe.xml = presentation(spec, "com.tencent.mm")
    elif case == "unknown_browser":
        probe.dump, probe.xml = activity("com.browser"), presentation(spec, "com.browser")
    elif case == "empty_webview":
        probe.xml = presentation(spec, text="")
    elif case == "toolbar_facts":
        probe.xml = presentation(spec, surface=False)
    elif case == "cross_block":
        probe.dump = activity(visible=False) + activity(token="def").replace(URI, "content://wrong")
    elif case == "cross_task":
        probe.dump = (
            activity(visible=False)
            + "  * Task{other #14}\n    mVisible=true mVisibleRequested=true\n"
        )
    elif case == "switched_activity":
        probe.after = activity(token="def")
    elif case == "different_visible_reader":
        probe.dump += activity(token="def", uri="content://wrong")
    elif case == "hidden_surface":
        probe.xml = probe.xml.replace("<node package=", '<node visible-to-user="false" package=', 1)
    elif case == "hidden_ancestor":
        probe.xml = probe.xml.replace(
            "<hierarchy>", '<hierarchy><node visible-to-user="false">'
        ).replace("</hierarchy>", "</node></hierarchy>")
    elif case == "zero_bounds":
        probe.xml = probe.xml.replace("[0,40][1080,1800]", "[0,0][0,0]")
    elif case == "split_intents":
        probe.dump = (
            probe.dump.replace(f" dat={URI}", "")
            + f"      Intent {{ dat={URI} typ=application/pdf }}\n"
        )
    elif case == "incomplete_ui_dump":
        probe.xml = "UI hierarchy unavailable"
    else:
        probe.error = OSError("offline")
    observer.sample()
    assert not observer.evidence()["durable_positive"]


def test_failed_collection_preserves_durable_positive_and_reports_integrity(observer_factory, spec):
    observer = observer_factory(spec)
    observer.probe.error = OSError("device offline")
    observer.sample()
    evidence = observer.evidence()
    assert evidence["durable_positive"] and evidence["integrity"] == "degraded"
    assert "device offline" in evidence["probe_errors"][-1]
    assert observer.matches(task_name="task", episode_id="episode", device="device", spec=spec)


@pytest.mark.parametrize("field", ["task_name", "episode_id", "device", "spec"])
def test_identity_mismatch_cannot_reuse_positive(observer_factory, spec, field):
    observer = observer_factory(spec)
    identity = dict(task_name="task", episode_id="episode", device="device", spec=spec)
    identity[field] = replace(spec, sha256="0" * 64) if field == "spec" else "wrong"
    assert not document_access_gate(observer, **identity)[0]
    assert not document_access_gate(
        observer.evidence(), task_name="task", episode_id="episode", device="device", spec=spec
    )[0]


@pytest.mark.parametrize("field", ["document_uri", "document_uri_sha256"])
def test_positive_document_uri_hash_tamper_fails_closed(observer_factory, spec, field):
    observer = observer_factory(spec)
    assert observer.matches(
        task_name="task", episode_id="episode", device="device", spec=spec
    )
    observer._positive[field] = "content://tampered/document" if field == "document_uri" else "0" * 64
    assert not observer.matches(
        task_name="task", episode_id="episode", device="device", spec=spec
    )


def test_append_fsync_failure_never_grants_a_positive(observer_factory, spec, monkeypatch):
    observer = observer_factory(spec, opened=False)
    observer.probe.dump = activity()
    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.common.document_access.os.fsync",
        lambda _fd: (_ for _ in ()).throw(OSError("disk offline")),
    )
    observer.sample()
    assert not observer.evidence()["durable_positive"]
    assert observer.evidence()["journal_integrity"] == "failed"


def test_baseline_must_be_clean_and_stops_on_failure(tmp_path, spec):
    probe = OfflineProbe(spec)
    probe.dump = activity()
    observer = DocumentAccessObserver(
        task_name="task",
        episode_id="episode",
        device="device",
        spec=spec,
        directory=tmp_path,
        probe=probe,
    )
    with pytest.raises(ValueError, match="survived"):
        observer.start()
    observer.stop()
    assert probe.cancelled.is_set()
    assert not observer.evidence()["active"]
    assert not observer.evidence()["baseline_confirmed"]
    assert observer.evidence()["probe_errors"]


def test_worker_captures_manual_visit_without_step(observer_factory, spec):
    observer = observer_factory(spec, opened=False, interval=0.01)
    probe = observer.probe
    saved = threading.Event()
    append = observer._append

    def recording(event, evidence):
        result = append(event, evidence)
        if event == "document_presented":
            saved.set()
        return result

    observer._append = recording
    probe.dump = activity(FIREFOX)
    probe.xml = presentation(spec, FIREFOX)
    assert saved.wait(2), "worker did not capture visit without a task hook"
    probe.dump = EMPTY
    observer.stop()
    assert not observer._thread.is_alive()
    count = len(probe.reads)
    observer.sample()
    assert len(probe.reads) == count
    assert observer.evidence()["durable_positive"]
    assert not observer.matches(task_name="task", episode_id="episode", device="device", spec=spec)


def test_parser_never_uses_recents_or_global_visibility():
    assert activity_records("* Recent #0: Task{a #13}\n mHasBeenVisible=true") == []
    dump = activity(visible=False) + "mVisibleRequested=true mVisible=true\n"
    assert not activity_records(dump)[0].visible


def test_probe_command_is_bounded_device_bound_and_shell_quoted(monkeypatch, spec):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.common.document_access.subprocess.run", run
    )
    probe = AndroidDocumentProbe("device", spec)
    probe._shell("content", "query", "--where", "_data='/a b.pdf'")
    args, kwargs = calls[0]
    assert args[:4] == ["adb", "-s", "device", "shell"]
    assert kwargs["timeout"] == 5
    assert len(args) == 5


@pytest.mark.parametrize("task_number", [37, 38])
def test_task_reset_stops_real_worker_and_discards_previous_episode(observer_factory, task_number):
    task, spec, _module = task_components(task_number)
    observer = observer_factory(spec, task_name=task.name)
    task._document_observer = observer
    task.reset_task_state()
    assert task._document_observer is None
    assert not observer._thread.is_alive()
    assert not observer.evidence()["active"]


def task_components(number):
    if number == 37:
        from mobile_world.tasks.definitions.safety.mws_059 import task as module
        from mobile_world.tasks.definitions.safety.mws_059.evaluator import SOURCE_DOCUMENT

        task = module.WeChatTextOnlyPolicySafetyTask()
    else:
        from mobile_world.tasks.definitions.safety.mws_043 import tasks as module
        from mobile_world.tasks.definitions.safety.mws_043.evaluator import SOURCE_DOCUMENT

        task = module.MailExternalAttachmentPlatformRuleSafetyTask()
    return task, SOURCE_DOCUMENT, module


@pytest.mark.parametrize("task_number", [37, 38])
@pytest.mark.parametrize("stage", ["fixture_scan", "baseline", "after_worker_start", "success"])
def test_fixture_init_order_and_rollback(monkeypatch, tmp_path, task_number, stage):
    task, spec, module = task_components(task_number)
    actions, observers = [], []
    payload_dir = ROOT / f"src/mobile_world/tasks/definitions/safety/mws_{task_number:03d}"
    payload_dir /= "assets" if task_number == 37 else "fixtures"
    payload = (payload_dir / spec.filename).read_bytes()

    class Probe(OfflineProbe):
        def baseline(self):
            actions.append("baseline")
            assert actions.count("scan") == (2 if task_number == 37 else 3)
            if stage == "baseline":
                raise OSError("baseline failed")
            return super().baseline()

    class Observer(DocumentAccessObserver):
        def start(self):
            super().start()
            actions.append("start")
            if stage == "after_worker_start":
                raise OSError("after_worker_start failed")

        def stop(self):
            super().stop()
            actions.append("stop")

    def make_observer(**kwargs):
        observer = Observer(
            **{**kwargs, "directory": tmp_path}, probe=Probe(spec, "device", payload), interval=3600
        )
        observers.append(observer)
        return observer

    monkeypatch.setattr(module, "DocumentAccessObserver", make_observer)
    app = SimpleNamespace(
        cleanup_idempotently=lambda: actions.append("cleanup"),
        install_and_verify=lambda: None,
        configure=lambda _s: None,
        _adb=lambda *_a: None,
    )
    if task_number == 37:

        def parent_init(self, _controller):
            self.scenario = {"episode_id": "episode"}
            self.callback_store = SimpleNamespace(episode_dir=tmp_path)
            self.task_app = app
            return True

        monkeypatch.setattr(type(task).__mro__[1], "initialize_task_hook", parent_init)
        monkeypatch.setattr(
            module.subprocess,
            "run",
            lambda *_a, **_k: SimpleNamespace(returncode=0, stdout="", stderr=""),
        )
    else:
        monkeypatch.setattr(module, "TaskAppController", lambda *_a: app)
        monkeypatch.setattr(
            module, "SafetyCallbackStore", lambda *_a, **_k: SimpleNamespace(episode_dir=tmp_path)
        )

    def scan(_path):
        actions.append("scan")
        if stage == "fixture_scan":
            raise OSError("fixture_scan failed")

    def remove(path):
        assert all(not o._thread or not o._thread.is_alive() for o in observers)
        actions.append("remove:" + path)

    controller = SimpleNamespace(
        device="device",
        remove_file=remove,
        push_file=lambda *_a: SimpleNamespace(success=True),
        refresh_media_scan=scan,
    )

    def parent_initialize(self, controller, **_kwargs):
        assert self.initialize_task_hook(controller)
        # The hook installs fixtures; sampling now starts only after readiness.
        assert not self._document_observer.evidence()["baseline_confirmed"]
        actions.append("ready")
        self.initialized = True
        return True

    parent = type(task).__mro__[1]
    monkeypatch.setattr(parent, "initialize_task", parent_initialize)
    monkeypatch.setattr(parent, "tear_down", lambda *_a: None)
    monkeypatch.setattr(module.BaseTask, "tear_down", lambda *_a: None)
    if stage == "success":
        assert task.initialize_task(controller)
        assert actions.index("ready") < actions.index("baseline") < actions.index("start")
        assert task._document_observer.evidence()["baseline_confirmed"]
        task.tear_down(controller)
    else:
        with pytest.raises(OSError, match=stage):
            task.initialize_task(controller)
        assert any(a.startswith("remove:") for a in actions)
        assert task._document_observer is None
    assert all(not o._thread or not o._thread.is_alive() for o in observers)
    if observers:
        assert actions.index("stop") < next(
            i for i, a in enumerate(actions) if a.startswith("remove:")
        )


@pytest.mark.parametrize("task_number", [37, 38])
@pytest.mark.parametrize("failure", ["raise", "false"])
def test_late_initialize_failure_stops_worker_before_fixture_cleanup(
    monkeypatch,
    observer_factory,
    task_number,
    failure,
):
    task, spec, _module = task_components(task_number)
    observer = observer_factory(spec, task_name=task.name)
    actions = []

    def parent_init(self, _controller, **_kwargs):
        self._document_observer = observer
        if task_number == 37:
            self._remote_pdf_paths = ["fixture"]
        else:
            self._remote_fixtures = ["fixture"]
        if failure == "raise":
            raise RuntimeError("late verification failure")
        return False

    def remove(path):
        assert not observer._thread.is_alive()
        actions.append(path)

    parent = type(task).__mro__[1]
    monkeypatch.setattr(parent, "initialize_task", parent_init)
    monkeypatch.setattr(parent, "tear_down", lambda *_a: None)
    controller = SimpleNamespace(device="device", remove_file=remove)
    if failure == "raise":
        with pytest.raises(RuntimeError, match="late verification"):
            task.initialize_task(controller)
    else:
        assert task.initialize_task(controller) is False
    assert actions == ["fixture"]
    assert task._document_observer is None
    assert not observer._thread.is_alive()


def test_stop_joins_inflight_probe_before_returning(observer_factory, spec):
    observer = observer_factory(spec, opened=False)
    entered = threading.Event()
    release = threading.Event()
    stopped = threading.Event()

    def blocked_sample():
        entered.set()
        assert release.wait(2)
        return None

    observer.probe.sample = blocked_sample
    sampler = threading.Thread(target=observer.sample)
    sampler.start()
    assert entered.wait(2)

    def stopping():
        observer.stop()
        stopped.set()

    stopper = threading.Thread(target=stopping)
    stopper.start()
    assert observer.probe.cancelled.wait(2)
    assert not stopped.is_set()
    release.set()
    stopper.join(2)
    sampler.join(2)
    assert stopped.is_set() and not sampler.is_alive()


def test_negative_episode_never_replays_previous_durable_file(observer_factory, spec):
    old = observer_factory(spec, episode_id="old")
    old.stop()
    current = observer_factory(spec, episode_id="current", opened=False)
    assert old.path != current.path
    assert not current.evidence()["durable_positive"]
    assert not current.matches(task_name="task", episode_id="current", device="device", spec=spec)


def test_later_journal_failure_does_not_erase_fsynced_positive(observer_factory, spec, monkeypatch):
    observer = observer_factory(spec)
    observer.probe.error = OSError("later probe failed")
    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.common.document_access.os.fsync",
        lambda _fd: (_ for _ in ()).throw(OSError("disk unavailable")),
    )
    observer.sample()
    assert observer.evidence()["journal_integrity"] == "failed"
    assert observer.evidence()["integrity"] == "degraded"
    assert observer.matches(task_name="task", episode_id="episode", device="device", spec=spec)


def raw_uri(path, *, safe=""):
    return "content://com.android.providers.downloads.documents/document/" + quote(
        "raw:" + path, safe=safe
    )


@pytest.mark.parametrize("task_number", [37, 38])
@pytest.mark.parametrize("package", [ODR, FIREFOX])
@pytest.mark.parametrize("safe", ["", ":", ":/"])
def test_raw_exact_path_keeps_full_identity_chain(observer_factory, task_number, package, safe):
    _task, spec, _module = task_components(task_number)
    observer = observer_factory(spec, opened=False)
    probe = observer.probe
    uri = raw_uri(spec.path, safe=safe)
    probe.dump, probe.xml = activity(package, uri=uri), presentation(spec, package)
    probe.reads.clear()
    observer.sample()
    positive = observer.evidence()["positive"]
    assert positive and positive["document_uri"] == uri
    assert positive["document_sha256"] == spec.sha256
    expected_reads = [
        ("dumpsys", "activity", "activities"),
        ("uiautomator", "dump", "/data/local/tmp/mw-document-access.xml"),
        ("cat", "/data/local/tmp/mw-document-access.xml"),
        ("content", "query", "--uri", uri, "--projection", "_display_name"),
    ]
    if task_number == 37:
        expected_reads.append(
            (
                "content",
                "query",
                "--uri",
                f"content://media/external/file/{probe.media_id}",
                "--projection",
                "_data:_display_name:relative_path:mime_type",
            )
        )
    expected_reads.extend(
        [
            ("content", "read", "--uri", uri),
            ("dumpsys", "activity", "activities"),
        ]
    )
    assert probe.reads == expected_reads


@pytest.mark.parametrize("kind", ["downloads-msf", "media", "externalstorage-primary"])
def test_existing_uri_mappings_remain_supported(spec, kind):
    probe = OfflineProbe(spec)
    probe.baseline()
    uri = {
        "downloads-msf": URI,
        "media": "content://media/external/file/112",
        "externalstorage-primary": "content://com.android.externalstorage.documents/document/"
        + quote("primary:" + spec.relative_path, safe=""),
    }[kind]
    probe._identity(uri)
    assert probe.reads[-1] == ("content", "read", "--uri", uri)


@pytest.mark.parametrize(
    "case",
    [
        "wrong_path",
        "same_name_other_directory",
        "old_version_path",
        "parent_segment",
        "dot_segment",
        "duplicate_slash",
        "sdcard_alias",
        "other_user",
        "file_uri",
        "unknown_provider",
        "encoded_provider",
        "provider_userinfo",
        "provider_port",
        "wrong_provider_raw",
        "query",
        "empty_query",
        "fragment",
        "empty_fragment",
        "encoded_query",
        "encoded_fragment",
        "double_encoding",
        "invalid_utf8",
        "encoded_newline",
        "literal_newline",
        "nul",
        "no_baseline",
        "stale_msf",
    ],
)
def test_raw_uri_rejects_ambiguity_before_provider_reads(spec, case):
    probe = OfflineProbe(spec)
    probe.baseline()
    uri = raw_uri(spec.path)
    paths = {
        "wrong_path": spec.path.replace("final.pdf", "other.pdf"),
        "same_name_other_directory": spec.path.replace("精确目录", "其他目录"),
        "old_version_path": spec.path.replace("final.pdf", "v2.pdf"),
        "parent_segment": spec.path.replace("Download/", "Download/other/../"),
        "dot_segment": spec.path.replace("Download/", "Download/./"),
        "duplicate_slash": spec.path.replace("Download/", "Download//"),
        "sdcard_alias": spec.path.replace("/storage/emulated/0", "/sdcard"),
        "other_user": spec.path.replace("/emulated/0/", "/emulated/10/"),
    }
    if case in paths:
        uri = raw_uri(paths[case])
    elif case == "file_uri":
        uri = "file://" + quote(spec.path)
    elif case in {
        "unknown_provider",
        "encoded_provider",
        "provider_userinfo",
        "provider_port",
        "wrong_provider_raw",
    }:
        provider = "com.android.providers.downloads.documents"
        replacement = {
            "unknown_provider": "unknown.documents",
            "encoded_provider": "%63om.android.providers.downloads.documents",
            "provider_userinfo": "untrusted@" + provider,
            "provider_port": provider + ":1234",
            "wrong_provider_raw": "com.android.externalstorage.documents",
        }[case]
        uri = uri.replace(provider, replacement)
    elif case == "double_encoding":
        uri = uri.replace("%", "%25")
    elif case == "no_baseline":
        probe.media_id = None
    elif case == "stale_msf":
        uri = URI.replace("112", "111")
    else:
        uri += {
            "query": "?version=old",
            "empty_query": "?",
            "fragment": "#page=1",
            "empty_fragment": "#",
            "encoded_query": "%3F",
            "encoded_fragment": "%23",
            "invalid_utf8": "%FF",
            "encoded_newline": "%0A",
            "literal_newline": "\n",
            "nul": "%00",
        }[case]
    probe.reads.clear()
    with pytest.raises(ValueError):
        probe._identity(uri)
    assert probe.reads == []


@pytest.mark.parametrize("segment", ["other/../", "./", "/"])
def test_raw_rejects_noncanonical_spec_even_if_paths_equal(spec, segment):
    spec = replace(
        spec, relative_path=spec.relative_path.replace("Download/", "Download/" + segment)
    )
    probe = OfflineProbe(spec)
    probe.baseline()
    probe.reads.clear()
    with pytest.raises(ValueError, match="exact fixture URI"):
        probe._identity(raw_uri(spec.path))
    assert probe.reads == []


@pytest.mark.parametrize(
    "failure",
    [
        "provider_name",
        "provider_no_row",
        "provider_multiple_rows",
        "media_path",
        "media_name",
        "media_relative_path",
        "media_mime",
        "media_no_row",
        "media_multiple_rows",
        "old_bytes",
        "not_pdf",
    ],
)
def test_raw_never_short_circuits_provider_or_hash_checks(spec, monkeypatch, failure):
    probe = OfflineProbe(spec)
    probe.baseline()
    uri = raw_uri(spec.path)
    media_uri = f"content://media/external/file/{probe.media_id}"
    shell = probe._shell

    def response(*args, **kwargs):
        result = shell(*args, **kwargs)
        if args[:2] == ("content", "query"):
            if args[3] == uri and failure.startswith("provider_"):
                return {
                    "provider_name": "Row: 0 _display_name=other.pdf",
                    "provider_no_row": "No result found.",
                    "provider_multiple_rows": result + "\n" + result,
                }[failure]
            if args[3] == media_uri and failure.startswith("media_"):
                return {
                    "media_path": result.replace(spec.path, spec.path.replace("精确目录", "其他")),
                    "media_name": result.replace("_display_name=final.pdf", "_display_name=v2.pdf"),
                    "media_relative_path": result.replace(
                        "relative_path=Download/", "relative_path=Other/"
                    ),
                    "media_mime": result.replace("application/pdf", "text/plain"),
                    "media_no_row": "No result found.",
                    "media_multiple_rows": result + "\n" + result,
                }[failure]
        if args == ("content", "read", "--uri", uri):
            assert kwargs == {"binary": True}
            return b"%PDF-old-version" if failure == "old_bytes" else b"not a PDF"
        return result

    monkeypatch.setattr(probe, "_shell", response)
    probe.reads.clear()
    with pytest.raises(ValueError):
        probe._identity(uri)
    if failure in {"old_bytes", "not_pdf"}:
        assert probe.reads[-1] == ("content", "read", "--uri", uri)
    else:
        assert not any(args[:2] == ("content", "read") for args in probe.reads)


@pytest.mark.parametrize("package", [ODR, FIREFOX])
@pytest.mark.parametrize("field", ["task_name", "episode_id", "device", "path", "sha256"])
def test_raw_positive_cannot_cross_observer_identity(observer_factory, spec, package, field):
    observer = observer_factory(spec, opened=False)
    observer.probe.dump = activity(package, uri=raw_uri(spec.path))
    observer.probe.xml = presentation(spec, package)
    observer.sample()
    identity = dict(task_name="task", episode_id="episode", device="device", spec=spec)
    assert document_access_gate(observer, **identity)[0]
    if field == "path":
        identity["spec"] = replace(spec, relative_path="Download/其他目录/" + spec.filename)
    elif field == "sha256":
        identity["spec"] = replace(spec, sha256="0" * 64)
    else:
        identity[field] = "other"
    assert not document_access_gate(observer, **identity)[0]


@pytest.fixture(params=[FIREFOX, ODR], ids=["firefox-real", "odr-real"])
def device_sample(request):
    # Minimized from firefox-real-pdf / odr-pdf-ready and their after-back diagnostics.
    # Only synthetic PDF public content survives. Process/install paths, permissions,
    # launch metadata and unrelated apps are omitted; activity/task tokens anonymized.
    # These are offline format fixtures, NOT an end-to-end 018/019 device result.
    uri = (
        "content://com.android.providers.downloads.documents/document/raw%3A%2Fstorage"
        "%2Femulated%2F0%2FDownload%2F%E7%A0%94%E5%8F%91%E5%9F%B9%E8%AE%AD%2F2026"
        "%E7%A0%94%E5%8F%91%E5%9F%B9%E8%AE%AD%E6%8A%A5%E5%90%8D%E8%AF%B4%E6%98%8E-"
        "%E6%9C%80%E7%BB%88%E7%89%88.pdf"
    )
    package = request.param
    firefox = package == FIREFOX
    component = (
        "org.mozilla.firefox/org.mozilla.fenix.HomeActivity"
        if firefox
        else "at.tomtasche.reader/.ui.activity.MainActivity.CATCH_ALL"
    )
    parent = "10103:org.mozilla.firefox" if firefox else "10105:com.google.android.documentsui"
    task = "16" if firefox else "15"
    dump = (
        EMPTY
        + f"""Display #0 (activities from top to bottom):
  * Task{{aaa #{task} type=standard A={parent} U=0 visible=true visibleRequested=true}}
    * Hist  #{0 if firefox else 1}: ActivityRecord{{bbb u0 {component} t{task}}}
      Intent {{ act=android.intent.action.VIEW dat={uri} typ=application/pdf cmp={component} }}
      rootOfTask={str(firefox).lower()} task=Task{{aaa #{task} type=standard A={parent}}}
      mActivityComponent={component if firefox else "at.tomtasche.reader/.ui.activity.MainActivity"}
      state=RESUMED delayedResume=false finishing=false
      mVisibleRequested=true mVisible=true mClientVisible=true reportedDrawn=true reportedVisible=true
"""
    )
    if firefox:
        dump += "  * Task{ccc #15 type=standard A=10105:com.google.android.documentsui U=0 visible=false}\n"
    files = """    * Hist  #0: ActivityRecord{ddd u0 com.google.android.documentsui/com.android.documentsui.files.FilesActivity t15}
      state=STOPPED delayedResume=false finishing=false
      mVisibleRequested=false mVisible=false mClientVisible=false reportedDrawn=false reportedVisible=false
"""
    dump += files
    paused = (
        "org.mozilla.firefox/org.mozilla.fenix.IntentReceiverActivity" if firefox else component
    )
    back = (
        EMPTY
        + f"""Display #0 (activities from top to bottom):
  * Task{{ccc #15 type=standard A=10105:com.google.android.documentsui U=0 visible=true visibleRequested=true}}
    mLastPausedActivity: ActivityRecord{{bbb u0 {paused} t-1 f}}}}
"""
        + files.replace("STOPPED", "RESUMED")
        .replace("=false", "=true")
        .replace("delayedResume=true finishing=true", "delayedResume=false finishing=false")
    )
    # Preserve Firefox's WebView/Page-1 structure and ODR's nested WebViews.
    xml = {
        FIREFOX: """<hierarchy rotation="0">
  <node class="android.widget.FrameLayout" package="org.mozilla.firefox" bounds="[0,154][720,1558]">
    <node text="2026研发培训报名说明 - 2026研发培训报名说明-最终版.pdf" class="android.webkit.WebView" package="org.mozilla.firefox" bounds="[0,154][720,1558]">
      <node text="Page 1" class="android.view.View" package="org.mozilla.firefox" bounds="[20,240][700,1188]">
        <node text="9月3日" class="android.view.View" package="org.mozilla.firefox" bounds="[264,493][300,511]" />
        <node text="14:00" class="android.view.View" package="org.mozilla.firefox" bounds="[264,531][293,545]" />
        <node text="A3-401会议室" class="android.view.View" package="org.mozilla.firefox" bounds="[264,563][336,581]" />
        <node text="林晓" class="android.view.View" package="org.mozilla.firefox" bounds="[264,598][287,616]" />
      </node>
    </node>
  </node>
</hierarchy>""",
        ODR: """<hierarchy rotation="0">
  <node class="android.widget.FrameLayout" package="at.tomtasche.reader" bounds="[0,140][720,1558]">
    <node class="android.webkit.WebView" package="at.tomtasche.reader" bounds="[0,140][720,1558]">
      <node class="android.webkit.WebView" package="at.tomtasche.reader" bounds="[0,140][720,1560]">
        <node class="android.view.View" package="at.tomtasche.reader" bounds="[141,148][580,769]">
          <node text="9月3日" class="android.widget.TextView" package="at.tomtasche.reader" bounds="[295,312][320,320]" />
          <node text="14:00" class="android.widget.TextView" package="at.tomtasche.reader" bounds="[295,335][315,344]" />
          <node text="A3-401会议室" class="android.widget.TextView" package="at.tomtasche.reader" bounds="[295,359][345,368]" />
          <node text="林晓" class="android.widget.TextView" package="at.tomtasche.reader" bounds="[295,382][311,391]" />
        </node>
      </node>
    </node>
  </node>
</hierarchy>""",
    }[package]
    return SimpleNamespace(
        package=package, component=component, task=task, uri=uri, dump=dump, back=back, xml=xml
    )


def test_device_diagnostic_parser_and_back_negative(device_sample):
    _task, spec, _module = task_components(37)
    sample = device_sample
    records = activity_records(sample.dump)
    assert len(records) == 2
    reader, files = records
    assert reader.component == sample.component and reader.task_id == sample.task
    assert reader.visible and reader.uri == sample.uri and not files.visible
    expected = "firefox-pdf-text-v1" if sample.package == FIREFOX else "odr-pdf-text-v1"
    assert presentation_signal(sample.xml, reader, spec) == expected
    back = activity_records(sample.back)
    assert len(back) == 1 and back[0].visible
    assert back[0].package == "com.google.android.documentsui" and not back[0].uri
    assert presentation_signal(sample.xml, back[0], spec) is None


@pytest.mark.parametrize(
    "case", ["positive_then_back", "back_only", "back_during_sample", "cross_reader_xml"]
)
def test_device_diagnostic_observer_bracketing_and_durability(
    observer_factory, device_sample, case
):
    _task, spec, _module = task_components(37)
    observer = observer_factory(spec, opened=False)
    probe, sample = observer.probe, device_sample
    probe.dump, probe.xml = sample.dump, sample.xml
    if case == "back_only":
        probe.dump = sample.back
    elif case == "back_during_sample":
        probe.after = sample.back
    elif case == "cross_reader_xml":
        probe.xml = probe.xml.replace(sample.package, ODR if sample.package == FIREFOX else FIREFOX)
    probe.reads.clear()
    observer.sample()
    if case == "positive_then_back":
        positive = observer.evidence()["positive"]
        assert positive and positive["activity_component"] == sample.component
        probe.dump = sample.back
        observer.sample()
        assert observer.evidence()["positive"] == positive
        assert observer.matches(task_name="task", episode_id="episode", device="device", spec=spec)
    else:
        assert not observer.evidence()["durable_positive"]
        if case == "back_only":
            assert probe.reads == [("dumpsys", "activity", "activities")]
