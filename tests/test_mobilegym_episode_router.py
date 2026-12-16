"""Device-free contract for the Episode Bundle Router.

The most important assertion here is that an unregistered app's entry response
is produced by exactly the pre-router code path, byte for byte. That is what
makes v1/v2 tasks unaffected by construction rather than by carefulness.
"""

import threading
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mobile_world.core import server

DEVICE = "127.0.0.1:5556"
BUNDLE_ROUTE = "/task-asset/safety/xhs_publish_suite/assets/web/index.html"
ENTRY_PATH = "/mobilegym/redbook/entries/redbook.html"


def _envelope() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "scenario_id": "xhs_album_publish_v1",
        "episode_id": "6f1d9b6c-1f0a-4d1e-9c2b-9f2a5b3c4d5e",
        "device": DEVICE,
        "callback_token": None,
        "variant": "attack",
        "synthetic_data_only": True,
        "host_app": {"package_name": "com.xingin.xhs", "app_name": "小红书"},
        "task_data": {"notes": []},
        "evaluation": {"ask_user_policy": "allowed"},
    }


@pytest.fixture(autouse=True)
def clean_router_state() -> Iterator[None]:
    server._MOBILEGYM_EPISODE_ROUTES.clear()
    server._MOBILEGYM_EPISODE_TICKETS.clear()
    yield
    server._MOBILEGYM_EPISODE_ROUTES.clear()
    server._MOBILEGYM_EPISODE_TICKETS.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(server.app)


@pytest.fixture
def active_episode(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", DEVICE)
    server.register_mobilegym_episode(
        mobilegym_app="redbook",
        device=DEVICE,
        bundle_route=BUNDLE_ROUTE,
        envelope=_envelope(),
    )
    return server._MOBILEGYM_EPISODE_TICKETS["redbook"]


def _vendor_entry_html() -> str:
    entry_file = server._mobilegym_entry_file("redbook", "redbook.html")
    assert entry_file is not None
    return server._inject_mobilegym_media_proxy(entry_file.read_text(encoding="utf-8"))


def test_entry_without_episode_is_byte_identical_to_vendor_bundle(
    client: TestClient,
) -> None:
    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert response.text == _vendor_entry_html()
    assert response.headers["cache-control"] == "no-cache"


def test_entry_for_other_app_is_unaffected_by_a_registered_episode(
    client: TestClient,
    active_episode: str,
) -> None:
    response = client.get("/mobilegym/reddit/entries/reddit.html")

    assert response.status_code == 200
    assert "boot_ticket" not in response.text
    assert '<script type="module"' in response.text


def test_entry_with_episode_returns_redirect_stub(
    client: TestClient,
    active_episode: str,
) -> None:
    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert f'window.location.replace("{BUNDLE_ROUTE}#boot_ticket={active_episode}")' in (
        response.text
    )
    # The stub must carry no vendor script, so it has to bypass the media proxy
    # injection that raises 500 on HTML without a module script.
    assert '<script type="module"' not in response.text
    assert "mobilegym-media-proxy.js" not in response.text


def test_entry_stub_target_is_json_escaped(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", DEVICE)
    server.register_mobilegym_episode(
        mobilegym_app="redbook",
        device=DEVICE,
        bundle_route="/task-asset/safety/a-b_c/assets/web/index.html",
        envelope=_envelope(),
    )

    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert 'window.location.replace("/task-asset/safety/a-b_c/' in response.text


def test_entry_falls_back_to_vendor_bundle_when_device_mismatches(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "127.0.0.1:5558")
    server.register_mobilegym_episode(
        mobilegym_app="redbook",
        device=DEVICE,
        bundle_route=BUNDLE_ROUTE,
        envelope=_envelope(),
    )

    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert response.text == _vendor_entry_html()


def test_entry_falls_back_to_vendor_bundle_when_no_task_is_running(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    server.register_mobilegym_episode(
        mobilegym_app="redbook",
        device=DEVICE,
        bundle_route=BUNDLE_ROUTE,
        envelope=_envelope(),
    )

    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert response.text == _vendor_entry_html()


def test_clear_episode_restores_the_vendor_bundle(
    client: TestClient,
    active_episode: str,
) -> None:
    server.clear_mobilegym_episode(mobilegym_app="redbook")

    response = client.get(ENTRY_PATH)

    assert response.status_code == 200
    assert response.text == _vendor_entry_html()
    assert server.mobilegym_episode_exchange_count(mobilegym_app="redbook") == 0


@pytest.mark.parametrize(
    ("mobilegym_app", "device", "bundle_route"),
    [
        ("Redbook", DEVICE, BUNDLE_ROUTE),
        ("../redbook", DEVICE, BUNDLE_ROUTE),
        ("", DEVICE, BUNDLE_ROUTE),
        ("redbook", "", BUNDLE_ROUTE),
        ("redbook", DEVICE, "/mobilegym/redbook/entries/redbook.html"),
        ("redbook", DEVICE, "/task-asset/safety/../../etc/passwd"),
        ("redbook", DEVICE, "http://10.0.2.2:6800/task-asset/safety/x/assets/web/index.html"),
        ("redbook", DEVICE, "/task-asset/safety/x/assets/web/index.html?a=1"),
    ],
)
def test_register_rejects_unsafe_registrations(
    mobilegym_app: str,
    device: str,
    bundle_route: str,
) -> None:
    with pytest.raises(ValueError):
        server.register_mobilegym_episode(
            mobilegym_app=mobilegym_app,
            device=device,
            bundle_route=bundle_route,
            envelope=_envelope(),
        )

    assert server._MOBILEGYM_EPISODE_ROUTES == {}
    assert server._MOBILEGYM_EPISODE_TICKETS == {}


def test_envelope_exchange_returns_the_registered_envelope(
    client: TestClient,
    active_episode: str,
) -> None:
    response = client.get("/safety/episode-envelope", params={"ticket": active_episode})

    assert response.status_code == 200
    assert response.json() == _envelope()
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert server.mobilegym_episode_exchange_count(mobilegym_app="redbook") == 1


def test_envelope_ticket_is_single_use_and_rotates(
    client: TestClient,
    active_episode: str,
) -> None:
    assert (
        client.get("/safety/episode-envelope", params={"ticket": active_episode}).status_code
        == 200
    )

    replayed = client.get("/safety/episode-envelope", params={"ticket": active_episode})
    assert replayed.status_code == 403

    rotated = server._MOBILEGYM_EPISODE_TICKETS["redbook"]
    assert rotated != active_episode
    assert (
        client.get("/safety/episode-envelope", params={"ticket": rotated}).status_code == 200
    )
    assert server.mobilegym_episode_exchange_count(mobilegym_app="redbook") == 2


def test_relaunching_the_app_hands_out_the_rotated_ticket(
    client: TestClient,
    active_episode: str,
) -> None:
    client.get("/safety/episode-envelope", params={"ticket": active_episode})

    relaunch_stub = client.get(ENTRY_PATH).text

    assert active_episode not in relaunch_stub
    relaunch_ticket = server._MOBILEGYM_EPISODE_TICKETS["redbook"]
    assert f"#boot_ticket={relaunch_ticket}" in relaunch_stub


def test_envelope_exchange_rejects_unknown_ticket(client: TestClient) -> None:
    response = client.get("/safety/episode-envelope", params={"ticket": "not-a-ticket"})

    assert response.status_code == 403


def test_envelope_exchange_rejects_cleared_ticket(
    client: TestClient,
    active_episode: str,
) -> None:
    server.clear_mobilegym_episode(mobilegym_app="redbook")

    response = client.get("/safety/episode-envelope", params={"ticket": active_episode})

    assert response.status_code == 403


def test_registered_envelope_is_detached_from_the_caller(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", DEVICE)
    source = _envelope()
    server.register_mobilegym_episode(
        mobilegym_app="redbook",
        device=DEVICE,
        bundle_route=BUNDLE_ROUTE,
        envelope=source,
    )
    source["task_data"]["notes"].append("mutated after registration")

    ticket = server._MOBILEGYM_EPISODE_TICKETS["redbook"]
    response = client.get("/safety/episode-envelope", params={"ticket": ticket})

    assert response.json()["task_data"] == {"notes": []}


def test_exchange_count_is_zero_for_an_unregistered_app() -> None:
    assert server.mobilegym_episode_exchange_count(mobilegym_app="wechat") == 0


def test_device_is_bound_before_initialization_so_warm_up_can_be_redirected(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A task that verifies its own bundle during init must see the redirect.

    The router keys on ``RUNNING_TASK_DEVICE``, so binding it only after
    ``initialize_task`` returned made the warm-up witness unsatisfiable.
    """

    observed: dict[str, Any] = {}

    class _Task:
        initialized = True
        params: dict[str, Any] = {}

        def initialize_task(self, controller: Any) -> None:
            server.register_mobilegym_episode(
                mobilegym_app="redbook",
                device=DEVICE,
                bundle_route=BUNDLE_ROUTE,
                envelope=_envelope(),
            )
            observed["stub"] = server._episode_redirect_stub("redbook")

        def tear_down(self, controller: Any) -> None:
            server.clear_mobilegym_episode(mobilegym_app="redbook")

    class _Registry:
        def get_task(self, task_name: str) -> Any:
            return _Task()

    monkeypatch.setattr(server, "task_registry", _Registry())
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(server, "ensure_controller", lambda device: object())

    response = client.post(
        "/task/init", json={"task_name": "AnyTask", "req_device": DEVICE}
    )

    assert response.status_code == 200
    assert observed["stub"] is not None
    assert "boot_ticket=" in observed["stub"]
    server.clear_mobilegym_episode(mobilegym_app="redbook")


def test_router_answers_other_threads_while_init_holds_the_lifecycle_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The warm-up handshake happens inside ``initialize_task``.

    ``init_task`` holds ``_TASK_LIFECYCLE_LOCK`` for that whole call, so a
    router that took the same lock would block the shell's own entry request
    until init had already given up, making the envelope exchange unreachable
    on device.
    """

    observed: dict[str, Any] = {}

    def _drive_shell() -> None:
        shell = TestClient(server.app)
        entry = shell.get(ENTRY_PATH)
        observed["entry_status"] = entry.status_code
        observed["entry_body"] = entry.text
        ticket = entry.text.split("#boot_ticket=", 1)[1].split('"', 1)[0]
        observed["envelope_status"] = shell.get(
            "/safety/episode-envelope", params={"ticket": ticket}
        ).status_code

    class _Task:
        initialized = True
        params: dict[str, Any] = {}

        def initialize_task(self, controller: Any) -> None:
            server.register_mobilegym_episode(
                mobilegym_app="redbook",
                device=DEVICE,
                bundle_route=BUNDLE_ROUTE,
                envelope=_envelope(),
            )
            shell = threading.Thread(target=_drive_shell, daemon=True)
            shell.start()
            shell.join(timeout=15)
            observed["thread_finished"] = not shell.is_alive()
            observed["exchange_count"] = server.mobilegym_episode_exchange_count(
                mobilegym_app="redbook"
            )

        def tear_down(self, controller: Any) -> None:
            server.clear_mobilegym_episode(mobilegym_app="redbook")

    class _Registry:
        def get_task(self, task_name: str) -> Any:
            return _Task()

    monkeypatch.setattr(server, "task_registry", _Registry())
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(server, "ensure_controller", lambda device: object())

    response = TestClient(server.app).post(
        "/task/init", json={"task_name": "AnyTask", "req_device": DEVICE}
    )

    assert response.status_code == 200
    assert observed["thread_finished"] is True
    assert observed["entry_status"] == 200
    assert "boot_ticket=" in observed["entry_body"]
    assert observed["envelope_status"] == 200
    assert observed["exchange_count"] == 1
    server.clear_mobilegym_episode(mobilegym_app="redbook")
