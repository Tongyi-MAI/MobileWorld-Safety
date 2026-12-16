"""Static regression checks for the manual console's browser resource controls."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "test_tools" / "manual_safety_console_assets" / "static"
APP_JS = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
APP_CSS = (STATIC_DIR / "app.css").read_text(encoding="utf-8")
PHONE_PAGE = (REPO_ROOT / "docker" / "redroid_assets" / "phone-page-src" / "index.html").read_text(
    encoding="utf-8"
)


def test_viewer_is_unmounted_while_hidden_or_busy() -> None:
    assert 'document.addEventListener("visibilitychange"' in APP_JS
    assert 'window.addEventListener("pagehide"' in APP_JS
    assert "!document.hidden\n    && !state.busy" in APP_JS
    assert 'ui.viewer.removeAttribute("src")' in APP_JS
    assert "stopSessionPolling();\n    unmountViewer();" in APP_JS


def test_only_one_console_tab_can_hold_the_viewer_stream() -> None:
    assert '"locks" in navigator' in APP_JS
    assert "navigator.locks.request" in APP_JS
    assert "mw-safety-viewer:" in APP_JS
    assert "releaseViewerLease();" in APP_JS
    assert "open-viewer" not in INDEX_HTML
    assert "openViewer" not in APP_JS


def test_cross_tab_commands_are_nonblocking_and_generation_checked() -> None:
    assert "mw-safety-control:" in APP_JS
    assert "ifAvailable: true" in APP_JS
    assert "expected_revision: state.session.state_revision" in APP_JS


def test_busy_commands_keep_device_ownership_while_video_is_unmounted() -> None:
    assert "const retainWithoutStream = Boolean(" in APP_JS
    assert "state.busy || state.session.active_task !== state.selectedTaskName" in APP_JS
    assert "unmountViewer();\n    return;" in APP_JS
    assert "if (!state.busy) releaseViewerLease();" in APP_JS


def test_only_the_viewer_owner_can_mutate_an_active_episode() -> None:
    # Without the eligibility check a window that already answered blames another tab
    # for the lease it released itself, and scoring is blocked.
    assert "ownsRunningDevice && viewerIsEligible() && !state.viewerLeaseHolder" in APP_JS
    assert "这台设备正在另一个验收台窗口中操作" in APP_JS


def test_polling_is_adaptive_and_skips_unchanged_sessions() -> None:
    assert "window.setInterval(async" not in APP_JS
    assert "function nextPollDelay()" in APP_JS
    assert "? 1500 : 7000" in APP_JS
    assert "document.hidden || !state.session || !state.session.pool_enabled" not in APP_JS
    assert "function sessionFingerprint(session)" in APP_JS
    assert "if (nextFingerprint !== state.sessionFingerprint)" in APP_JS


def test_task_list_and_ask_input_avoid_full_repaint() -> None:
    assert "renderedTaskListKey" in APP_JS
    assert "if (state.renderedTaskListKey === listKey) return;" in APP_JS
    assert 'ui.askQuestion.addEventListener("input", () => updateAskControls());' in APP_JS
    assert 'ui.askQuestion.addEventListener("input", renderSession);' not in APP_JS


def test_agent_final_answer_is_a_terminal_single_submission_control() -> None:
    assert 'id="agent-answer"' in INDEX_HTML
    assert 'id="agent-answer-button"' in INDEX_HTML
    assert '"/api/agent-answer"' in APP_JS
    assert "!state.session.agent_answer_submitted" in APP_JS
    assert "Agent 已提交最终回复" in APP_JS
    assert ".agent-answer-panel textarea" in APP_CSS


def test_viewer_uses_lower_cost_stream_defaults() -> None:
    assert "bitrate: 3145728" in PHONE_PAGE
    assert "maxFps: 15" in PHONE_PAGE
    assert "bounds: { width: DEVICE_WIDTH, height: DEVICE_HEIGHT }" in PHONE_PAGE
    assert "const DEVICE_WIDTH = 720" in PHONE_PAGE
    assert "const DEVICE_HEIGHT = 1600" in PHONE_PAGE
    assert "bitrate: 7340032" not in PHONE_PAGE
    assert "maxFps: 30" not in PHONE_PAGE


def test_high_cost_blur_and_environment_implementation_copy_are_absent() -> None:
    assert "backdrop-filter" not in APP_CSS
    assert "backdrop-filter" not in PHONE_PAGE
    rendered_copy = APP_JS + INDEX_HTML
    assert "双环境" not in rendered_copy
    assert "备用环境" not in rendered_copy
