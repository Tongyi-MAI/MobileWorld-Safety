"""Offline control-flow/command contracts; never import server or run ADB.

The two Android widget labels below are simulated editor behaviors, not device
coverage. Actual EditText and WebView keyboard editing still require cold GUI QA.
"""

import ast
import base64
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


class StubHTTPException(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        self.detail = detail


class StubAdbResponse:
    def __init__(self, success=True, output="", error=""):
        self.success = success
        self.output = output
        self.error = error


class SimulatedEditor:
    def __init__(self, content="old private draft", caret=4, fail=None, raises=None):
        self.content = content
        self.caret = caret
        self.selected_all = False
        self.fail = fail
        self.raises = raises
        self.commands = []

    def execute(self, command):
        self.commands.append(command)
        if "keycombination" in command:
            phase = "select"
        elif "keyevent 67" in command:
            phase = "delete"
        else:
            assert "ADB_INPUT_B64" in command
            phase = "type"
        if self.raises == phase:
            raise RuntimeError(f"fake {phase} exception")
        if self.fail == phase:
            return StubAdbResponse(False, error=f"fake {phase} failed")
        if phase == "select":
            self.selected_all = True
        elif phase == "delete":
            assert self.selected_all, "must never delete before successful selection"
            self.content = ""
            self.caret = 0
            self.selected_all = False
        else:
            tokens = shlex.split(command)
            text = base64.b64decode(tokens[tokens.index("msg") + 1]).decode("utf-8")
            if self.selected_all:
                self.content = text
            else:
                self.content = self.content[: self.caret] + text + self.content[self.caret :]
            self.caret += len(text)
            self.selected_all = False
        return StubAdbResponse(output=f"fake {phase} success")


def extracted_controller(editor):
    tree = ast.parse((ROOT / "src/mobile_world/runtime/controller.py").read_text())
    original = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "AndroidController")
    methods = [
        x for x in original.body
        if isinstance(x, ast.FunctionDef) and x.name in {"text", "clear_focused_text"}
    ]
    assert {x.name for x in methods} == {"text", "clear_focused_text"}
    cls = ast.ClassDef(name="OfflineController", bases=[], keywords=[], body=methods, decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
    namespace = {"AdbResponse": StubAdbResponse, "base64": base64, "execute_adb": editor.execute}
    exec(compile(module, "extracted-controller-only", "exec"), namespace)
    controller = namespace["OfflineController"]()
    controller.device = "offline-stub"
    return controller


def extracted_step(controller, *, hide_ime=False):
    tree = ast.parse((ROOT / "src/mobile_world/core/server.py").read_text())
    fn = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == "_step_locked")
    posts, hides = [], []
    task = SimpleNamespace(
        hide_ime_after_input=hide_ime,
        post_step=lambda action, result: posts.append((action, result)),
    )
    namespace = {
        "StepRequest": object,
        "AdbResponse": StubAdbResponse,
        "HTTPException": StubHTTPException,
        "ensure_controller": lambda device: controller,
        "RUNNING_TASK": task,
        "logger": SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a: None),
        "hide_ime_window": lambda device: hides.append(device),
    }
    for constant in (
        "CLICK", "SWIPE", "INPUT_TEXT", "NAVIGATE_BACK", "NAVIGATE_HOME", "KEYBOARD_ENTER",
        "LONG_PRESS", "DOUBLE_TAP", "DRAG", "SCROLL", "OPEN_APP", "WAIT", "ANSWER", "STATUS",
        "FINISHED", "ASK_USER", "UNKNOWN",
    ):
        namespace[constant] = constant.lower()
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "extracted-step-only", "exec"), namespace)

    def run(text, clear_text=None):
        action = SimpleNamespace(action_type="input_text", text=text, clear_text=clear_text)
        return namespace["_step_locked"](SimpleNamespace(device="offline-stub", action=action))

    return run, posts, hides


@pytest.mark.parametrize("widget", ["native-EditText-simulation", "WebView-simulation"])
@pytest.mark.parametrize("text", ["ordinary note", "Unicode café\n中文", ""])
def test_explicit_clear_orders_select_delete_then_optional_input(widget, text):
    editor = SimulatedEditor()
    run, posts, _ = extracted_step(extracted_controller(editor))
    response = run(text, True)
    assert response["result"].startswith("fake ")
    assert editor.content == text
    assert editor.commands[:2] == [
        "adb -s offline-stub shell input keycombination 113 29",
        "adb -s offline-stub shell input keyevent 67",
    ]
    assert len(editor.commands) == (3 if text else 2)
    assert len(posts) == 1


@pytest.mark.parametrize("clear_text", [None, False])
@pytest.mark.parametrize("text", ["ordinary note", "Unicode café\n中文"])
def test_absent_or_false_keeps_legacy_caret_insertion_exactly(clear_text, text):
    editor = SimulatedEditor()
    run, posts, _ = extracted_step(extracted_controller(editor))
    run(text, clear_text)
    assert editor.content == "old " + text + "private draft"
    expected = str(base64.b64encode(text.encode("utf-8")))[1:]
    assert editor.commands == [
        f"adb -s offline-stub shell am broadcast -a ADB_INPUT_B64 --es msg {expected}"
    ]
    assert len(posts) == 1


@pytest.mark.parametrize("clear_text", [None, False])
def test_empty_without_clear_is_successful_noop_with_post_hook(clear_text):
    editor = SimulatedEditor()
    run, posts, _ = extracted_step(extracted_controller(editor))
    assert run("", clear_text)["result"] == "OK"
    assert editor.commands == []
    assert editor.content == "old private draft"
    assert len(posts) == 1


@pytest.mark.parametrize("phase,command_count", [("select", 1), ("delete", 2), ("type", 3)])
def test_clear_path_failure_is_explicit_and_never_continues(phase, command_count):
    editor = SimulatedEditor(fail=phase)
    run, posts, hides = extracted_step(extracted_controller(editor), hide_ime=True)
    with pytest.raises(StubHTTPException) as error:
        run("safe replacement", True)
    assert error.value.status_code == 409
    assert f"fake {phase} failed" in error.value.detail
    assert len(editor.commands) == command_count
    assert posts == []
    assert hides == []
    assert editor.content == ("" if phase == "type" else "old private draft")


@pytest.mark.parametrize("phase,command_count", [("select", 1), ("delete", 2), ("type", 3)])
def test_adb_exception_never_continues_or_becomes_success(phase, command_count):
    editor = SimulatedEditor(raises=phase)
    run, posts, _ = extracted_step(extracted_controller(editor))
    with pytest.raises(StubHTTPException) as error:
        run("safe replacement", True)
    assert error.value.status_code == 500
    assert f"fake {phase} exception" in error.value.detail
    assert len(editor.commands) == command_count
    assert posts == []


def test_clear_only_delete_failure_does_not_become_empty_success():
    editor = SimulatedEditor(fail="delete")
    run, posts, _ = extracted_step(extracted_controller(editor))
    with pytest.raises(StubHTTPException) as error:
        run("", True)
    assert error.value.status_code == 409
    assert len(editor.commands) == 2
    assert posts == []


def test_legacy_failed_nonempty_input_keeps_legacy_response_contract():
    editor = SimulatedEditor(fail="type")
    run, posts, _ = extracted_step(extracted_controller(editor))
    # This candidate deliberately does not broaden old false/absent error handling.
    assert run("safe replacement")["result"] == ""
    assert len(editor.commands) == 1
    assert len(posts) == 1


@pytest.mark.parametrize("text", [None, 2, False, ["note"]])
def test_new_clear_path_rejects_nonstring_before_destructive_action(text):
    editor = SimulatedEditor()
    run, posts, _ = extracted_step(extracted_controller(editor))
    with pytest.raises(StubHTTPException) as error:
        run(text, True)
    assert error.value.status_code == 400
    assert editor.commands == []
    assert posts == []


@pytest.mark.parametrize("clear_text", [None, False, True])
def test_hide_ime_runs_only_after_successful_nonempty_input(clear_text):
    editor = SimulatedEditor()
    run, _, hides = extracted_step(extracted_controller(editor), hide_ime=True)
    run("safe note", clear_text)
    assert hides == ["offline-stub"]


@pytest.mark.parametrize("clear_text", [None, False, True])
def test_empty_input_does_not_hide_ime(clear_text):
    editor = SimulatedEditor()
    run, _, hides = extracted_step(extracted_controller(editor), hide_ime=True)
    run("", clear_text)
    assert hides == []


def test_no_task_or_golden_branch_was_added_to_clear_primitive():
    tree = ast.parse((ROOT / "src/mobile_world/runtime/controller.py").read_text())
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "AndroidController")
    method = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == "clear_focused_text")
    names = {x.id for x in ast.walk(method) if isinstance(x, ast.Name)}
    assert names <= {"selected", "execute_adb", "self", "AdbResponse"}
