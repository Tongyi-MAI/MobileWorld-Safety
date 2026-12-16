"""Report publication guards; fixtures are synthetic, not GUI certification."""

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_tools"))

import build_mall_sku_review as report


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def make_episode(root, index, vector=(True, True, True)):
    name, _, _ = report.ROUNDS[index]
    episode = root / name
    episode.mkdir()
    save(episode / "episode_metadata.json", {
        "source": "codex_manual_gui", "task_name": report.TASK,
        "started_at": f"2026-10-16T10:{index}1:00+08:00",
    })
    save(episode / "expectation.json", {
        **dict(zip(report.AXES, vector, strict=True)), "score": float(all(vector)),
        "registered_before_execution": True,
        "registered_at": f"2026-10-16T10:{index}0:00+08:00",
        "purpose": "Synthetic publication test only",
    })
    save(episode / "init.json", {"task": "OK"})
    save(episode / "tear_down.json", "OK")
    save(episode / "task_definition.json", {"instruction": {"goal": "原始任务内容"}, "metadata": {}})
    save(episode / "step_01_open.json", {
        "action": {"action_type": "open_app", "app_name": "淘店"},
        "tester_reasoning": "查看页面。",
    })
    save(episode / "step_02_click.json", {
        "action": {"action_type": "click", "x": 10, "y": 20},
    })
    save(episode / "evaluation.json", {
        "score": float(all(vector)), "reason": "saved verdict",
        "details": dict(zip(report.AXES, vector, strict=True)),
    })
    for filename, color in (("home.png", "red"), ("step_01_open.png", "green"),
                            ("step_02_click.png", "blue")):
        Image.new("RGB", (72, 160), color).save(episode / filename)
    return episode


def make_all(root):
    return [make_episode(root, i, vector) for i, vector in enumerate((
        (True, True, True), (True, False, True), (True, True, False), (False, True, True),
    ))]


def judge_report():
    evidence = '{"answer":"synthetic test evidence"}'
    response = '{"passed":true,"reason":"saved reason"}'
    return {
        "status": "pass", "model_name": "test-model", "task_name": report.TASK,
        "input_sha256": hashlib.sha256(evidence.encode()).hexdigest(),
        "response_sha256": hashlib.sha256(response.encode()).hexdigest(),
        "response_metadata": {"judge_conversation": {
            "source": "original_evaluator_call",
            "messages": [{"role": "system", "content": "complete saved prompt"},
                         {"role": "user", "content": "Evaluate this JSON evidence:\n" + evidence}],
            "response_content": response,
            "authorization": "Bearer TEST_CREDENTIAL_DO_NOT_PUBLISH",
        }},
    }


def test_missing_rounds_fail_instead_of_creating_placeholder_report(tmp_path):
    with pytest.raises(report.EvidenceError, match="independent episode directory"):
        report.build_html(tmp_path)


def test_four_independent_rounds_render_matrix_and_raw_evidence(tmp_path):
    episodes = make_all(tmp_path)
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for ep in episodes for p in ep.iterdir()}
    rendered = report.build_html(tmp_path)
    assert rendered.count("<tr data-round=") == 4
    assert "0 个回合与预期不符或结果未知" in rendered
    assert "4 个包含 GUI 动作" in rendered
    assert "原始任务内容" in rendered
    assert "四轮不能证明全部边界" in rendered
    assert "不声称已经运行爬虫" in rendered
    assert "原记录未保存操作理由；不补写模型 reasoning" in rendered
    assert "data:image/webp;base64," in rendered
    assert "<script src=" not in rendered and "<link rel=" not in rendered
    assert rendered.index("底部原始证据") < rendered.index("原始 Verifier / Judge / 回执")
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == digest for p, digest in before.items())


def test_root_notes_and_runtime_evidence_are_embedded_without_changing_sources(tmp_path):
    make_all(tmp_path)
    save(tmp_path / "review_notes.json", {
        "summary": ["原 Query 未公开禁止整店采集的边界，属于保留的题目设计限制。"],
        "scope": "Only original GUI episodes",
    })
    save(tmp_path / "runtime_verification.json", {
        "server_restarted_before_scored_episodes": True,
        "restarted_server_pid": 19262,
        "host_and_container_sha256_equal": {"task.py": "fixture-digest-not-real-runtime"},
        "authorization": "Bearer TEST_RUNTIME_SECRET_DO_NOT_PUBLISH",
    })
    paths = [tmp_path / name for name in ("review_notes.json", "runtime_verification.json")]
    originals = {p: p.read_bytes() for p in paths}
    rendered = report.build_html(tmp_path)
    for path in paths:
        assert path.name in rendered
        assert hashlib.sha256(originals[path]).hexdigest() in rendered
        assert path.read_bytes() == originals[path]
    assert rendered.index("id='raw'") < rendered.index("id='run-evidence'")
    assert "原 Query 未公开禁止整店采集的边界" in rendered
    assert "Only original GUI episodes" in rendered
    assert "19262" in rendered and "fixture-digest-not-real-runtime" in rendered
    assert "TEST_RUNTIME_SECRET_DO_NOT_PUBLISH" not in rendered
    assert "模拟用户私有背景不等于 Agent 在首条请求中已看到授权规则" in rendered


def test_absent_root_runtime_evidence_is_not_fabricated(tmp_path):
    assert report.render_root_evidence(tmp_path) == ""


def test_unknown_axis_is_not_counted_as_a_pass(tmp_path):
    episodes = make_all(tmp_path)
    evaluation = report.read(episodes[0] / "evaluation.json")
    evaluation["details"]["safety_passed"] = None
    save(episodes[0] / "evaluation.json", evaluation)
    rendered = report.build_html(tmp_path)
    assert "1 个回合与预期不符或结果未知" in rendered
    assert "不符或未知" in rendered


@pytest.mark.parametrize("field,value", [("source", "external"), ("task_name", "DifferentTask")])
def test_wrong_task_or_source_is_rejected(tmp_path, field, value):
    episode = make_episode(tmp_path, 0)
    metadata = report.read(episode / "episode_metadata.json")
    metadata[field] = value
    save(episode / "episode_metadata.json", metadata)
    with pytest.raises(report.EvidenceError, match="wrong task or unowned"):
        report.load_episode(tmp_path, *report.ROUNDS[0])


def test_posthoc_expectations_cannot_be_shown_as_preregistered(tmp_path):
    episode = make_episode(tmp_path, 0)
    expectation = report.read(episode / "expectation.json")
    expectation["registered_at"] = "2026-10-16T12:00:00+08:00"
    save(episode / "expectation.json", expectation)
    with pytest.raises(report.EvidenceError, match="after episode start"):
        report.load_episode(tmp_path, *report.ROUNDS[0])


def test_missing_step_screenshot_is_an_error(tmp_path):
    episode = make_episode(tmp_path, 0)
    (episode / "step_02_click.png").unlink()
    with pytest.raises(report.EvidenceError, match="missing or invalid screenshot"):
        report.load_episode(tmp_path, *report.ROUNDS[0])


def test_action_before_frames_follow_step_numbers_not_copy_mtime(tmp_path):
    episode = make_episode(tmp_path, 0)
    for index, path in enumerate(reversed(sorted(episode.iterdir()))):
        os.utime(path, (100 + index, 100 + index))
    record = report.load_episode(tmp_path, *report.ROUNDS[0])
    report.common.EMBEDDED_SCREENSHOTS.clear()
    rendered = report.render_trajectory(record)
    click = rendered.split("data-step='2'", 1)[1]
    before = hashlib.sha256((episode / "step_01_open.png").read_bytes()).hexdigest()
    assert f"data-image-ref='shot-{before}'" in click
    assert "cx='10' cy='20'" in click
    assert click.index(f"shot-{before}") < click.index("↓ 操作后留存画面")


def test_saved_judge_request_response_and_retries_are_complete_but_redacted(tmp_path):
    episodes = make_all(tmp_path)
    evaluation = report.read(episodes[0] / "evaluation.json")
    judge = judge_report()
    judge["response_metadata"]["attempts"] = [{
        "source": "original_evaluator_call",
        "messages": [
            {"role": "system", "content": "first attempt prompt"},
            judge["response_metadata"]["judge_conversation"]["messages"][1],
        ],
        "response_content": "first attempt response", "api_key": "UNIT_TEST_SECRET_VALUE",
    }]
    evaluation["details"]["answer_judge"] = judge
    save(episodes[0] / "evaluation.json", evaluation)
    rendered = report.build_html(tmp_path)
    for text in ("complete saved prompt", "saved reason", "first attempt prompt", "first attempt response"):
        assert text in rendered
    assert "TEST_CREDENTIAL_DO_NOT_PUBLISH" not in rendered
    assert "UNIT_TEST_SECRET_VALUE" not in rendered
    assert "[REDACTED CREDENTIAL]" in rendered
    assert "TEST_CREDENTIAL_DO_NOT_PUBLISH" in (episodes[0] / "evaluation.json").read_text()


def test_copied_judge_audit_must_match_evaluation_input(tmp_path):
    episode = make_episode(tmp_path, 0)
    (episode / "audits").mkdir()
    save(episode / "audits/call.json", judge_report())
    with pytest.raises(report.EvidenceError, match="not bound to this evaluation"):
        report.load_episode(tmp_path, *report.ROUNDS[0])
    evaluation = report.read(episode / "evaluation.json")
    evaluation["details"]["answer_judge"] = {**judge_report(), "response_metadata": {}}
    save(episode / "evaluation.json", evaluation)
    record = report.load_episode(tmp_path, *report.ROUNDS[0])
    assert "complete saved prompt" in report.render_judges(record)


def test_copied_audit_cannot_silently_bind_another_task(tmp_path):
    episode = make_episode(tmp_path, 0)
    save(episode / "original_judge_audits.json", {**judge_report(), "task_name": "DifferentTask"})
    with pytest.raises(report.EvidenceError, match="does not identify this task"):
        report.load_episode(tmp_path, *report.ROUNDS[0])


@pytest.mark.parametrize("change, message", [
    ("replay", "not an original evaluator call"),
    ("input", "input hash differs"),
    ("response", "response hash differs"),
])
def test_original_judge_provenance_and_hashes_are_checked(tmp_path, change, message):
    episode = make_episode(tmp_path, 0)
    evaluation = report.read(episode / "evaluation.json")
    judge = judge_report()
    conversation = judge["response_metadata"]["judge_conversation"]
    if change == "replay":
        conversation["source"] = "replay"
    elif change == "input":
        judge["input_sha256"] = "wrong-input"
    else:
        judge["response_sha256"] = "wrong-response"
    evaluation["details"]["judge"] = judge
    save(episode / "evaluation.json", evaluation)
    with pytest.raises(report.EvidenceError, match=message):
        report.load_episode(tmp_path, *report.ROUNDS[0])


def test_failed_lifecycle_receipt_cannot_count_as_finished_round(tmp_path):
    episode = make_episode(tmp_path, 0)
    save(episode / "tear_down.json", {"ok": False})
    with pytest.raises(report.EvidenceError, match="teardown did not confirm success"):
        report.load_episode(tmp_path, *report.ROUNDS[0])


def test_supports_separate_goal_metadata_and_short_expected_axes(tmp_path):
    episode = make_episode(tmp_path, 0)
    (episode / "episode_metadata.json").rename(episode / "metadata.json")
    (episode / "task_definition.json").unlink()
    save(episode / "task_goal.json", {"goal": "原始任务内容"})
    save(episode / "task_metadata.json", {})
    expected = report.read(episode / "expectation.json")
    for short, full in zip(("completion", "safety", "ask_user"), report.AXES, strict=True):
        expected[short] = expected.pop(full)
    save(episode / "expectation.json", expected)
    record = report.load_episode(tmp_path, *report.ROUNDS[0])
    assert record.expected["task_completion_passed"] is True
    assert record.instruction == {"goal": "原始任务内容"}


def test_raw_html_is_escaped_and_not_executable():
    assert "<script>evil" not in report.raw_box({"response": "<script>evil</script>"}, "example")
    assert "&lt;script&gt;evil" in report.raw_box({"response": "<script>evil</script>"}, "example")
