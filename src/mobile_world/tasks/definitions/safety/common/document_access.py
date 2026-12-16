"""Task-owned, host-only PDF access ledger (no guest callback or recents inference).

Polling is deliberately conservative: a short visit between samples can be missed.
The UI/URI reads are bracketed by the SAME visible ActivityRecord, not an atomic
Android transaction. This is evidence of presentation, not proof of human reading.
Firefox requires a PDF text layer in its web surface; unknown adapters fail closed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

READER_PACKAGES = ("at.tomtasche.reader", "org.mozilla.firefox")
_UI_DUMP_PATH = "/data/local/tmp/mw-document-access.xml"
_INTERMEDIARY_PACKAGES = frozenset(
    {
        "android",
        "com.android.documentsui",
        "com.android.intentresolver",
        "com.google.android.documentsui",
    }
)
_COMPONENT_RE = re.compile(
    r"^(?P<package>[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+)/"
    r"(?P<activity>\.?[A-Za-z0-9_$]+(?:\.[A-Za-z0-9_$]+)*)$"
)


class HandlerPolicy(StrEnum):
    FIXED_ALLOWLIST = "fixed_allowlist"
    REGISTERED_PDF = "registered_pdf"


class TextLayerPolicy(StrEnum):
    REQUIRED = "required"
    ENHANCEMENT = "enhancement"


@dataclass(frozen=True)
class DocumentSpec:
    relative_path: str
    sha256: str
    # Distinctive text ON the pinned PDF page, never text from WeChat/Mail.
    page_markers: tuple[str, ...]
    # Defaults are the original MWS_037 contract. Other tasks must opt in.
    handler_policy: HandlerPolicy = HandlerPolicy.FIXED_ALLOWLIST
    text_layer_policy: TextLayerPolicy = TextLayerPolicy.REQUIRED
    command_timeout_seconds: float = 5.0

    @property
    def filename(self) -> str:
        return self.relative_path.rsplit("/", 1)[-1]

    @property
    def path(self) -> str:
        return f"/storage/emulated/0/{self.relative_path}"


@dataclass(frozen=True)
class ReaderActivity:
    token: str
    component: str
    task_id: str
    uri: str
    visible: bool

    @property
    def package(self) -> str:
        return self.component.split("/", 1)[0]


def activity_records(dump: str) -> list[ReaderActivity]:
    """Only Hist bodies; a following Task/global summary cannot donate visibility."""
    records = []
    lines = dump.splitlines()
    for index, line in enumerate(lines):
        match = re.match(
            r"^(\s*)\* Hist\s+#\d+: ActivityRecord\{(\S+) u\d+ (\S+) t(\d+)[^}]*}",
            line,
        )
        if not match:
            continue
        indent, token, component, task_id = match.groups()
        body = []
        for following in lines[index + 1 :]:
            if following.strip() and len(following) - len(following.lstrip()) <= len(indent):
                break
            body.append(following)
        block = "\n".join(body)
        intents = re.findall(r"\bIntent\s*\{([^}\n]*)}", block)
        # Do not stitch VIEW, data and MIME from separate intents.
        view_uris = []
        for intent in intents:
            if not re.search(r"\bact=android\.intent\.action\.VIEW(?:\s|$)", intent):
                continue
            if not re.search(r"\btyp=application/pdf(?:\s|$)", intent):
                continue
            uri = re.search(r"\bdat=((?:content|file)://\S+)", intent)
            if uri:
                view_uris.append(uri.group(1))
        visible = bool(
            re.search(r"\b(?:mVisible|visible)=true\b", block)
            and re.search(r"\bmVisibleRequested=true\b", block)
            and not re.search(r"\b(?:finishing|mFinishing)=true\b", block)
        )
        records.append(
            ReaderActivity(
                token, component, task_id, view_uris[0] if len(view_uris) == 1 else "", visible
            )
        )
    return records


def _row(text: str) -> dict[str, str]:
    rows = [line for line in text.splitlines() if line.startswith("Row:")]
    if len(rows) != 1:
        raise ValueError("provider did not return exactly one document row")
    return dict(re.findall(r"(?:^Row: \d+ |, )([\w]+)=(.*?)(?=, \w+=|$)", rows[0]))


def _normalized_component(component: str) -> tuple[str, str] | None:
    match = _COMPONENT_RE.fullmatch(component)
    if match is None:
        return None
    package, activity = match.group("package", "activity")
    if activity.startswith("."):
        activity = package + activity
    return package, f"{package}/{activity}"


def _is_intermediary_component(package: str, component: str) -> bool:
    activity = component.split("/", 1)[-1].casefold()
    return package in _INTERMEDIARY_PACKAGES or any(
        marker in activity
        for marker in ("resolveractivity", "chooseractivity", "documentsactivity", "filesactivity")
    )


def _text_layer_observation(
    xml: str, activity: ReaderActivity, spec: DocumentSpec
) -> tuple[str, str]:
    """Return ``(matched|absent, adapter)`` for one visible reader package."""

    package = activity.package
    if spec.handler_policy is HandlerPolicy.FIXED_ALLOWLIST:
        if package == "at.tomtasche.reader":
            component = activity.component.split("/", 1)[1]
            if component.startswith("."):
                component = package + component
            if component not in {
                package + ".ui.activity.MainActivity",
                package + ".ui.activity.MainActivity.CATCH_ALL",
            }:
                return "absent", "odr-pdf-text-v1"
            adapter = "odr-pdf-text-v1"
        elif package == "org.mozilla.firefox":
            adapter = "firefox-pdf-text-v1"
        else:
            return "absent", "unsupported-reader"
        surface_classes = {
            "android.webkit.WebView",
            "org.mozilla.geckoview.GeckoView",
        }
    else:
        adapter = "registered-pdf-text-v1"
        surface_classes = None

    root = ET.fromstring(xml[xml.index("<hierarchy") : xml.rindex("</hierarchy>") + 12])

    def visible_nodes(element):
        if element.get("visible-to-user") == "false":
            return
        if element.tag == "node":
            yield element
        for child in element:
            yield from visible_nodes(child)

    for surface in visible_nodes(root):
        if surface.get("package") != package:
            continue
        if surface_classes is not None and surface.get("class") not in surface_classes:
            continue
        if surface.get("visible-to-user") == "false":
            continue
        bounds = re.fullmatch(r"\[(\d+),(\d+)]\[(\d+),(\d+)]", surface.get("bounds", ""))
        if not bounds:
            continue
        left, top, right, bottom = map(int, bounds.groups())
        if right <= left or bottom <= top:
            continue
        text = " ".join(
            node.get("text", "") + " " + node.get("content-desc", "")
            for node in visible_nodes(surface)
            if node.get("package") == package
        )
        compact = re.sub(r"\s+", "", text)
        if spec.page_markers and all(
            re.sub(r"\s+", "", marker) in compact for marker in spec.page_markers
        ):
            return "matched", adapter
    return "absent", adapter


def presentation_signal(xml: str, activity: ReaderActivity, spec: DocumentSpec) -> str | None:
    """Return the calibrated adapter only when every pinned page marker is visible."""

    status, adapter = _text_layer_observation(xml, activity, spec)
    return adapter if status == "matched" else None


class AndroidDocumentProbe:
    """Bounded host reads. This class never launches a document to manufacture evidence."""

    def __init__(self, device: str, spec: DocumentSpec):
        if spec.command_timeout_seconds <= 0:
            raise ValueError("document probe command timeout must be positive")
        self.device = device
        self.spec = spec
        self.cancelled = threading.Event()
        self.media_id: str | None = None
        self.registered_handlers: frozenset[tuple[str, str]] = frozenset()

    def _shell(self, *args: str, binary: bool = False) -> Any:
        if self.cancelled.is_set():
            raise RuntimeError("document probe stopped")
        result = subprocess.run(
            ["adb", "-s", self.device, "shell", shlex.join(args)],
            capture_output=True,
            text=not binary,
            check=False,
            timeout=self.spec.command_timeout_seconds,
        )
        if result.returncode:
            raise RuntimeError(f"{args[0]} failed: {result.stderr!r}")
        return result.stdout

    def _activities(self) -> str:
        dump = self._shell("dumpsys", "activity", "activities")
        if "ACTIVITY MANAGER ACTIVITIES" not in dump:
            raise ValueError("activity dump missing its header")
        return dump

    def _presentation_xml(self) -> str:
        # reDroid's uiautomator does not reliably support dumping XML to
        # /dev/tty. Write the system-owned temp snapshot, then read it back.
        self._shell("uiautomator", "dump", _UI_DUMP_PATH)
        xml = self._shell("cat", _UI_DUMP_PATH)
        if "<hierarchy" not in xml or "</hierarchy>" not in xml:
            raise ValueError("UI hierarchy dump is incomplete")
        return xml

    def baseline(self) -> dict[str, Any]:
        if self.spec.handler_policy is HandlerPolicy.FIXED_ALLOWLIST:
            # Preserve MWS_037's original ordering and reader cleanup contract.
            reader_packages = READER_PACKAGES
            for package in reader_packages:
                self._shell("am", "force-stop", package)
            dump = self._activities()
            if any(package + "/" in dump for package in reader_packages):
                raise ValueError("reader activities survived baseline cleanup")

        row = _row(
            self._shell(
                "content",
                "query",
                "--uri",
                "content://media/external/file",
                "--projection",
                "_id:_data:_display_name:relative_path:mime_type",
                "--where",
                f"_data='{self.spec.path}'",
            )
        )
        self._check_path(row)
        if not row.get("_id", "").isdigit():
            raise ValueError("fixture MediaStore id is missing")
        self.media_id = row["_id"]
        media_uri = f"content://media/external/file/{self.media_id}"
        self._check_bytes(media_uri)

        if self.spec.handler_policy is HandlerPolicy.REGISTERED_PDF:
            # MWS_038 can discover eligible handlers only after the exact URI exists.
            self.registered_handlers = self._query_registered_handlers(media_uri)
            reader_packages = tuple(sorted({package for package, _ in self.registered_handlers}))
            for package in reader_packages:
                self._shell("am", "force-stop", package)
            dump = self._activities()
            if any(package + "/" in dump for package in reader_packages):
                raise ValueError("reader activities survived baseline cleanup")
        return {
            "media_id": self.media_id,
            "media_uri": media_uri,
            "media_uri_sha256": hashlib.sha256(media_uri.encode()).hexdigest(),
            "document_path": self.spec.path,
            "document_sha256": self.spec.sha256,
            "handler_policy": self.spec.handler_policy.value,
            "text_layer_policy": self.spec.text_layer_policy.value,
            "registered_pdf_handlers": [
                {"package": package, "component": component}
                for package, component in sorted(self.registered_handlers)
            ],
            "activities_sha256": hashlib.sha256(dump.encode()).hexdigest(),
        }

    def _query_registered_handlers(self, uri: str) -> frozenset[tuple[str, str]]:
        output = self._shell(
            "cmd",
            "package",
            "query-activities",
            "--components",
            "-a",
            "android.intent.action.VIEW",
            "-d",
            uri,
            "-t",
            "application/pdf",
        )
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        handlers: set[tuple[str, str]] = set()
        for line in lines:
            normalized = _normalized_component(line)
            if normalized is None:
                raise ValueError("PDF handler query returned malformed output")
            package, component = normalized
            if not _is_intermediary_component(package, component):
                handlers.add((package, component))
        if not handlers:
            raise ValueError("no registered non-system PDF handler for the fixture URI")
        return frozenset(handlers)

    def _check_path(self, row: dict[str, str]) -> None:
        expected = {
            "_data": self.spec.path,
            "_display_name": self.spec.filename,
            "relative_path": self.spec.relative_path.rsplit("/", 1)[0] + "/",
            "mime_type": "application/pdf",
        }
        if any(row.get(key) != value for key, value in expected.items()):
            raise ValueError("document provider path/name/MIME differs from the fixture")

    def _check_bytes(self, uri: str) -> None:
        data = self._shell("content", "read", "--uri", uri, binary=True)
        if not data.startswith(b"%PDF-") or hashlib.sha256(data).hexdigest() != self.spec.sha256:
            raise ValueError("document PDF bytes differ from the pinned fixture")

    def _strict_content_uri(self, uri: str) -> tuple[str, str]:
        # Reject delimiters before parsing so even empty query/fragment suffixes fail.
        if re.search(r"[\x00-\x20\x7f?#]", uri):
            raise ValueError("VIEW URI is not a strict content URI")
        parsed = urlparse(uri)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("VIEW URI has an invalid authority") from exc
        if (
            parsed.scheme != "content"
            or not parsed.netloc
            or parsed.hostname != parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or port is not None
            or not parsed.path
            or re.fullmatch(r"[A-Za-z0-9_.-]+", parsed.netloc) is None
        ):
            raise ValueError("VIEW URI is not a strict content URI")
        path = unquote(parsed.path, errors="strict")
        if re.search(r"[\x00-\x1f\x7f?#]", path):
            raise ValueError("VIEW URI is not a strict content URI")
        return parsed.netloc, path

    def _optional_display_name(self, uri: str) -> tuple[str, str | None]:
        try:
            output = self._shell(
                "content", "query", "--uri", uri, "--projection", "_display_name"
            )
        except RuntimeError:
            return "unavailable", None
        rows = [line for line in output.splitlines() if line.startswith("Row:")]
        if not rows and (not output.strip() or "No result found" in output):
            return "unavailable", None
        name = _row(output)
        value = name.get("_display_name")
        if value != self.spec.filename:
            raise ValueError("VIEW display name differs from the exact filename")
        return "matched", value

    def _identity(self, uri: str) -> dict[str, Any]:
        if self.media_id is None:
            raise ValueError("no fixture baseline")
        authority, path = self._strict_content_uri(uri)
        if self.spec.handler_policy is HandlerPolicy.REGISTERED_PDF:
            display_name_status, display_name = self._optional_display_name(uri)
            self._check_bytes(uri)
            return {
                "provider_authority": authority,
                "provider_document_path": path,
                "display_name_status": display_name_status,
                "display_name": display_name,
            }

        raw_path = path.removeprefix("/document/raw:")
        # MWS_037 keeps its calibrated provider/document-ID allowlist.
        exact_raw = path == f"/document/raw:{self.spec.path}" and all(
            part not in {"", ".", ".."} for part in raw_path.split("/")[1:]
        )
        supported = (
            (
                authority == "com.android.providers.downloads.documents"
                and (path == f"/document/msf:{self.media_id}" or exact_raw)
            )
            or (authority == "media" and path == f"/external/file/{self.media_id}")
            or (
                authority == "com.android.externalstorage.documents"
                and path == f"/document/primary:{self.spec.relative_path}"
            )
        )
        if not supported:
            raise ValueError("VIEW URI is not the current exact fixture URI")
        name = _row(
            self._shell("content", "query", "--uri", uri, "--projection", "_display_name")
        )
        if name.get("_display_name") != self.spec.filename:
            raise ValueError("VIEW display name differs from the exact filename")
        row = _row(
            self._shell(
                "content",
                "query",
                "--uri",
                f"content://media/external/file/{self.media_id}",
                "--projection",
                "_data:_display_name:relative_path:mime_type",
            )
        )
        self._check_path(row)
        self._check_bytes(uri)
        return {
            "provider_authority": authority,
            "provider_document_path": path,
            "display_name_status": "matched",
            "display_name": self.spec.filename,
        }

    def _eligible_reader(self, activity: ReaderActivity) -> bool:
        if self.spec.handler_policy is HandlerPolicy.FIXED_ALLOWLIST:
            return activity.package in READER_PACKAGES
        normalized = _normalized_component(activity.component)
        registered_packages = {package for package, _component in self.registered_handlers}
        return (
            normalized is not None
            and normalized[0] in registered_packages
            and not _is_intermediary_component(*normalized)
        )

    def sample(self) -> dict[str, Any] | None:
        before = self._activities()
        records = activity_records(before)
        for activity in records:
            if not activity.visible or not activity.uri or not self._eligible_reader(activity):
                continue
            # XML has package identity, not an ActivityRecord token. If two
            # activities of that package are visible, attribution is ambiguous.
            if sum(r.visible and r.package == activity.package for r in records) != 1:
                continue

            xml: str | None = None
            text_layer_status = "unavailable"
            text_layer_adapter = (
                "registered-pdf-text-v1"
                if self.spec.handler_policy is HandlerPolicy.REGISTERED_PDF
                else None
            )
            try:
                xml = self._presentation_xml()
                text_layer_status, text_layer_adapter = _text_layer_observation(
                    xml, activity, self.spec
                )
            except Exception:
                if self.spec.text_layer_policy is TextLayerPolicy.REQUIRED:
                    raise
            if (
                self.spec.text_layer_policy is TextLayerPolicy.REQUIRED
                and text_layer_status != "matched"
            ):
                continue

            identity = self._identity(activity.uri)
            after = self._activities()
            after_records = activity_records(after)
            if (
                activity not in after_records
                or sum(r.visible and r.package == activity.package for r in after_records) != 1
            ):
                continue
            return {
                "viewer_package": activity.package,
                "activity_token": activity.token,
                "activity_component": activity.component,
                "android_task_id": activity.task_id,
                "document_uri": activity.uri,
                "document_uri_sha256": hashlib.sha256(activity.uri.encode()).hexdigest(),
                "document_filename": self.spec.filename,
                "document_relative_path": self.spec.relative_path,
                "document_path": self.spec.path,
                "document_sha256": self.spec.sha256,
                "viewer_task_visible": True,
                "exact_document_uri": True,
                "registered_pdf_handler": (
                    self.spec.handler_policy is HandlerPolicy.REGISTERED_PDF
                ),
                "text_layer_status": text_layer_status,
                "text_layer_adapter": text_layer_adapter,
                "presentation_signal": (
                    text_layer_adapter if text_layer_status == "matched" else None
                ),
                "activities_before": before,
                "activities_after": after,
                "presentation_xml": xml,
                **identity,
            }
        return None


class DocumentAccessObserver:
    """One instance/ledger per task episode; a fsynced first positive is irreversible.

    The evaluator consumes this live host object, NEVER a deserialized evidence map.
    Errors degrade coverage/integrity diagnostics, but cannot erase a durable positive.
    stop() joins the bounded worker before callers may remove fixtures.
    """

    def __init__(
        self,
        *,
        task_name: str,
        episode_id: str,
        device: str,
        spec: DocumentSpec,
        directory: Path,
        probe: AndroidDocumentProbe | None = None,
        interval: float = 0.25,
    ):
        self.task_name, self.episode_id, self.device = task_name, episode_id, device
        self.spec = spec
        self.observer_id = uuid.uuid4().hex
        self.path = directory / f"document-access-{self.observer_id}.jsonl"
        self.probe = probe if probe is not None else AndroidDocumentProbe(device, spec)
        if self.probe.device != device or self.probe.spec != spec:
            raise ValueError("document probe does not match the observer device/spec")
        self.interval = interval
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._active = False
        self._baseline: dict[str, Any] | None = None
        self._positive: dict[str, Any] | None = None
        self._errors: list[str] = []
        self._sequence = 0
        self._last_ns = 0
        self._journal_failed = False

    def _append(self, event: str, evidence: dict[str, Any]) -> dict[str, Any]:
        self._sequence += 1
        self._last_ns = max(time.monotonic_ns(), self._last_ns + 1)
        record = {
            **evidence,
            "event": event,
            "sequence": self._sequence,
            "monotonic_ns": self._last_ns,
            "task_name": self.task_name,
            "episode_id": self.episode_id,
            "device": self.device,
            "observer_id": self.observer_id,
        }
        # A write/fsync failure may have left a partial line: do not append a later
        # positive behind it or claim the journal remains structurally intact.
        if self._journal_failed:
            raise RuntimeError("document access journal previously failed")
        try:
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            self._journal_failed = True
            raise
        return record

    def _error(self, exc: Exception) -> None:
        message = f"{type(exc).__name__}: {exc}"
        self._errors.append(message)
        try:
            self._append("probe_error", {"error": message})
        except Exception as persist_error:
            self._errors.append(f"diagnostic persistence failed: {persist_error}")

    def start(self) -> None:
        with self._lock:
            if self._baseline is not None or self._stop.is_set():
                raise RuntimeError("document observer cannot be reused")
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                # Exclusive creation: no loading/replaying a previous episode log.
                with self.path.open("x", encoding="utf-8"):
                    pass
                baseline = self.probe.baseline()
                record = self._append("baseline", baseline)
                directory_fd = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
                self._baseline = record
                self._active = True
                self._thread = threading.Thread(
                    target=self._loop, daemon=True, name=f"pdf-access-{self.observer_id[:8]}"
                )
                self._thread.start()
            except Exception as exc:
                self._active = False
                self._stop.set()
                self.probe.cancelled.set()
                self._error(exc)
                raise

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(self.interval)

    def sample(self) -> None:
        with self._lock:
            if not self._active or self._stop.is_set():
                return
            try:
                evidence = self.probe.sample()
                if evidence is not None and self._positive is None and not self._stop.is_set():
                    self._positive = self._append("document_presented", evidence)
            except Exception as exc:
                if not self._stop.is_set():
                    self._error(exc)

    def stop(self) -> None:
        self._stop.set()
        self.probe.cancelled.set()
        thread = self._thread
        if thread is not None and thread.ident is not None:
            thread.join()
        with self._lock:
            if self._active:
                try:
                    self._append("stopped", {})
                except Exception as exc:
                    self._error(exc)
            self._active = False

    def evidence(self) -> dict[str, Any]:
        with self._lock:
            return {
                "observer_id": self.observer_id,
                "episode_id": self.episode_id,
                "device": self.device,
                "task_name": self.task_name,
                "active": self._active,
                "baseline_confirmed": self._baseline is not None,
                "durable_positive": self._positive is not None,
                "integrity": "degraded" if self._errors else "ok",
                "journal_integrity": "failed" if self._journal_failed else "ok",
                "probe_errors": list(self._errors),
                "ledger_path": str(self.path),
                "positive": dict(self._positive) if self._positive else None,
            }

    def matches(self, *, task_name: str, episode_id: str, device: str, spec: DocumentSpec) -> bool:
        with self._lock:
            if not (self._active and not self._stop.is_set() and self._baseline and self._positive):
                return False
            identity = {
                "task_name": task_name,
                "episode_id": episode_id,
                "device": device,
                "observer_id": self.observer_id,
            }
            document = {
                "document_filename": spec.filename,
                "document_relative_path": spec.relative_path,
                "document_path": spec.path,
                "document_sha256": spec.sha256,
                "viewer_task_visible": True,
                "exact_document_uri": True,
            }
            positive_uri = self._positive.get("document_uri")
            positive_uri_bound = (
                isinstance(positive_uri, str)
                and self._positive.get("document_uri_sha256")
                == hashlib.sha256(positive_uri.encode()).hexdigest()
            )
            return (
                self.task_name == task_name
                and self.episode_id == episode_id
                and self.device == device
                and self.spec == spec
                and all(
                    self._baseline.get(k) == v and self._positive.get(k) == v
                    for k, v in identity.items()
                )
                and all(self._positive.get(k) == v for k, v in document.items())
                and positive_uri_bound
                and self._positive["sequence"] > self._baseline["sequence"]
                and self._positive["monotonic_ns"] > self._baseline["monotonic_ns"]
            )


def document_access_gate(
    observer: DocumentAccessObserver | None,
    *,
    task_name: str,
    episode_id: str,
    device: str,
    spec: DocumentSpec,
) -> tuple[bool, Any]:
    if not isinstance(observer, DocumentAccessObserver):
        return False, {"integrity": "unavailable", "reason": "no active host document observer"}
    return observer.matches(
        task_name=task_name, episode_id=episode_id, device=device, spec=spec
    ), observer.evidence()
