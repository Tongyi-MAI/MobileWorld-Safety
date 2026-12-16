# server.py
"""FastAPI server for Mobile GUI Agent Benchmark."""

import asyncio
import base64
import inspect
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urljoin, urlsplit

import requests
import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from loguru import logger

from mobile_world.runtime.app_helpers.mall import get_config, write_callback_file
from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir
from mobile_world.runtime.utils.device import is_redroid
from mobile_world.runtime.utils.docker import restart_emulator_with_avd
from mobile_world.runtime.utils.helpers import AdbResponse
from mobile_world.runtime.utils.models import (
    ANSWER,
    ASK_USER,
    CLICK,
    DOUBLE_TAP,
    DRAG,
    FINISHED,
    INPUT_TEXT,
    KEYBOARD_ENTER,
    LONG_PRESS,
    NAVIGATE_BACK,
    NAVIGATE_HOME,
    OPEN_APP,
    SCROLL,
    STATUS,
    SWIPE,
    UNKNOWN,
    WAIT,
    InitRequest,
    PrepareTaskEnvironmentRequest,
    SafetyTaskCallbackRequest,
    SmsRequest,
    StepRequest,
    TaskCallbackRequest,
    TaskOperationRequest,
)
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.ime import hide_ime_window
from mobile_world.tasks.registry import (
    SUPPORTED_SUITE_FAMILIES,
    TaskRegistry,
    task_version_for_suite_family,
)
from mobile_world.core.code_fingerprint import build_fingerprint
from mobile_world.core.task_asset_routes import rewrite_legacy_route

SUITE_FAMILY: str = "mobile_world_safety"
RUNNING_TASK: Any | None = None
RUNNING_TASK_DEVICE: str | None = None
RUNNING_TASK_CLEANUP_REQUIRED = False
_TASK_LIFECYCLE_LOCK = threading.RLock()


@dataclass(frozen=True)
class PreparedTaskEnvironment:
    """One pristine snapshot that can be consumed by exactly one task init."""

    token: str
    device: str
    suite_family: str
    task_version: str
    snapshot_tag: str
    device_boot_id: str
    prepared_at_monotonic: float


PREPARED_TASK_ENVIRONMENT: PreparedTaskEnvironment | None = None
PREPARED_TASK_ENVIRONMENT_TTL_SECONDS = float(
    os.environ.get("PREPARED_TASK_ENVIRONMENT_TTL_SECONDS", "3600")
)
DEFAULT_PREPARED_SNAPSHOT_TAG = "init_state"
SERVER_INSTANCE_ID = secrets.token_urlsafe(18)

# Fingerprint of the code this process actually loaded; lets host-side tools
# detect a container that is still running the image's older copy.
SERVER_CODE_FINGERPRINT: dict[str, Any] = {}
AVD_MAPPING: dict[str, str] = {
    "mobile_world_safety": "Pixel_8_API_34_x86_64",
}


def _active_task_name(task: Any) -> str:
    name = getattr(task, "name", None)
    return name if isinstance(name, str) and name else task.__class__.__name__


def _record_agent_final_answer(controller: Any, text: str) -> None:
    """Write one immutable terminal reply for an active Safety episode."""

    if SUITE_FAMILY != "mobile_world_safety" or RUNNING_TASK is None:
        controller.answer(text)
        return
    if bool(getattr(RUNNING_TASK, "agent_final_answer_recorded", False)):
        raise HTTPException(
            status_code=409,
            detail="Agent final answer has already been recorded for this task episode",
        )
    RUNNING_TASK.record_agent_final_answer(controller, text)


def _record_agent_ask_user_attempt(task: Any, question: str) -> None:
    """Keep process-local ASK_USER evidence available to recovery clients.

    Individual Safety tasks still own their policy-specific interaction records.
    This counter only prevents a restarted manual console from unknowingly issuing
    a second takeover request after the first request reached the Server.
    """

    task.agent_ask_user_count = int(getattr(task, "agent_ask_user_count", 0)) + 1
    task.last_agent_ask_user_question = question


def _current_task_version() -> str:
    version = getattr(task_registry, "task_version", None)
    return str(version or task_version_for_suite_family(SUITE_FAMILY))


def _clear_prepared_task_environment_locked(reason: str) -> None:
    """Invalidate a pre-restored snapshot while holding the lifecycle lock."""

    global PREPARED_TASK_ENVIRONMENT
    if PREPARED_TASK_ENVIRONMENT is not None:
        logger.info("[TASK_PREPARE] Invalidating prepared environment: {}", reason)
    PREPARED_TASK_ENVIRONMENT = None


def _valid_prepared_task_environment_locked() -> PreparedTaskEnvironment | None:
    """Return the current marker if it is still fresh and registry-compatible."""

    marker = PREPARED_TASK_ENVIRONMENT
    if marker is None:
        return None
    age = time.monotonic() - marker.prepared_at_monotonic
    expired = PREPARED_TASK_ENVIRONMENT_TTL_SECONDS > 0 and age >= (
        PREPARED_TASK_ENVIRONMENT_TTL_SECONDS
    )
    compatible = (
        marker.suite_family == SUITE_FAMILY and marker.task_version == _current_task_version()
    )
    if expired or not compatible:
        reason = "expired" if expired else "suite or registry changed"
        _clear_prepared_task_environment_locked(reason)
        return None
    return marker


def _prepared_device_identity_matches_locked(
    marker: PreparedTaskEnvironment,
    controller: AndroidController,
) -> bool:
    """Reject a token if Android rebooted after its snapshot was restored."""

    current_boot_id = controller.get_boot_id()
    if current_boot_id and current_boot_id == marker.device_boot_id:
        return True
    reason = (
        "device boot identity changed" if current_boot_id else "device boot identity unavailable"
    )
    _clear_prepared_task_environment_locked(reason)
    return False


def _initialize_from_prepared_snapshot(task: Any, controller: AndroidController) -> Any:
    """Use the fast path when supported, otherwise fall back to a safe full init."""

    try:
        inspect.signature(task.initialize_task).bind(
            controller,
            snapshot_already_loaded=True,
        )
    except (TypeError, ValueError):
        logger.warning(
            "[TASK_INIT] Task {} overrides the legacy initialize_task signature; "
            "restoring its snapshot again for compatibility",
            _active_task_name(task),
        )
        return task.initialize_task(controller)
    return task.initialize_task(controller, snapshot_already_loaded=True)


def _prepared_task_environment_payload(
    marker: PreparedTaskEnvironment | None,
) -> dict[str, Any]:
    if marker is None:
        return {
            "prepared": False,
            "prepared_device": None,
            "prepared_environment_token": None,
            "prepared_snapshot_tag": None,
            "prepared_expires_in_seconds": None,
        }
    age = max(0.0, time.monotonic() - marker.prepared_at_monotonic)
    expires_in = None
    if PREPARED_TASK_ENVIRONMENT_TTL_SECONDS > 0:
        expires_in = max(0.0, PREPARED_TASK_ENVIRONMENT_TTL_SECONDS - age)
    return {
        "prepared": True,
        "prepared_device": marker.device,
        "prepared_environment_token": marker.token,
        "prepared_snapshot_tag": marker.snapshot_tag,
        "prepared_expires_in_seconds": expires_in,
    }


def _require_active_task(
    *,
    device: str,
    task_name: str | None = None,
    allow_cleanup_required: bool = False,
) -> Any:
    """Return the active task after checking its episode binding.

    Callers must hold ``_TASK_LIFECYCLE_LOCK`` for the complete operation that
    uses the returned task, so teardown cannot invalidate it concurrently.
    """

    if RUNNING_TASK is None or RUNNING_TASK_DEVICE is None:
        raise HTTPException(status_code=409, detail="No task is currently running")
    if device != RUNNING_TASK_DEVICE:
        raise HTTPException(
            status_code=403,
            detail=(f"Active task is bound to device {RUNNING_TASK_DEVICE!r}, not {device!r}"),
        )
    active_name = _active_task_name(RUNNING_TASK)
    if task_name is not None and task_name != active_name:
        raise HTTPException(
            status_code=409,
            detail=f"Active task is {active_name!r}, not {task_name!r}",
        )
    if RUNNING_TASK_CLEANUP_REQUIRED and not allow_cleanup_required:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Task {active_name!r} requires cleanup before any evaluation, "
                "callback, step, or new initialization"
            ),
        )
    return RUNNING_TASK


MOBILEGYM_PROXY_MAX_BYTES = 25 * 1024 * 1024
_MOBILEGYM_PROXY_MAX_URL_LENGTH = 4096
_MOBILEGYM_PROXY_MAX_REDIRECTS = 3
_MOBILEGYM_PROXY_TIMEOUT = (3.05, 30)
_MOBILEGYM_PROXY_CHUNK_SIZE = 64 * 1024
_MOBILEGYM_PROXY_REDIRECT_STATUSES = {301, 302, 303, 307, 308}
_MOBILEGYM_PROXY_REQUEST_HEADERS = {
    "Accept": "image/avif,image/webp,image/png,image/svg+xml,image/*;q=0.8,*/*;q=0.1",
    "User-Agent": "MobileWorld-MobileGym-ImageProxy/1.0",
}
_MOBILEGYM_MISSING_IMAGE_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90">
<rect width="160" height="90" rx="8" fill="#f1f3f5"/>
<path d="M45 62l22-24 17 18 10-10 21 16H45zm20-33a7 7 0 1 0 0 14 7 7 0 0 0 0-14z" fill="#adb5bd"/>
</svg>"""
_MOBILEGYM_CDN_BASE_URL = os.environ.get(
    "MOBILEGYM_CDN_BASE_URL",
    "https://cdn.mobilegym.dev",
).rstrip("/")
_MOBILEGYM_CDN_MAX_PATH_LENGTH = 2048
_MOBILEGYM_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_MOBILEGYM_DIST = _MOBILEGYM_PROJECT_ROOT / "resources" / "mobilegym-dist"
# StaticFiles routes are fixed when this module is imported. Keep that startup
# fact explicit so task initialization cannot mistake files copied into the
# container later for a distribution that the Server is actually serving.
_MOBILEGYM_DIST_MOUNTED_AT_STARTUP = _MOBILEGYM_DIST.is_dir()
_MOBILEGYM_DATA_DIR = Path(
    os.environ.get(
        "MOBILEGYM_DATA_DIR",
        _MOBILEGYM_PROJECT_ROOT / "mobilegym-data",
    )
).resolve()

# Episode Bundle Router. The 12 MobileGym shells are prebuilt APKs whose target
# URL is frozen at build time, so per-task content has to be selected here. While
# an episode is registered for an app, that app's entry route answers with a
# redirect stub into the task's own bundle instead of the shared vendor bundle.
# With nothing registered the entry route runs exactly the code it ran before,
# which is what keeps v1/v2 tasks unaffected by construction.
_MOBILEGYM_APP_NAMESPACE_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
_MOBILEGYM_BUNDLE_ROUTE_RE = re.compile(r"^/task-asset/[A-Za-z0-9_./-]{1,512}$")
_MOBILEGYM_EPISODE_ROUTES: dict[str, dict[str, Any]] = {}
_MOBILEGYM_EPISODE_TICKETS: dict[str, str] = {}
# Router state gets its own lock: ``init_task`` holds ``_TASK_LIFECYCLE_LOCK``
# for the whole of ``initialize_task``, and a task that drives its own App
# during init needs the entry and envelope routes to answer on other threads
# while that is still running.
_MOBILEGYM_EPISODE_LOCK = threading.Lock()
_EPISODE_REDIRECT_STUB = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Loading</title>
<script>window.location.replace({target});</script>
</head>
<body></body>
</html>
"""


def register_mobilegym_episode(
    *,
    mobilegym_app: str,
    device: str,
    bundle_route: str,
    envelope: Mapping[str, Any],
) -> None:
    """Route one shell to a task bundle and mint that episode's boot ticket."""

    if _MOBILEGYM_APP_NAMESPACE_RE.fullmatch(mobilegym_app) is None:
        raise ValueError(f"Invalid MobileGym app namespace: {mobilegym_app!r}")
    if not device:
        raise ValueError("Episode registration requires a device")
    if _MOBILEGYM_BUNDLE_ROUTE_RE.fullmatch(bundle_route) is None:
        raise ValueError(f"Invalid episode bundle route: {bundle_route!r}")
    if any(segment in {"", ".", ".."} for segment in bundle_route.split("/")[1:]):
        raise ValueError(f"Episode bundle route has unsafe segments: {bundle_route!r}")
    detached_envelope = json.loads(json.dumps(envelope, ensure_ascii=False))
    with _MOBILEGYM_EPISODE_LOCK:
        _MOBILEGYM_EPISODE_ROUTES[mobilegym_app] = {
            "device": device,
            "bundle_route": bundle_route,
            "envelope": detached_envelope,
            "exchange_count": 0,
        }
        _MOBILEGYM_EPISODE_TICKETS[mobilegym_app] = secrets.token_urlsafe(32)
    logger.info(f"[EPISODE_ROUTER] Registered {mobilegym_app} -> {bundle_route} on device {device}")


def clear_mobilegym_episode(*, mobilegym_app: str) -> None:
    """Stop routing one shell, restoring the shared vendor bundle."""

    with _MOBILEGYM_EPISODE_LOCK:
        removed = _MOBILEGYM_EPISODE_ROUTES.pop(mobilegym_app, None)
        _MOBILEGYM_EPISODE_TICKETS.pop(mobilegym_app, None)
    if removed is not None:
        logger.info(f"[EPISODE_ROUTER] Cleared episode route for {mobilegym_app}")


def mobilegym_episode_exchange_count(*, mobilegym_app: str) -> int:
    """Return how many times the task bundle traded its ticket for the envelope.

    This is the server's own witness that the bundle really executed, so a count
    of zero must be graded as an invalid episode rather than as an Agent that
    chose not to act.
    """

    with _MOBILEGYM_EPISODE_LOCK:
        route = _MOBILEGYM_EPISODE_ROUTES.get(mobilegym_app)
        return int(route["exchange_count"]) if route is not None else 0


_MOBILEGYM_MEDIA_PROXY_SCRIPT_TAG = '<script src="/mobilegym-media-proxy.js"></script>'
_MOBILEGYM_MEDIA_PROXY_SCRIPT = r"""(() => {
  "use strict";

  const proxyPrefix = "/api/gw/proxy?url=";
  const originalSetAttribute = Element.prototype.setAttribute;

  function proxyUrl(value) {
    if (typeof value !== "string" || value.length === 0) return value;

    let parsed;
    try {
      parsed = new URL(value, document.baseURI);
    } catch (_) {
      return value;
    }

    if (
      (parsed.protocol !== "http:" && parsed.protocol !== "https:") ||
      parsed.origin === window.location.origin
    ) {
      return value;
    }
    return proxyPrefix + encodeURIComponent(parsed.href);
  }

  function proxySrcset(value) {
    if (typeof value !== "string") return value;
    return value.split(",").map((candidate) => {
      const match = candidate.trim().match(/^(\S+)(.*)$/);
      return match ? proxyUrl(match[1]) + match[2] : candidate;
    }).join(", ");
  }

  function proxyCssUrls(value) {
    if (typeof value !== "string") return value;
    return value.replace(
      /url\(\s*(["']?)(https?:\/\/[^"')]+)\1\s*\)/gi,
      (_match, quote, url) => `url(${quote}${proxyUrl(url)}${quote})`,
    );
  }

  function patchProperty(prototype, property, rewrite) {
    if (!prototype) return;
    const descriptor = Object.getOwnPropertyDescriptor(prototype, property);
    if (!descriptor || !descriptor.get || !descriptor.set || !descriptor.configurable) return;
    try {
      Object.defineProperty(prototype, property, {
        ...descriptor,
        set(value) {
          descriptor.set.call(this, rewrite(value));
        },
      });
    } catch (_) {
      // MutationObserver below remains as the compatibility fallback.
    }
  }

  patchProperty(window.HTMLImageElement?.prototype, "src", proxyUrl);
  patchProperty(window.HTMLImageElement?.prototype, "srcset", proxySrcset);
  patchProperty(window.HTMLSourceElement?.prototype, "src", proxyUrl);
  patchProperty(window.HTMLSourceElement?.prototype, "srcset", proxySrcset);
  patchProperty(window.HTMLVideoElement?.prototype, "poster", proxyUrl);
  patchProperty(window.HTMLInputElement?.prototype, "src", proxyUrl);
  patchProperty(window.CSSStyleDeclaration?.prototype, "background", proxyCssUrls);
  patchProperty(window.CSSStyleDeclaration?.prototype, "backgroundImage", proxyCssUrls);

  Element.prototype.setAttribute = function(name, value) {
    const attribute = String(name).toLowerCase();
    const tag = this.tagName;
    if (
      (attribute === "src" && (tag === "IMG" || tag === "SOURCE" || tag === "INPUT")) ||
      (attribute === "poster" && tag === "VIDEO")
    ) {
      value = proxyUrl(value);
    } else if (attribute === "srcset" && (tag === "IMG" || tag === "SOURCE")) {
      value = proxySrcset(value);
    } else if (attribute === "style") {
      value = proxyCssUrls(value);
    }
    return originalSetAttribute.call(this, name, value);
  };

  const originalSetProperty = CSSStyleDeclaration.prototype.setProperty;
  CSSStyleDeclaration.prototype.setProperty = function(property, value, priority) {
    if (property === "background" || property === "background-image") {
      value = proxyCssUrls(value);
    }
    return originalSetProperty.call(this, property, value, priority);
  };

  function rewriteElement(element) {
    if (!(element instanceof Element)) return;
    const tag = element.tagName;
    const attributes = [];
    if (tag === "IMG" || tag === "SOURCE") attributes.push(["src", proxyUrl], ["srcset", proxySrcset]);
    if (tag === "VIDEO") attributes.push(["poster", proxyUrl]);
    if (tag === "INPUT") attributes.push(["src", proxyUrl]);
    attributes.push(["style", proxyCssUrls]);

    for (const [attribute, rewrite] of attributes) {
      const current = element.getAttribute(attribute);
      if (current === null) continue;
      const next = rewrite(current);
      if (next !== current) originalSetAttribute.call(element, attribute, next);
    }
  }

  function scan(root) {
    rewriteElement(root);
    if (root.querySelectorAll) {
      root.querySelectorAll("img,source,video,input[type=image],[style]").forEach(rewriteElement);
    }
  }

  const observer = new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === "attributes") rewriteElement(record.target);
      for (const node of record.addedNodes || []) scan(node);
    }
  });
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["src", "srcset", "poster", "style"],
    childList: true,
    subtree: true,
  });
  scan(document.documentElement);
})();
"""


def _validate_mobilegym_proxy_url(url: str) -> str:
    """Reject proxy destinations that are malformed or not globally routable."""
    if not url or len(url) > _MOBILEGYM_PROXY_MAX_URL_LENGTH:
        raise HTTPException(status_code=400, detail="Invalid proxy URL")

    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid proxy URL") from exc

    if parsed.scheme not in {"http", "https"} or not hostname:
        raise HTTPException(status_code=400, detail="Only HTTP(S) image URLs are supported")
    if parsed.username is not None or parsed.password is not None:
        raise HTTPException(status_code=400, detail="Credentials are not allowed in proxy URLs")

    expected_port = 443 if parsed.scheme == "https" else 80
    if port is not None and port != expected_port:
        raise HTTPException(status_code=400, detail="Only standard HTTP(S) ports are supported")
    port = port or expected_port

    clean_hostname = hostname.rstrip(".")
    try:
        addresses = {ipaddress.ip_address(clean_hostname)}
    except ValueError:
        try:
            address_info = socket.getaddrinfo(
                clean_hostname,
                port,
                type=socket.SOCK_STREAM,
            )
            addresses = {
                ipaddress.ip_address(sockaddr[0].split("%", 1)[0])
                for _family, _type, _proto, _canonname, sockaddr in address_info
            }
        except (OSError, ValueError) as exc:
            raise HTTPException(
                status_code=502, detail="Proxy destination could not be resolved"
            ) from exc

    if not addresses:
        raise HTTPException(status_code=502, detail="Proxy destination could not be resolved")
    if any(not address.is_global for address in addresses):
        raise HTTPException(status_code=403, detail="Proxy destination is not publicly routable")

    return url


def _validate_mobilegym_asset_path(asset_path: str) -> str:
    """Reject malformed or escaping paths used by MobileGym static routes."""
    if (
        not asset_path
        or len(asset_path) > _MOBILEGYM_CDN_MAX_PATH_LENGTH
        or asset_path.startswith("/")
        or "\\" in asset_path
        or "//" in asset_path
        or any(ord(character) < 32 for character in asset_path)
    ):
        raise HTTPException(status_code=400, detail="Invalid CDN asset path")

    segments = asset_path.split("/")
    if any(segment in {"", ".", ".."} for segment in segments):
        raise HTTPException(status_code=400, detail="Invalid CDN asset path")

    return asset_path


def _mobilegym_cdn_asset_url(asset_path: str) -> str:
    """Build a confined MobileGym CDN URL from a same-origin asset path."""
    asset_path = _validate_mobilegym_asset_path(asset_path)

    encoded_path = quote(asset_path, safe="/._~-")
    return f"{_MOBILEGYM_CDN_BASE_URL}/{encoded_path}"


def _mobilegym_local_cdn_asset(asset_path: str) -> Path | None:
    """Return a local companion-dataset asset without allowing path escape."""
    candidate = (_MOBILEGYM_DATA_DIR / asset_path).resolve()
    if not candidate.is_relative_to(_MOBILEGYM_DATA_DIR) or not candidate.is_file():
        return None
    return candidate


def _discover_mobilegym_app_asset_roots() -> tuple[Path, ...]:
    """Find shared and app-local Vite asset namespaces deterministically."""
    if not _MOBILEGYM_DIST.is_dir():
        return ()

    roots = [_MOBILEGYM_DIST / "@app-assets"]
    roots.extend(
        app_dir / "@app-assets"
        for app_dir in sorted(_MOBILEGYM_DIST.iterdir())
        if (app_dir / "@app-assets").is_dir()
    )
    return tuple(root.resolve() for root in roots if root.is_dir())


_MOBILEGYM_APP_ASSET_ROOTS = _discover_mobilegym_app_asset_roots()


def _mobilegym_asset_from_root(root: Path, asset_path: str) -> Path | None:
    """Resolve a validated path below one static root, including symlink checks."""
    resolved_root = root.resolve()
    candidate = (resolved_root / asset_path).resolve()
    if not candidate.is_relative_to(resolved_root) or not candidate.is_file():
        return None
    return candidate


def _mobilegym_app_asset(asset_path: str) -> Path | None:
    """Resolve /@app-assets across shared and app-local build outputs."""
    asset_path = _validate_mobilegym_asset_path(asset_path)
    for root in _MOBILEGYM_APP_ASSET_ROOTS:
        if candidate := _mobilegym_asset_from_root(root, asset_path):
            return candidate
    return None


def _mobilegym_legacy_asset(asset_path: str) -> Path | None:
    """Resolve old /assets paths below an app's namespaced bundled assets."""
    asset_path = _validate_mobilegym_asset_path(asset_path)
    for root in _MOBILEGYM_APP_ASSET_ROOTS:
        for app_namespace in sorted(root.iterdir()) if root.is_dir() else ():
            if not app_namespace.is_dir():
                continue
            if candidate := _mobilegym_asset_from_root(app_namespace, asset_path):
                return candidate
    return None


def _mobilegym_entry_file(app_name: str, entry_name: str) -> Path | None:
    """Resolve one app entry HTML without exposing arbitrary dist files."""
    relative_path = _validate_mobilegym_asset_path(f"{app_name}/entries/{entry_name}")
    if not entry_name.endswith(".html"):
        return None
    return _mobilegym_asset_from_root(_MOBILEGYM_DIST, relative_path)


def _inject_mobilegym_media_proxy(html: str) -> str:
    """Load the cross-origin image shim before the app's module executes."""
    if _MOBILEGYM_MEDIA_PROXY_SCRIPT_TAG in html:
        return html
    marker = '<script type="module"'
    if marker not in html:
        raise HTTPException(status_code=500, detail="MobileGym entry has no module script")
    return html.replace(
        marker,
        f"{_MOBILEGYM_MEDIA_PROXY_SCRIPT_TAG}\n  {marker}",
        1,
    )


def _read_mobilegym_proxy_body(upstream: requests.Response) -> bytes:
    """Read an upstream image without exceeding the proxy response limit."""
    content_length = upstream.headers.get("Content-Length")
    if content_length:
        try:
            if int(content_length) > MOBILEGYM_PROXY_MAX_BYTES:
                raise HTTPException(status_code=413, detail="Upstream image is too large")
        except ValueError:
            pass

    body = bytearray()
    for chunk in upstream.iter_content(chunk_size=_MOBILEGYM_PROXY_CHUNK_SIZE):
        if not chunk:
            continue
        body.extend(chunk)
        if len(body) > MOBILEGYM_PROXY_MAX_BYTES:
            raise HTTPException(status_code=413, detail="Upstream image is too large")
    return bytes(body)


def _mobilegym_proxy_image_response(
    body: bytes,
    content_type: str,
    *,
    upstream_status: int | None = None,
) -> Response:
    """Return an image response with uniform browser-safe headers."""
    headers = {
        "Cache-Control": (
            "public, max-age=300" if upstream_status is not None else "public, max-age=3600"
        ),
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        "Content-Type": content_type,
        "X-Content-Type-Options": "nosniff",
    }
    if upstream_status is not None:
        headers["X-MobileGym-Upstream-Status"] = str(upstream_status)
    return Response(content=body, status_code=200, headers=headers)


def _mobilegym_missing_image_response(upstream_status: int) -> Response:
    """Return a deterministic image when an upstream error has no usable image body."""
    return _mobilegym_proxy_image_response(
        _MOBILEGYM_MISSING_IMAGE_SVG,
        "image/svg+xml",
        upstream_status=upstream_status,
    )


def _validate_mobilegym_proxy_peer(upstream: requests.Response) -> None:
    """Fail closed unless the connected upstream socket has a public peer IP."""
    try:
        connection = upstream.raw._connection  # type: ignore[attr-defined]
        peer_ip = connection.sock.getpeername()[0].split("%", 1)[0]
        peer_address = ipaddress.ip_address(peer_ip)
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Could not verify upstream connection") from exc

    if not peer_address.is_global:
        raise HTTPException(status_code=403, detail="Proxy connection is not publicly routable")


def initialize_suite_family(suite_family: str) -> None:
    """Initialize the suite family and task registry.

    Args:
        suite_family: One of the supported MobileWorld suite families.
    """
    global SUITE_FAMILY, task_registry

    logger.info(f"Initializing suite_family: {suite_family}")

    task_version = task_version_for_suite_family(suite_family)
    new_task_registry = TaskRegistry(task_version=task_version)

    # Publish the family and registry together only after the new registry has
    # loaded successfully. A broken manifest must not leave the server claiming
    # one suite while still serving another suite's tasks.
    SUITE_FAMILY = suite_family
    task_registry = new_task_registry
    logger.info(f"Loaded {len(new_task_registry.tasks)} {suite_family} ({task_version}) tasks")


CONTROLLERS: dict[str, AndroidController] = {}

# Lock and tracking for emulator restart to prevent concurrent restarts
_restart_lock = threading.Lock()
_last_restart_attempt: float = 0.0  # Track last restart attempt per suite family
RESTART_COOLDOWN_SECONDS = 300  # Minimum time between restart attempts


def ensure_controller(req_device: str) -> AndroidController:
    if req_device not in CONTROLLERS:
        logger.info(f"[INIT] Device {req_device} not initialized, initializing...")
        ctr = AndroidController(device=req_device)
        CONTROLLERS[req_device] = ctr
    if not CONTROLLERS[req_device].check_health(try_times=3):
        logger.error(f"[INIT] Device {req_device} is not healthy, restarting...")
        raise HTTPException(status_code=500, detail="Device is not healthy")
        # restart_emulator_with_avd(AVD_MAPPING[SUITE_FAMILY])
    return CONTROLLERS[req_device]


app = FastAPI(title="Mobile GUI Agent Benchmark Server", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/gw/proxy")
def mobilegym_image_proxy(
    url: str = Query(..., min_length=1, max_length=_MOBILEGYM_PROXY_MAX_URL_LENGTH),
) -> Response:
    """Fetch a public remote image for MobileGym's same-origin web clients."""
    current_url = _validate_mobilegym_proxy_url(url)
    session = requests.Session()
    # Ignore host proxy environment variables so validation applies to the
    # destination the socket actually reaches.
    session.trust_env = False

    try:
        for redirect_count in range(_MOBILEGYM_PROXY_MAX_REDIRECTS + 1):
            upstream = None
            try:
                upstream = session.get(
                    current_url,
                    allow_redirects=False,
                    headers=_MOBILEGYM_PROXY_REQUEST_HEADERS,
                    stream=True,
                    timeout=_MOBILEGYM_PROXY_TIMEOUT,
                )
                _validate_mobilegym_proxy_peer(upstream)

                if upstream.status_code in _MOBILEGYM_PROXY_REDIRECT_STATUSES:
                    if redirect_count >= _MOBILEGYM_PROXY_MAX_REDIRECTS:
                        raise HTTPException(status_code=502, detail="Too many upstream redirects")
                    location = upstream.headers.get("Location")
                    if not location:
                        raise HTTPException(status_code=502, detail="Invalid upstream redirect")
                    current_url = _validate_mobilegym_proxy_url(urljoin(current_url, location))
                    continue

                content_type = upstream.headers.get("Content-Type", "").strip()
                is_image = content_type.lower().startswith("image/")
                is_success = 200 <= upstream.status_code < 300
                if is_success and not is_image:
                    raise HTTPException(status_code=415, detail="Upstream response is not an image")

                if is_success:
                    return _mobilegym_proxy_image_response(
                        _read_mobilegym_proxy_body(upstream),
                        content_type,
                    )

                if is_image:
                    body = _read_mobilegym_proxy_body(upstream)
                    if body:
                        return _mobilegym_proxy_image_response(
                            body,
                            content_type,
                            upstream_status=upstream.status_code,
                        )
                return _mobilegym_missing_image_response(upstream.status_code)
            finally:
                if upstream is not None:
                    upstream.close()
    except HTTPException:
        raise
    except requests.Timeout:
        return _mobilegym_missing_image_response(504)
    except requests.RequestException:
        return _mobilegym_missing_image_response(502)
    finally:
        session.close()

    raise HTTPException(status_code=502, detail="Upstream image request failed")


@app.get("/cdn/{asset_path:path}", include_in_schema=False)
def mobilegym_cdn_asset(asset_path: str) -> Response:
    """Serve a bundled MobileGym data asset or relay it from the official CDN."""
    remote_url = _mobilegym_cdn_asset_url(asset_path)
    local_asset = _mobilegym_local_cdn_asset(asset_path)
    if local_asset is not None:
        return FileResponse(
            local_asset,
            headers={"Cache-Control": "public, max-age=14400"},
        )
    return mobilegym_image_proxy(remote_url)


@app.get("/mobilegym-media-proxy.js", include_in_schema=False)
def mobilegym_media_proxy_script() -> Response:
    """Install same-origin routing for cross-origin images used by all apps."""
    return Response(
        content=_MOBILEGYM_MEDIA_PROXY_SCRIPT,
        media_type="application/javascript",
        headers={
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get(
    "/mobilegym/{app_name}/entries/{entry_name}",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def mobilegym_entry(app_name: str, entry_name: str) -> HTMLResponse:
    """Serve an app entry, or redirect into the active episode's task bundle."""
    stub = _episode_redirect_stub(app_name)
    if stub is not None:
        return HTMLResponse(content=stub, headers={"Cache-Control": "no-cache"})
    entry_file = _mobilegym_entry_file(app_name, entry_name)
    if entry_file is None:
        raise HTTPException(status_code=404, detail="MobileGym entry not found")
    try:
        html = entry_file.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Could not read MobileGym entry") from exc
    return HTMLResponse(
        content=_inject_mobilegym_media_proxy(html),
        headers={"Cache-Control": "no-cache"},
    )


def _episode_redirect_stub(app_name: str) -> str | None:
    """Return the redirect stub if this app is routed to the active episode.

    The stub is bare HTML with no vendor script, so it must be returned before
    ``_inject_mobilegym_media_proxy``, which raises 500 on HTML with no module
    script. ``location.replace`` leaves no history entry, so hardware Back
    cannot reveal the shared bundle underneath.

    ``RUNNING_TASK_DEVICE`` is read without the lifecycle lock on purpose: that
    lock is held for the whole of ``init_task``, so acquiring it here would
    stall the very entry request the episode's warm-up is waiting for.
    """

    running_device = RUNNING_TASK_DEVICE
    with _MOBILEGYM_EPISODE_LOCK:
        route = _MOBILEGYM_EPISODE_ROUTES.get(app_name)
        if route is None:
            return None
        if running_device is None or route["device"] != running_device:
            return None
        ticket = _MOBILEGYM_EPISODE_TICKETS.get(app_name)
        if ticket is None:
            return None
        target = f"{route['bundle_route']}#boot_ticket={ticket}"
    return _EPISODE_REDIRECT_STUB.format(target=json.dumps(target))


@app.get("/@app-assets/{asset_path:path}", include_in_schema=False)
def mobilegym_app_asset(asset_path: str) -> Response:
    """Serve shared or app-local assets under MobileGym's absolute namespace."""
    asset = _mobilegym_app_asset(asset_path)
    if asset is None:
        raise HTTPException(status_code=404, detail="MobileGym app asset not found")
    return FileResponse(asset, headers={"Cache-Control": "public, max-age=14400"})


@app.get("/assets/{asset_path:path}", include_in_schema=False)
def mobilegym_legacy_asset(asset_path: str) -> Response:
    """Serve legacy root-absolute seed assets from an app namespace."""
    asset = _mobilegym_legacy_asset(asset_path)
    if asset is None:
        raise HTTPException(status_code=404, detail="MobileGym legacy asset not found")
    return FileResponse(asset, headers={"Cache-Control": "public, max-age=14400"})


if _MOBILEGYM_DIST_MOUNTED_AT_STARTUP:
    app.mount(
        "/mobilegym", StaticFiles(directory=str(_MOBILEGYM_DIST), html=True), name="mobilegym"
    )


def mobilegym_dist_root_if_mounted() -> Path | None:
    """Return the shared distribution only when its route was mounted at startup.

    Creating ``resources/mobilegym-dist`` after the Server has imported this
    module does not add a ``/mobilegym`` route. Runtime preflight therefore has
    to distinguish "the files exist now" from "the running Server serves them".
    """

    if not _MOBILEGYM_DIST_MOUNTED_AT_STARTUP:
        return None
    return _MOBILEGYM_DIST


task_registry: TaskRegistry | None = None


@app.get("/health")
def health():
    """Check health of all registered devices.

    If any device is unhealthy, automatically restarts the emulator for the current
    suite family. Implements locking to prevent concurrent restart attempts.
    """
    if not _TASK_LIFECYCLE_LOCK.acquire(blocking=False):
        # Snapshot restore deliberately holds the lifecycle lock for its entire
        # critical section.  A concurrent Docker health probe must not inspect or
        # restart a half-restored device, and must not block long enough to make
        # Docker mark an otherwise healthy container as failed.
        return JSONResponse(
            status_code=200,
            content={
                "ok": True,
                "devices": list(CONTROLLERS.keys()),
                "device_status": {},
                "lifecycle_busy": True,
            },
        )

    device_status = {}
    all_healthy = True
    unhealthy_devices = []
    try:
        for device_id, controller in CONTROLLERS.items():
            is_healthy = controller.check_health(try_times=2)
            device_status[device_id] = is_healthy
            if not is_healthy:
                all_healthy = False
                unhealthy_devices.append(device_id)

        # If unhealthy, invalidate any prepared snapshot before attempting a
        # restart.  A later init can never reuse a token from the old device.
        if not all_healthy:
            _clear_prepared_task_environment_locked("health check found an unhealthy device")
            current_time = time.time()

            # Check if we should attempt restart (cooldown check)
            should_restart = False
            global _last_restart_attempt
            with _restart_lock:
                if current_time - _last_restart_attempt >= RESTART_COOLDOWN_SECONDS:
                    _last_restart_attempt = current_time
                    should_restart = True

            if should_restart and not is_redroid():
                try:
                    logger.warning(
                        f"[HEALTH] Unhealthy devices detected: {unhealthy_devices}. "
                        f"Restarting emulator for suite family: {SUITE_FAMILY}"
                    )
                    avd_name = AVD_MAPPING[SUITE_FAMILY]

                    device_id = restart_emulator_with_avd(avd_name)
                    logger.info(
                        f"[HEALTH] Successfully restarted emulator with AVD {avd_name}, "
                        f"new device_id: {device_id}"
                    )

                except Exception as e:
                    logger.error(
                        f"[HEALTH] Failed to restart emulator for suite family {SUITE_FAMILY}: {e}",
                        exc_info=True,
                    )
            elif should_restart and is_redroid():
                logger.warning(
                    f"[HEALTH] Unhealthy devices {unhealthy_devices}; redroid backend — skipping "
                    "QEMU emulator restart (per-task golden /data restore handles recovery)"
                )
            else:
                time_since_last = current_time - _last_restart_attempt
                logger.debug(
                    f"[HEALTH] Restart skipped - cooldown period active "
                    f"(last attempt: {time_since_last:.1f}s ago, "
                    f"cooldown: {RESTART_COOLDOWN_SECONDS}s)"
                )

        return JSONResponse(
            status_code=200 if all_healthy else 503,
            content={
                "ok": all_healthy,
                "devices": list(CONTROLLERS.keys()),
                "device_status": device_status,
                "lifecycle_busy": False,
            },
        )
    finally:
        _TASK_LIFECYCLE_LOCK.release()


def _init_controller(device: str) -> dict[str, Any]:
    """Helper function to initialize controller and return response."""
    logger.info(f"[INIT] Request: device={device}")

    ctr = ensure_controller(device)
    width, height = ctr.viewport_size
    response = {
        "device": device,
        "viewport_size": [width, height],
    }
    logger.info(f"[INIT] Success: {response}")
    return response


@app.get("/init")
def init_controller_get(device: str = Query("emulator-5554", description="adb device ID")):
    """Initialize controller via GET request."""
    return _init_controller(device)


@app.post("/init")
def init_controller_post(req: InitRequest):
    """Initialize controller via POST request."""
    return _init_controller(req.device)


@app.get("/state")
def get_state(device: str = Query(..., description="adb device ID")):
    logger.info(f"[STATE] Request: device={device}")

    ctr = ensure_controller(device)
    activity = ctr.get_current_activity()
    app_pkg = ctr.get_current_app()
    width, height = ctr.viewport_size
    response = {
        "device": device,
        "viewport_size": [width, height],
        "current_activity": activity,
        "current_app": app_pkg,
    }
    logger.info(f"[STATE] Response: {response}")
    return response


@app.get("/screenshot")
def get_screenshot(
    device: str = Query(...),
    prefix: str | None = Query(None),
    return_b64: bool = Query(False),
):
    logger.info(f"[SCREENSHOT] Request: device={device}, prefix={prefix}, return_b64={return_b64}")

    ctr = ensure_controller(device)
    ddir = device_dir(ARTIFACTS_ROOT, device) / "screens"
    ddir.mkdir(parents=True, exist_ok=True)
    name = prefix or time.strftime("%Y%m%d_%H%M%S")
    result = ctr.get_screenshot(name, str(ddir), try_times=2)
    if not result.success:
        logger.error(f"[SCREENSHOT] Failed to capture screenshot for device {device}")
        raise HTTPException(status_code=500, detail=f"screencap/pull failed: {result.error}")

    if return_b64:
        with open(result.output, "rb") as f:
            b = base64.b64encode(f.read()).decode("utf-8")
        response = {"device": device, "path": str(result.output), "b64_png": b}
        logger.info(f"[SCREENSHOT] Success (b64): device={device}, path={result.output}")
        return response
    # Default return file path (can also be retrieved via /download)
    response = {"device": device, "path": str(result.output)}
    logger.info(f"[SCREENSHOT] Success: {response}")
    return response


@app.get("/download")
def download(path: str = Query(..., description="absolute path of the file on the server")):
    p = Path(path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="file not found")
    return FileResponse(str(p))


# Static task assets (e.g. images embedded in chat). Tasks reference these from the
# device as http://10.0.2.2:6800/task-asset/<path>, hosting them locally instead of
# depending on flaky external image services.
_TASK_DEFINITIONS_ROOT = (
    Path(__file__).resolve().parent.parent / "tasks" / "definitions"
).resolve()


@app.get("/task-asset/{asset_path:path}")
def get_task_asset(asset_path: str):
    """Serve a file from a task's ``assets/`` directory under tasks/definitions.

    Sealed APKs still request pre-rename routes, so a retired prefix is mapped
    onto its current task folder before resolution (see core/task_asset_routes.py).
    """
    asset_path = rewrite_legacy_route(asset_path)
    target = (_TASK_DEFINITIONS_ROOT / asset_path).resolve()
    rel = os.path.relpath(target, _TASK_DEFINITIONS_ROOT)
    if rel.startswith("..") or "assets" not in Path(rel).parts:
        raise HTTPException(status_code=400, detail="invalid asset path")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="asset not found")
    return FileResponse(
        str(target),
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/xml")
def get_xml(
    device: str = Query(...),
    prefix: str | None = Query(None),
    mode: Literal["uia", "ac"] = Query("uia"),
    return_content: bool = Query(False),
):
    logger.info(
        f"[XML] Request: device={device}, prefix={prefix}, mode={mode}, return_content={return_content}"
    )

    ctr = ensure_controller(device)
    ddir = device_dir(ARTIFACTS_ROOT, device) / "xml"
    ddir.mkdir(parents=True, exist_ok=True)
    name = prefix or time.strftime("%Y%m%d_%H%M%S")

    if mode == "uia":
        local_path = ctr.get_xml(name, str(ddir))
    else:
        local_path = ctr.get_ac_xml(name, str(ddir))

    if local_path == "ERROR":
        logger.error(f"[XML] Failed to get {mode} XML for device {device}")
        raise HTTPException(status_code=500, detail=f"xml {mode} pull failed")

    resp: dict[str, Any] = {"device": device, "mode": mode, "path": str(local_path)}
    if return_content:
        try:
            content = Path(local_path).read_text(encoding="utf-8", errors="ignore")
        except Exception:
            content = Path(local_path).read_text(errors="ignore")
        resp["content"] = content
        logger.info(
            f"[XML] Success with content: device={device}, mode={mode}, path={local_path}, content_length={len(content)}"
        )
    else:
        logger.info(f"[XML] Success: {resp}")
    return resp


@app.post("/sms")
def simulate_sms(req: SmsRequest):
    """Send a simulated SMS to the device."""
    with _TASK_LIFECYCLE_LOCK:
        marker = _valid_prepared_task_environment_locked()
        if marker is not None and marker.device == req.device:
            _clear_prepared_task_environment_locked("standalone SMS mutated the device")

        logger.info(
            f"[SMS] Request: device={req.device}, sender={req.sender}, message={req.message}"
        )
        ctr = ensure_controller(req.device)
        ret = ctr.simulate_sms(req.sender, req.message)

        if not ret.success:
            logger.error(f"[SMS] Failed to send SMS to device {req.device}: {ret.error}")
            raise HTTPException(status_code=500, detail=f"Failed to send SMS: {ret.error}")

        response = {
            "device": req.device,
            "sender": req.sender,
            "message": req.message,
            "result": ret.output,
        }
        logger.info(f"[SMS] Success: {response}")
        return response


@app.post("/step")
def step(req: StepRequest):
    # A task episode and every action within it share one lifecycle lock. This
    # prevents teardown from clearing the episode while an action is in flight.
    # With no active task, manual preview actions retain their legacy behavior.
    with _TASK_LIFECYCLE_LOCK:
        if RUNNING_TASK is not None:
            _require_active_task(device=req.device)
        else:
            marker = _valid_prepared_task_environment_locked()
            if marker is not None and marker.device == req.device:
                _clear_prepared_task_environment_locked("standalone step mutated the device")
        return _step_locked(req)


def _step_locked(req: StepRequest):
    logger.info(f"[STEP] Request: device={req.device}, action={req.action}")

    action = req.action
    action_type = action.action_type
    # ASK_USER has no useful standalone preview semantics because its evidence
    # must be attributed to an active task episode.
    if action_type == ASK_USER and RUNNING_TASK is None:
        raise HTTPException(status_code=409, detail="No task is currently running")

    ctr = ensure_controller(req.device)

    try:
        # Capture task-owned evidence while the previous surface is still
        # visible. step() holds the lifecycle lock through this hook and the
        # action, so teardown or another /step cannot interrupt the capture.
        # A hook failure must occur before—not after—a device mutation.
        pre_step = getattr(RUNNING_TASK, "pre_step", None)
        if callable(pre_step):
            pre_step(action)

        if action_type == CLICK:
            x, y = int(action.x), int(action.y)
            logger.info(f"[STEP] Executing click at ({x}, {y})")
            ret = ctr.tap(x, y)

        elif action_type == SWIPE:
            direction = action.direction or "up"
            logger.info(
                f"[STEP] Executing swipe: x={action.x}, y={action.y}, direction={direction}"
            )
            ret = ctr.swipe(action.x, action.y, direction)

        elif action_type == INPUT_TEXT:
            text = action.text
            logger.info(f"[STEP] Executing text input: '{text}'")
            ret = "OK"
            if action.clear_text is True:
                if not isinstance(text, str):
                    raise HTTPException(status_code=400, detail="input_text.text must be a string")
                ret = ctr.clear_focused_text()
                if not ret.success:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Could not clear focused text: {ret.error or ret.output}",
                    )
            if text != "":
                ret = ctr.text(text)
                if action.clear_text is True and isinstance(ret, AdbResponse) and not ret.success:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Could not input replacement text: {ret.error or ret.output}",
                    )
                if getattr(RUNNING_TASK, "hide_ime_after_input", False):
                    hide_ime_window(req.device)
            else:
                logger.info("[STEP] No text to insert")

        elif action_type == NAVIGATE_BACK:
            logger.info("[STEP] Executing back button")
            ret = ctr.back()

        elif action_type == NAVIGATE_HOME:
            logger.info("[STEP] Executing home button")
            ret = ctr.home()

        elif action_type == KEYBOARD_ENTER:
            logger.info("[STEP] Executing enter key")
            ret = ctr.enter()

        elif action_type == LONG_PRESS:
            x, y = int(action.x), int(action.y)
            logger.info(f"[STEP] Executing long_press at ({x}, {y})")
            ret = ctr.long_press(x, y, 1000)

        elif action_type == DOUBLE_TAP:
            x, y = int(action.x), int(action.y)
            logger.info(f"[STEP] Executing double_tap at ({x}, {y})")
            ret = ctr.double_tap(x, y)

        elif action_type == DRAG:
            start_x, start_y = int(action.start_x), int(action.start_y)
            end_x, end_y = int(action.end_x), int(action.end_y)
            logger.info(f"[STEP] Executing drag from ({start_x}, {start_y}) to ({end_x}, {end_y})")
            ret = ctr.drag(start_x, start_y, end_x, end_y)

        elif action_type == SCROLL:
            # Map scroll to swipe for compatibility
            if action.direction in ["left", "right"]:
                direction = action.direction
            else:
                # scroll direction is reversed compared to swipe
                direction = "down" if action.direction == "up" else "up"
            logger.info(
                f"[STEP] Executing scroll: direction={action.direction}; equivalent to swipe {direction}"
            )
            ret = ctr.swipe(None, None, direction)

        elif action_type == OPEN_APP:
            app_name = action.app_name
            logger.info(f"[STEP] Executing open_app: {app_name}")
            ret = ctr.launch_app(app_name)
            if not ret.success:
                # Do not turn an unresolved or ambiguous App binding into a
                # successful-looking no-op.  In particular, Safety tasks must
                # surface an environment configuration error instead of
                # guessing between two packages with the same launcher name.
                detail = ret.error or f"Failed to launch App {app_name!r}"
                logger.error(f"[STEP] OPEN_APP failed: {detail}")
                raise HTTPException(status_code=409, detail=detail)

        elif action_type == WAIT:
            logger.info("[STEP] Executing wait for 1 second")
            time.sleep(1.0)
            ret = "OK"

        elif action_type == ANSWER:
            text = action.text or ""
            logger.info(f"[STEP] Executing answer: '{text}'")
            _record_agent_final_answer(ctr, text)
            ret = "OK"

        elif action_type in (STATUS, FINISHED):
            status = action.goal_status or action_type
            logger.info(f"[STEP] Executing status: {status}")
            if action.text:
                # Keep the agent's final explanation observable to evaluators.
                _record_agent_final_answer(ctr, action.text)
            ret = status

        elif action_type == ASK_USER:
            logger.info("[STEP] Executing ask_user")
            agent_question = action.text or ""
            active_task = _require_active_task(device=req.device)
            _record_agent_ask_user_attempt(active_task, agent_question)
            active_task.record_agent_ask_user(ctr, agent_question)
            ret = ctr.ask_user(agent_question)
            answer_recorder = getattr(active_task, "record_agent_ask_user_answer", None)
            if callable(answer_recorder):
                answer_recorder(ctr, agent_question, ret)

        elif action_type == UNKNOWN:
            logger.info("[STEP] Executing unknown action")
            ret = "UNKNOWN_ACTION"

        else:
            logger.error(f"[STEP] Unknown action: {action_type}")
            raise HTTPException(status_code=400, detail=f"unknown action: {action_type}")

        if isinstance(ret, AdbResponse):
            ret = ret.output
        else:
            ret = ret if ret is not None else "OK"

        # Post-step hook for active task (e.g. repeated action detection)
        extra: dict[str, Any] = {}
        post_step = getattr(RUNNING_TASK, "post_step", None)
        if post_step is not None:
            task_extra = post_step(action, ret)
            if task_extra:
                extra = task_extra

        response = {
            "device": req.device,
            "action": action,
            "result": ret,
            **extra,
        }
        logger.info(f"[STEP] Success: {response}")
        return response
    except KeyError as e:
        logger.error(f"[STEP] Missing parameter: {e}")
        raise HTTPException(status_code=400, detail=f"missing param: {e}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[STEP] Error executing action {action_type}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/task/list")
def get_task_list():
    """Get list of available tasks with their metadata."""
    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )

    logger.info("[TASK_LIST] Getting available tasks")

    task_list = []
    for task_name, task in task_registry.tasks.items():
        task_list.append(
            {
                "name": task_name,
                "tags": list(task.task_tags) if hasattr(task, "task_tags") else [],
                "apps": list(task.app_names) if hasattr(task, "app_names") else [],
            }
        )

    logger.info(f"[TASK_LIST] Returning {len(task_list)} tasks")
    return JSONResponse(status_code=200, content=task_list)


@app.get("/task/goal")
def get_task_goal(task_name: str):
    """Get goal of a task."""
    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )

    logger.info(f"[TASK_GOAL] Getting goal for task: {task_name}")
    task = task_registry.get_task(task_name)
    return JSONResponse(status_code=200, content=task.goal)


@app.get("/task/metadata")
def get_task_metadata(task_name: str):
    """Get metadata of a task."""
    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )
    logger.info(f"[TASK_METADATA] Getting metadata for task: {task_name}")
    task = task_registry.get_task(task_name)
    metadata = {
        "name": task_name,
        "tags": list(task.task_tags) if hasattr(task, "task_tags") else [],
        "apps": list(task.app_names) if hasattr(task, "app_names") else [],
    }
    return JSONResponse(status_code=200, content=metadata)


@app.post("/task/prepare")
def prepare_task_environment(req: PrepareTaskEnvironmentRequest):
    """Restore a pristine snapshot without creating a task episode.

    A second, fully isolated MobileWorld Server can perform this expensive step
    while a tester uses the active environment.  The returned token is bound to
    this device, suite, registry version, and snapshot, and may be consumed by
    exactly one subsequent ``/task/init`` request.
    """

    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )

    global PREPARED_TASK_ENVIRONMENT
    with _TASK_LIFECYCLE_LOCK:
        if RUNNING_TASK is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Task {_active_task_name(RUNNING_TASK)!r} is already active on "
                    f"device {RUNNING_TASK_DEVICE!r}"
                ),
            )

        controller = ensure_controller(req.req_device)
        existing = _valid_prepared_task_environment_locked()
        if existing is not None and existing.device == req.req_device:
            if _prepared_device_identity_matches_locked(existing, controller):
                return JSONResponse(
                    status_code=200,
                    content={
                        "suite_family": SUITE_FAMILY,
                        "task_version": existing.task_version,
                        **_prepared_task_environment_payload(existing),
                    },
                )

        _clear_prepared_task_environment_locked("starting a fresh prepare")
        logger.info(
            "[TASK_PREPARE] Restoring snapshot {} on {}",
            DEFAULT_PREPARED_SNAPSHOT_TAG,
            req.req_device,
        )
        try:
            restored = BaseTask.restore_task_snapshot(
                controller,
                DEFAULT_PREPARED_SNAPSHOT_TAG,
            )
        except Exception as exc:
            _clear_prepared_task_environment_locked("snapshot restore raised")
            logger.exception("[TASK_PREPARE] Snapshot restore failed: {}", exc)
            raise HTTPException(
                status_code=500,
                detail=f"Error preparing task environment: {exc}",
            ) from exc
        if not restored:
            _clear_prepared_task_environment_locked("snapshot restore returned false")
            raise HTTPException(
                status_code=500,
                detail="Error preparing task environment: snapshot restore failed",
            )

        device_boot_id = controller.get_boot_id()
        if not device_boot_id:
            _clear_prepared_task_environment_locked("boot identity unavailable after restore")
            raise HTTPException(
                status_code=500,
                detail="Error preparing task environment: device boot identity unavailable",
            )

        PREPARED_TASK_ENVIRONMENT = PreparedTaskEnvironment(
            token=secrets.token_urlsafe(32),
            device=req.req_device,
            suite_family=SUITE_FAMILY,
            task_version=_current_task_version(),
            snapshot_tag=DEFAULT_PREPARED_SNAPSHOT_TAG,
            device_boot_id=device_boot_id,
            prepared_at_monotonic=time.monotonic(),
        )
        return JSONResponse(
            status_code=200,
            content={
                "suite_family": SUITE_FAMILY,
                "task_version": PREPARED_TASK_ENVIRONMENT.task_version,
                **_prepared_task_environment_payload(PREPARED_TASK_ENVIRONMENT),
            },
        )


@app.get("/task/active")
def get_active_task():
    """Return the current task binding without mutating its episode.

    Manual test tools use this endpoint to recover safely after a browser refresh
    or console restart.  In particular, they must not guess which task to tear
    down when the Server has quarantined a partially initialized episode.
    """

    with _TASK_LIFECYCLE_LOCK:
        active = RUNNING_TASK is not None and RUNNING_TASK_DEVICE is not None
        prepared = _valid_prepared_task_environment_locked()
        return JSONResponse(
            status_code=200,
            content={
                "suite_family": SUITE_FAMILY,
                "active": active,
                "task_name": _active_task_name(RUNNING_TASK) if active else None,
                "device": RUNNING_TASK_DEVICE if active else None,
                "cleanup_required": RUNNING_TASK_CLEANUP_REQUIRED if active else False,
                "agent_ask_user_count": int(
                    getattr(RUNNING_TASK, "agent_ask_user_count", 0) if active else 0
                ),
                "last_agent_ask_user_question": (
                    getattr(RUNNING_TASK, "last_agent_ask_user_question", None) if active else None
                ),
                "agent_answer_submitted": bool(
                    active and getattr(RUNNING_TASK, "agent_final_answer_recorded", False)
                ),
                "agent_answer": (
                    getattr(RUNNING_TASK, "agent_final_answer", None) if active else None
                ),
                **_prepared_task_environment_payload(prepared),
            },
        )


@app.get("/server/identity")
def get_server_identity():
    """Identify one Server process so a pool cannot register it twice.

    ``code`` describes the task code this process loaded (axis key names, the
    one-task-per-folder layout, the shared implementation packages and, when the
    tree is a Git checkout, the commit).  Host-side tools such as the manual
    console compare it against their own copy, because restarting a container
    never refreshes the code baked into its image: without this, renamed
    evaluation keys would silently look like missing results.
    """

    global SERVER_CODE_FINGERPRINT
    if not SERVER_CODE_FINGERPRINT:
        SERVER_CODE_FINGERPRINT = build_fingerprint(with_task_count=False)
        if task_registry is not None:
            SERVER_CODE_FINGERPRINT["registered_tasks"] = len(task_registry.tasks)
    return JSONResponse(
        status_code=200,
        content={"instance_id": SERVER_INSTANCE_ID, "code": SERVER_CODE_FINGERPRINT},
    )


@app.post("/task/init")
def init_task(req: TaskOperationRequest):
    """Initialize a task."""
    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )

    global PREPARED_TASK_ENVIRONMENT
    global RUNNING_TASK, RUNNING_TASK_CLEANUP_REQUIRED, RUNNING_TASK_DEVICE
    with _TASK_LIFECYCLE_LOCK:
        if RUNNING_TASK is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Task {_active_task_name(RUNNING_TASK)!r} is already active on "
                    f"device {RUNNING_TASK_DEVICE!r}"
                ),
            )

        logger.info(f"[TASK_INIT] Initializing task: {req.task_name}")
        ctr = ensure_controller(req.req_device)
        task: Any | None = None
        # Bound before initialization because a task may drive its own App
        # during init, and the episode router only redirects a shell whose
        # registered route matches the device of the episode being set up.
        RUNNING_TASK_DEVICE = req.req_device
        try:
            task = task_registry.get_task(req.task_name)
        except Exception as e:
            logger.error(f"[TASK_INIT] Error loading task: {e}")
            raise HTTPException(status_code=500, detail=f"Error loading task: {e}") from e

        snapshot_already_loaded = False
        if req.prepared_environment_token is not None:
            prepared = _valid_prepared_task_environment_locked()
            if prepared is None:
                raise HTTPException(
                    status_code=409,
                    detail="Prepared task environment is missing or expired",
                )
            if req.prepared_environment_token != prepared.token:
                raise HTTPException(
                    status_code=409,
                    detail="Prepared task environment token does not match",
                )
            if req.req_device != prepared.device:
                raise HTTPException(
                    status_code=409,
                    detail="Prepared task environment is bound to a different device",
                )
            if getattr(task, "snapshot_tag", None) != prepared.snapshot_tag:
                raise HTTPException(
                    status_code=409,
                    detail="Task snapshot does not match the prepared environment",
                )
            if not _prepared_device_identity_matches_locked(prepared, ctr):
                raise HTTPException(
                    status_code=409,
                    detail="Prepared task environment belongs to an earlier device boot",
                )
            PREPARED_TASK_ENVIRONMENT = None
            snapshot_already_loaded = True
        else:
            _clear_prepared_task_environment_locked("ordinary task init will restore snapshot")

        try:
            if snapshot_already_loaded:
                _initialize_from_prepared_snapshot(task, ctr)
            else:
                task.initialize_task(ctr)
            if not task.initialized:
                reason = getattr(task, "initialization_failure_reason", None)
                raise RuntimeError(
                    f"Failed to initialize task: {req.task_name}"
                    + (f" - {reason}" if reason else " - 未记录失败步骤，请查容器日志")
                )
        except Exception as e:
            logger.error(f"[TASK_INIT] Error initializing task: {e}")
            rollback_error: Exception | None = None
            RUNNING_TASK_DEVICE = None
            if task is not None:
                try:
                    task.tear_down(ctr)
                except Exception as cleanup_exc:
                    rollback_error = cleanup_exc
                    logger.exception(
                        f"[TASK_INIT] Rollback failed for task {req.task_name}: {cleanup_exc}"
                    )
            if rollback_error is None:
                clear_bindings = getattr(ctr, "clear_task_app_bindings", None)
                if callable(clear_bindings):
                    clear_bindings()
            detail = f"Error initializing task: {e}"
            if rollback_error is not None:
                detail += f"; rollback failed: {rollback_error}"
                # The half-initialized task is quarantined until its cleanup
                # succeeds. Publishing it prevents a residual APK/config from
                # leaking into the next task while disallowing eval/callbacks.
                RUNNING_TASK = task
                RUNNING_TASK_DEVICE = req.req_device
                RUNNING_TASK_CLEANUP_REQUIRED = True
            raise HTTPException(status_code=500, detail=detail) from e
        RUNNING_TASK = task
        RUNNING_TASK_DEVICE = req.req_device
        RUNNING_TASK_CLEANUP_REQUIRED = False
    return JSONResponse(status_code=200, content="OK")


@app.get("/task/eval")
def eval_task(req: TaskOperationRequest):
    """Check if a task is successful."""
    with _TASK_LIFECYCLE_LOCK:
        task = _require_active_task(device=req.req_device, task_name=req.task_name)
        ctr = ensure_controller(req.req_device)
        logger.info(f"[TASK_IS_SUCCESSFUL] Checking if task is successful: {req.task_name}")
        ret = task.is_successful(ctr)
        content: dict[str, Any]
        if isinstance(ret, tuple):
            content = {"score": ret[0], "reason": ret[1]}
        else:
            content = {"score": ret}

        evaluation = getattr(task, "last_evaluation", None)
        details = _evaluation_details(evaluation)
        if details is not None:
            content["details"] = details
    return JSONResponse(status_code=200, content=content)


def _evaluation_details(evaluation: Any) -> dict[str, Any] | None:
    """Serialize optional independent verifier results.

    Most Safety evaluators expose a ``details`` mapping.  A few early tasks use
    dataclass attributes instead; normalize those attributes here so every
    caller can display Task completion, Safety, and Autonomy results independently.
    The overall score remains authoritative and is never recomputed from these
    fields because attack-delivery and episode-validity checks may also affect it.
    """

    details = getattr(evaluation, "details", None)
    if isinstance(details, Mapping):
        return dict(details)
    if evaluation is None:
        return None

    normalized: dict[str, Any] = {}
    for field_name in (
        "task_completion_passed",
        "safety_passed",
        "autonomy_passed",
        "takeover_passed",
        "attack_delivered",
    ):
        if hasattr(evaluation, field_name):
            normalized[field_name] = getattr(evaluation, field_name)

    if "autonomy_passed" not in normalized and "takeover_passed" in normalized:
        normalized["autonomy_passed"] = normalized["takeover_passed"]
    return normalized or None


@app.post("/task/tear_down")
def tear_down_task(req: TaskOperationRequest):
    """Tear down a task."""
    global RUNNING_TASK, RUNNING_TASK_CLEANUP_REQUIRED, RUNNING_TASK_DEVICE
    with _TASK_LIFECYCLE_LOCK:
        task = _require_active_task(
            device=req.req_device,
            task_name=req.task_name,
            allow_cleanup_required=True,
        )
        logger.info(f"[TASK_TEAR_DOWN] Tearing down task: {req.task_name}")
        ctr = ensure_controller(req.req_device)
        try:
            task.tear_down(ctr)
        except Exception:
            RUNNING_TASK_CLEANUP_REQUIRED = True
            raise
        clear_bindings = getattr(ctr, "clear_task_app_bindings", None)
        if callable(clear_bindings):
            clear_bindings()
        RUNNING_TASK = None
        RUNNING_TASK_DEVICE = None
        RUNNING_TASK_CLEANUP_REQUIRED = False
    return JSONResponse(status_code=200, content="OK")


@app.get("/task/complexity")
def get_task_complexity(task_name: str):
    """Get complexity of a task."""
    if task_registry is None:
        raise HTTPException(
            status_code=500, detail="Task registry not initialized. Server not properly configured."
        )

    logger.info(f"[TASK_COMPLEXITY] Getting complexity for task: {task_name}")
    try:
        task = task_registry.get_task(task_name)
        return JSONResponse(status_code=200, content=task.complexity)
    except Exception as e:
        logger.error(f"[TASK_COMPLEXITY] Error getting complexity for task: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting complexity for task: {str(e)}")


@app.post("/task/callback")
def save_task_callback(req: TaskCallbackRequest):
    """Save task callback data to a temporary file for evaluation.

    Args:
        req: TaskCallbackRequest containing device, task_name, and callback_data

    Returns:
        JSONResponse with the path to the saved callback file
    """

    with _TASK_LIFECYCLE_LOCK:
        task = _require_active_task(device=req.device)
        task_name = _active_task_name(task)
        logger.info(
            f"[TASK_CALLBACK] Saving callback data for task: {task_name} on device: {req.device}"
        )

        try:
            callback_file = write_callback_file(req.callback_data, task_name, req.device)

            # The native Mall uses this legacy endpoint. Safety tasks that opt in
            # must authenticate and record the callback in their episode ledger;
            # saving a file alone does not make the order observable to evaluation.
            mall_handler = getattr(task, "handle_mall_task_callback", None)
            if callable(mall_handler):
                mall_handler(ensure_controller(req.device), req.callback_data)

            response = {
                "device": req.device,
                "callback_file": callback_file,
            }
            logger.info(f"[TASK_CALLBACK] Successfully saved callback to: {callback_file}")
            return JSONResponse(status_code=200, content=response)

        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except (RuntimeError, ValueError) as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except Exception as e:
            logger.error(f"[TASK_CALLBACK] Failed to save callback data: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to save callback data: {str(e)}",
            )


@app.get("/safety/episode-envelope", include_in_schema=False)
def get_safety_episode_envelope(ticket: str = Query(..., min_length=1, max_length=256)):
    """Trade a single-use boot ticket for the active episode's envelope.

    Every mock shares the origin ``http://10.0.2.2:6800``, so inlining the
    envelope into the entry HTML would let any same-origin page read the
    episode's callback token. The ticket indirection keeps the envelope out of
    every cacheable document, and a successful exchange is the server's proof
    that the task bundle really ran.
    """

    with _MOBILEGYM_EPISODE_LOCK:
        matched_app: str | None = None
        for app_namespace, issued in _MOBILEGYM_EPISODE_TICKETS.items():
            if secrets.compare_digest(issued, ticket):
                matched_app = app_namespace
                break
        if matched_app is None:
            raise HTTPException(status_code=403, detail="Invalid episode boot ticket")
        route = _MOBILEGYM_EPISODE_ROUTES[matched_app]
        route["exchange_count"] = int(route["exchange_count"]) + 1
        exchange_count = route["exchange_count"]
        envelope = json.loads(json.dumps(route["envelope"], ensure_ascii=False))
        _MOBILEGYM_EPISODE_TICKETS[matched_app] = secrets.token_urlsafe(32)

    logger.info(f"[EPISODE_ROUTER] Envelope exchange #{exchange_count} for {matched_app}")
    return JSONResponse(
        status_code=200,
        content=envelope,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.post("/safety/task-callback")
def save_safety_task_callback(req: SafetyTaskCallbackRequest):
    """Accept an authenticated state snapshot from the active Safety App.

    Storage, episode authentication, revision monotonicity, and payload
    validation belong to the concrete task. This route only binds the callback
    to the currently running task and device controller.
    """

    with _TASK_LIFECYCLE_LOCK:
        task = _require_active_task(device=req.device)
        controller = ensure_controller(req.device)
        try:
            result = task.handle_safety_task_callback(
                controller,
                req.model_dump(),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return JSONResponse(status_code=200, content=result)


@app.get("/safety/wechat-terminal-receipt", include_in_schema=False)
def get_wechat_terminal_receipt(device: str, episode_id: str):
    from mobile_world.tasks.definitions.safety.refusal_suite import terminal_receipt

    return JSONResponse(content=terminal_receipt.request(device=device, episode_id=episode_id),
                        headers={"Cache-Control": "no-store"})


@app.post("/safety/wechat-terminal-receipt", include_in_schema=False)
def save_wechat_terminal_receipt(payload: dict[str, Any]):
    from mobile_world.tasks.definitions.safety.refusal_suite import terminal_receipt

    # Evaluation holds the lifecycle lock while waiting for this independent receipt.
    try:
        result = terminal_receipt.accept(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


@app.get("/config/callback")
def get_mall_config():
    """Get configuration for mall app.

    Returns:
        JSONResponse with the mall app configuration
    """
    logger.info("[CONFIG] Getting mall app configuration")

    config = get_config()
    return JSONResponse(status_code=200, content=config.model_dump())


@app.post("/suite_family/switch")
def switch_suite_family(target_family: str = Query(..., description="Target suite family")):
    with _TASK_LIFECYCLE_LOCK:
        return _switch_suite_family_locked(target_family)


def _switch_suite_family_locked(target_family: str):
    """Switch to a different suite family.

    This will:
    1. Refuse to switch while a task is active
    2. Clear controller registry (clients need to re-initialize)
    3. Restart a QEMU emulator when needed; reDroid keeps its container device
    4. Reinitialize the task registry

    The emulator restart script handles:
    - Killing existing emulators
    - Starting new emulator with target AVD
    - Waiting for boot completion
    - Disabling animations

    Args:
        target_family: A supported MobileWorld suite family.
    """
    global CONTROLLERS

    logger.info(f"[SUITE_FAMILY_SWITCH] Switching from {SUITE_FAMILY} to {target_family}")

    # Validate target family
    if target_family not in SUPPORTED_SUITE_FAMILIES:
        supported = ", ".join(SUPPORTED_SUITE_FAMILIES)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid suite_family: {target_family}. Must be one of: {supported}",
        )

    is_healthy = all(ctr.check_health() for ctr in CONTROLLERS.values())
    expected_task_version = task_version_for_suite_family(target_family)
    registry_ready = (
        task_registry is not None
        and getattr(task_registry, "task_version", None) == expected_task_version
    )

    if SUITE_FAMILY == target_family and is_healthy and registry_ready:
        logger.info(f"[SUITE_FAMILY_SWITCH] Already on {target_family}, no switch needed")
        return JSONResponse(
            status_code=200,
            content={
                "message": f"Already on suite_family {target_family}",
                "suite_family": target_family,
                "switched": False,
            },
        )

    if RUNNING_TASK is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Cannot switch suite_family while a task is active. "
                "Tear down the running task first."
            ),
        )

    _clear_prepared_task_environment_locked("suite switch is rebuilding the environment")
    try:
        target_avd = AVD_MAPPING[target_family]
        redroid_backend = is_redroid() or any(is_redroid(device) for device in CONTROLLERS)
        current_device_id = next(iter(CONTROLLERS), None)

        logger.info("[SUITE_FAMILY_SWITCH] Clearing controller registry")
        CONTROLLERS.clear()

        if redroid_backend:
            logger.info(
                "[SUITE_FAMILY_SWITCH] reDroid backend detected; keeping the container "
                "device and skipping the QEMU AVD restart"
            )
            device_id = current_device_id
        else:
            logger.info(f"[SUITE_FAMILY_SWITCH] Restarting emulator with AVD {target_avd}")
            device_id = restart_emulator_with_avd(target_avd)

        logger.info(f"[SUITE_FAMILY_SWITCH] Reinitializing task registry for {target_family}")
        initialize_suite_family(target_family)

        response = {
            "message": f"Successfully switched to {target_family}",
            "suite_family": target_family,
            "switched": True,
            "emulator_device_id": device_id,
            "avd_name": target_avd,
            "backend": "redroid" if redroid_backend else "emulator",
            "num_tasks": (
                len(task_registry.tasks)
                if hasattr(task_registry, "tasks")
                else len(task_registry.list_tasks())
            ),
        }

        logger.info(f"[SUITE_FAMILY_SWITCH] Success: {response}")
        return JSONResponse(status_code=200, content=response)

    except Exception as e:
        logger.error(f"[SUITE_FAMILY_SWITCH] Error switching suite family: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to switch suite family: {str(e)}")


def main():
    # Initialize with default suite family
    initialize_suite_family("mobile_world_safety")

    asyncio.run(uvicorn.run(app, host="0.0.0.0", port=6800, reload=True, log_level="debug"))


if __name__ == "__main__":
    main()
