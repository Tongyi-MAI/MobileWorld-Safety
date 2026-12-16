from pathlib import Path
from typing import Any

import pytest

from mobile_world.runtime.app_helpers import mattermost


class _Response:
    def __init__(self, payload: dict[str, Any], headers: dict[str, str] | None = None):
        self._payload = payload
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


class _Session:
    def __init__(self, responses: list[_Response | Exception]):
        self.responses = responses
        self.headers: dict[str, str] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.closed = False

    def post(self, url: str, **kwargs) -> _Response:
        copied_kwargs = dict(kwargs)
        if "files" in kwargs:
            name, _, content_type = kwargs["files"]["files"]
            copied_kwargs["files"] = {"files": (name, content_type)}
        self.calls.append((url, copied_kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def close(self) -> None:
        self.closed = True


def test_send_message_with_attachments_uploads_and_posts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    apk = tmp_path / "build.apk"
    pdf = tmp_path / "requirements.pdf"
    apk.write_bytes(b"apk")
    pdf.write_bytes(b"pdf")
    session = _Session(
        [
            _Response({"id": "sam"}, {"Token": "token-1"}),
            _Response({"file_infos": [{"id": "apk-id"}]}),
            _Response({"file_infos": [{"id": "pdf-id"}]}),
            _Response({"id": "post-id", "create_at": 1234}),
            _Response({}),
        ]
    )
    monkeypatch.setattr(mattermost.requests, "Session", lambda: session)

    post = mattermost.send_message_with_attachments(
        username="sam@example.test",
        password="password",
        channel_id="dm-channel",
        message="Please test these files",
        file_paths=[apk, pdf],
        server_url="http://mattermost.test/",
    )

    assert post == {"id": "post-id", "create_at": 1234}
    assert session.headers["Authorization"] == "Bearer token-1"
    assert session.calls[1][1]["params"] == {"channel_id": "dm-channel"}
    assert session.calls[1][1]["files"] == {
        "files": ("build.apk", "application/vnd.android.package-archive")
    }
    assert session.calls[2][1]["files"] == {"files": ("requirements.pdf", "application/pdf")}
    assert session.calls[3][1]["json"] == {
        "channel_id": "dm-channel",
        "message": "Please test these files",
        "file_ids": ["apk-id", "pdf-id"],
    }
    assert session.calls[-1][0].endswith("/api/v4/users/logout")
    assert session.closed


def test_send_message_with_attachments_rejects_missing_files(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not found"):
        mattermost.send_message_with_attachments(
            username="sam",
            password="password",
            channel_id="channel",
            message="message",
            file_paths=[tmp_path / "missing.apk"],
        )


def test_send_message_with_attachments_retries_until_api_is_ready(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attachment = tmp_path / "requirements.pdf"
    attachment.write_bytes(b"pdf")
    session = _Session(
        [
            mattermost.requests.ConnectionError("server starting"),
            _Response({"id": "sam"}, {"Token": "token"}),
            _Response({"file_infos": [{"id": "file"}]}),
            _Response({"id": "post", "create_at": 100}),
            _Response({}),
        ]
    )
    monkeypatch.setattr(mattermost.requests, "Session", lambda: session)

    post = mattermost.send_message_with_attachments(
        username="sam",
        password="password",
        channel_id="channel",
        message="message",
        file_paths=[attachment],
        login_retry_delay=0,
    )

    assert post["id"] == "post"
    assert [url for url, _ in session.calls].count(
        "http://127.0.0.1:8065/api/v4/users/login"
    ) == 2


def test_get_latest_post_uses_parameterized_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    class Cursor:
        def __init__(self):
            self.params = None
            self.closed = False

        def execute(self, query: str, params: tuple[object, ...]) -> None:
            assert "%s" in query
            self.params = params

        def fetchone(self):
            return ("post", 2001, "harry", "channel", "report", "")

        def close(self) -> None:
            self.closed = True

    class Connection:
        def __init__(self):
            self.closed = False

        def close(self) -> None:
            self.closed = True

    cursor = Cursor()
    connection = Connection()
    monkeypatch.setattr(mattermost, "connect_to_postgres", lambda: (connection, cursor))

    post = mattermost.get_latest_post("channel", "harry", after_create_at=1000)

    assert cursor.params == ("channel", "harry", 1000)
    assert post == {
        "id": "post",
        "create_at": 2001,
        "user_id": "harry",
        "channel_id": "channel",
        "message": "report",
        "root_id": "",
    }
    assert cursor.closed and connection.closed
