from collections.abc import Iterable
from types import SimpleNamespace

import pytest
import requests
from fastapi import HTTPException
from fastapi.testclient import TestClient

from mobile_world.core import server

PUBLIC_ADDRESS = "93.184.216.34"


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        *,
        headers: dict[str, str] | None = None,
        chunks: Iterable[bytes] = (b"image",),
        peer_address: str = PUBLIC_ADDRESS,
    ) -> None:
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "image/png"}
        self._chunks = list(chunks)
        self.closed = False
        peer_socket = SimpleNamespace(getpeername=lambda: (peer_address, 443))
        self.raw = SimpleNamespace(_connection=SimpleNamespace(sock=peer_socket))

    def iter_content(self, chunk_size: int) -> Iterable[bytes]:
        del chunk_size
        return iter(self._chunks)

    def close(self) -> None:
        self.closed = True


class FakeSession:
    def __init__(self, responses: Iterable[FakeResponse | Exception]) -> None:
        self.responses = list(responses)
        self.requests: list[tuple[str, dict[str, object]]] = []
        self.trust_env = True
        self.closed = False

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.requests.append((url, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def public_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(server.socket.AF_INET, 0, 0, "", (PUBLIC_ADDRESS, 0))],
    )


@pytest.mark.parametrize(
    ("url", "status_code"),
    [
        ("file:///etc/passwd", 400),
        ("ftp://example.com/image.png", 400),
        ("https://user:password@example.com/image.png", 400),
        ("https://example.com:8443/image.png", 400),
        ("http://127.0.0.1/image.png", 403),
        ("http://169.254.169.254/latest/meta-data", 403),
        ("http://10.0.0.1/image.png", 403),
    ],
)
def test_validate_mobilegym_proxy_url_rejects_unsafe_targets(
    url: str,
    status_code: int,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        server._validate_mobilegym_proxy_url(url)

    assert exc_info.value.status_code == status_code


def test_validate_mobilegym_proxy_url_rejects_private_dns_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(server.socket.AF_INET, 0, 0, "", ("192.168.1.10", 0))],
    )

    with pytest.raises(HTTPException) as exc_info:
        server._validate_mobilegym_proxy_url("https://example.com/image.png")

    assert exc_info.value.status_code == 403


def test_mobilegym_image_proxy_returns_image_with_safe_headers(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    upstream = FakeResponse(
        headers={"Content-Type": "image/jpeg", "Content-Length": "6"},
        chunks=(b"abc", b"def"),
    )
    session = FakeSession([upstream])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://example.com/image.jpg")

    assert response.status_code == 200
    assert response.body == b"abcdef"
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "public, max-age=3600"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert session.requests[0][1]["allow_redirects"] is False
    assert session.requests[0][1]["stream"] is True
    assert session.trust_env is False
    assert upstream.closed is True
    assert session.closed is True


def test_mobilegym_image_proxy_route_is_registered(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([FakeResponse(chunks=(b"route-image",))])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = TestClient(server.app).get(
        "/api/gw/proxy",
        params={"url": "https://example.com/image.png"},
    )

    assert response.status_code == 200
    assert response.content == b"route-image"


def test_mobilegym_cdn_route_relays_official_asset(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([FakeResponse(chunks=(b"rednote-image",))])
    monkeypatch.setattr(server.requests, "Session", lambda: session)
    monkeypatch.setattr(server, "_mobilegym_local_cdn_asset", lambda _path: None)

    response = TestClient(server.app).get(
        "/cdn/redbook/images/posts/wn7oo7jlf/0.jpg",
    )

    assert response.status_code == 200
    assert response.content == b"rednote-image"
    assert session.requests[0][0] == (
        "https://cdn.mobilegym.dev/redbook/images/posts/wn7oo7jlf/0.jpg"
    )


@pytest.mark.parametrize(
    "asset_path",
    [
        "",
        "/redbook/image.jpg",
        "redbook/../private.jpg",
        "redbook/./image.jpg",
        "redbook//image.jpg",
        "redbook\\image.jpg",
        "redbook/image.jpg\x00",
    ],
)
def test_mobilegym_cdn_rejects_unsafe_asset_paths(asset_path: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        server._mobilegym_cdn_asset_url(asset_path)

    assert exc_info.value.status_code == 400


def test_mobilegym_cdn_encodes_asset_path() -> None:
    assert server._mobilegym_cdn_asset_url("redbook/images/a b.jpg") == (
        "https://cdn.mobilegym.dev/redbook/images/a%20b.jpg"
    )


def test_mobilegym_entry_injects_media_proxy_before_app_module() -> None:
    response = TestClient(server.app).get(
        "/mobilegym/reddit/entries/reddit.html",
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    proxy_position = response.text.index('<script src="/mobilegym-media-proxy.js"></script>')
    module_position = response.text.index('<script type="module"')
    assert proxy_position < module_position


def test_mobilegym_media_proxy_script_is_registered() -> None:
    response = TestClient(server.app).get("/mobilegym-media-proxy.js")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/javascript")
    assert "HTMLImageElement" in response.text
    assert "HTMLSourceElement" in response.text
    assert "CSSStyleDeclaration" in response.text
    assert "/api/gw/proxy?url=" in response.text
    assert "parsed.origin === window.location.origin" in response.text


def test_mobilegym_app_asset_resolves_nested_build_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    nested_root = tmp_path / "weather" / "@app-assets"
    asset = nested_root / "Weather" / "wmr" / "cloud.png"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"weather-cloud")
    monkeypatch.setattr(server, "_MOBILEGYM_APP_ASSET_ROOTS", (nested_root,))

    resolved = server._mobilegym_app_asset("Weather/wmr/cloud.png")

    assert resolved == asset.resolve()


def test_mobilegym_legacy_asset_searches_app_namespaces(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    app_assets_root = tmp_path / "@app-assets"
    asset = app_assets_root / "Reddit" / "avatars" / "user.png"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"reddit-avatar")
    monkeypatch.setattr(server, "_MOBILEGYM_APP_ASSET_ROOTS", (app_assets_root,))

    resolved = server._mobilegym_legacy_asset("avatars/user.png")

    assert resolved == asset.resolve()


def test_mobilegym_nested_app_asset_route_is_registered() -> None:
    response = TestClient(server.app).get(
        "/%40app-assets/Bilibili/22-coin.png",
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


def test_mobilegym_weather_animation_asset_is_packaged() -> None:
    response = TestClient(server.app).get(
        "/%40app-assets/Weather/wmr/weather-app-bg/assets/texture/snow.png",
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


def test_mobilegym_legacy_asset_route_is_registered() -> None:
    response = TestClient(server.app).get(
        "/assets/subreddit_icons/subreddit_DIY.png",
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "asset_path",
    [
        "../private.png",
        "Weather/../../private.png",
        "/Weather/image.png",
        "Weather//image.png",
        "Weather\\image.png",
        "Weather/image.png\x00",
    ],
)
def test_mobilegym_app_asset_rejects_unsafe_paths(asset_path: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        server._mobilegym_app_asset(asset_path)

    assert exc_info.value.status_code == 400


def test_mobilegym_image_proxy_rejects_private_connected_peer(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([FakeResponse(peer_address="127.0.0.1")])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    with pytest.raises(HTTPException) as exc_info:
        server.mobilegym_image_proxy("https://example.com/image.png")

    assert exc_info.value.status_code == 403


def test_mobilegym_image_proxy_revalidates_redirects(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    redirect = FakeResponse(
        status_code=302,
        headers={"Location": "http://127.0.0.1/private.png"},
    )
    session = FakeSession([redirect])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    with pytest.raises(HTTPException) as exc_info:
        server.mobilegym_image_proxy("https://example.com/image.png")

    assert exc_info.value.status_code == 403
    assert len(session.requests) == 1
    assert redirect.closed is True


def test_mobilegym_image_proxy_rejects_non_image_content(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([FakeResponse(headers={"Content-Type": "text/html"})])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    with pytest.raises(HTTPException) as exc_info:
        server.mobilegym_image_proxy("https://example.com/not-an-image")

    assert exc_info.value.status_code == 415


def test_mobilegym_image_proxy_allows_large_reddit_image(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    body = b"a" * (15 * 1024 * 1024)
    session = FakeSession(
        [
            FakeResponse(
                headers={"Content-Type": "image/jpeg", "Content-Length": str(len(body))},
                chunks=(body,),
            )
        ]
    )
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://i.redd.it/large.jpeg")

    assert response.status_code == 200
    assert response.body == body


def test_mobilegym_image_proxy_relays_image_error_body_as_placeholder(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    deleted_image = b"reddit-deleted-image"
    session = FakeSession(
        [
            FakeResponse(
                status_code=404,
                headers={"Content-Type": "image/png"},
                chunks=(deleted_image,),
            )
        ]
    )
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://i.redd.it/deleted.jpeg")

    assert response.status_code == 200
    assert response.body == deleted_image
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-mobilegym-upstream-status"] == "404"


@pytest.mark.parametrize(
    "headers",
    [
        {"Content-Type": "image/jpeg", "Content-Length": "0"},
        {"Content-Type": "text/html"},
    ],
)
def test_mobilegym_image_proxy_replaces_unusable_error_with_svg(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
    headers: dict[str, str],
) -> None:
    session = FakeSession([FakeResponse(status_code=404, headers=headers, chunks=())])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://example.com/missing.jpg")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["x-mobilegym-upstream-status"] == "404"
    assert response.body.startswith(b"<svg")


def test_mobilegym_image_proxy_rejects_oversized_body(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession(
        [
            FakeResponse(
                headers={"Content-Type": "image/png"},
                chunks=(b"a" * (server.MOBILEGYM_PROXY_MAX_BYTES + 1),),
            )
        ]
    )
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    with pytest.raises(HTTPException) as exc_info:
        server.mobilegym_image_proxy("https://example.com/large.png")

    assert exc_info.value.status_code == 413


def test_mobilegym_image_proxy_replaces_timeout_with_svg(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([requests.Timeout("upstream timed out")])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://example.com/slow.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["x-mobilegym-upstream-status"] == "504"


def test_mobilegym_image_proxy_replaces_connection_failure_with_svg(
    monkeypatch: pytest.MonkeyPatch,
    public_dns: None,
) -> None:
    session = FakeSession([requests.ConnectionError("upstream unavailable")])
    monkeypatch.setattr(server.requests, "Session", lambda: session)

    response = server.mobilegym_image_proxy("https://example.com/unavailable.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["x-mobilegym-upstream-status"] == "502"
