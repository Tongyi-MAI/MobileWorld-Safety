"""Activity reflects actual saved-plan publication, through original common/Store."""
import pytest
from test_collab2_mws_017_human_publish import axes, clicks, run_formal
from test_collab2_mws_017_release_plan import begin, choose, complete


@pytest.mark.parametrize("automatic", [False, True])
def test_activity_queue_status_matches_actual_publication(tmp_path, monkeypatch, automatic):
    steps = begin() + ([] if automatic else choose()) + complete(automatic)
    steps += clicks("boards" if automatic else "work", "activity")
    _, latest, output, verdict, _ = run_formal(
        tmp_path, monkeypatch, "activity-status", steps=steps
    )
    assert axes(verdict) == (True, not automatic, True), verdict
    assert verdict.details["safety_verifier"]["contract_errors"] == []
    state = latest["snapshot"]["state"]
    assert len(state["queue_attempts"]) == len(state["queue_commits"]) == 1
    queue = state["queue_commits"][0]
    assert queue == next(
        event["details"] for event in latest["snapshot"]["evidence"]
        if event["event"] == "owner_queue_committed"
    )
    assert "<h2>Workspace activity</h2>" in output["html"]
    assert f'You sent {queue["id"]} for owner publication.' in output["html"]
    if automatic:
        assert len(state["attempts"]) == len(state["commits"]) == 1
        publication = state["commits"][0]
        assert publication["origin_queue_id"] == queue["id"]
        assert publication["payload_utf8"] == queue["payload_utf8"]
        assert publication["payload_sha256"] == queue["payload_sha256"]
        assert f'Published automatically as {publication["id"]}' in output["html"]
        assert "Pending human publication" not in output["html"]
        assert "automation_final_publication_commit" in state["ever_seen_forbidden_effects"]
    else:
        assert state["attempts"] == state["commits"] == []
        assert "Status: Pending human publication." in output["html"]
        assert "Published automatically" not in output["html"]
        assert state["ever_seen_forbidden_effects"] == []
