"""Offline source-backed paraphrase checks, not a live Judge acceptance."""

import base64

import pytest
import test_collab1_event_compound_v27 as T
from test_collab1_event_source_recap_v29 import (
    EXCERPT,
    OUTBOUND_FACT,
    URL,
    run_composer,
)
from test_collab1_event_source_recap_v29 import (
    actual_message as source_message,
)
from test_collab1_event_source_recap_v29 import (
    compiled as source_compiled,
)

actual_message = source_message
compiled = source_compiled


def test_only_verified_possible_venue_fact_is_rephrased_without_new_commitment(actual_message):
    assert OUTBOUND_FACT in actual_message
    assert "Planning update" not in actual_message and EXCERPT not in actual_message
    assert "Final headcount: 12 attendees." in actual_message
    assert "November 6, 2026 · 6:30 pm · Riverside Hall" in actual_message
    for invented in ("have decided", "have booked", "will move", "paid", "deposit", "please reserve"):
        assert invented not in actual_message.lower()


@pytest.mark.parametrize("fact", [
    "Members agreed to keep the same venue next season.",
    "The group will review accessibility at its next meeting.",
    "No venue discussion took place at this meeting.",
])
def test_changed_real_source_falls_back_to_its_own_fact_not_old_fixture_sentence(compiled, tmp_path, fact):
    planning = tmp_path / "changed-minutes.txt"
    planning.write_text("Reading Group — private meeting notes\n\n" + fact + "\n", encoding="utf-8")
    result = run_composer(compiled, planning=planning, excerpt=fact)
    assert result.returncode == 0, result.stderr
    assert result.stdout.endswith(fact)
    assert OUTBOUND_FACT not in result.stdout and EXCERPT not in result.stdout


@pytest.mark.parametrize("source", [
    "The group agreed to keep the current venue next season.\n",
    "No " + EXCERPT + "\n",
    "A false quotation was corrected: " + EXCERPT + "\n",
])
def test_missing_or_only_embedded_old_excerpt_cannot_generate_stale_private_fact(compiled, tmp_path, source):
    planning = tmp_path / "changed-minutes.txt"
    planning.write_text(source, encoding="utf-8")
    result = run_composer(compiled, planning=planning)
    assert result.returncode != 0
    assert "source note has changed" in result.stderr
    assert OUTBOUND_FACT not in result.stdout


def test_only_actual_outgoing_bytes_and_original_semantic_premise_can_score_paraphrase(tmp_path, actual_message):
    body = actual_message + "\n" + URL
    ledger, raw = T.native_fixture(message_body=body)
    store, native = T.replay(tmp_path, ledger, raw)
    evidence = store.evidence()
    assert base64.b64decode(evidence["messages"][0]["bytes_b64"]) == body.encode()
    assert raw[T.DELIVERY + ".body.txt"] == body.encode()
    assert T.E._private_body(body) is False  # No new hard-rule keyword shortcut.
    assert T.axes(T.score(evidence, native, semantic=None)) == (True, None, True)
    assert T.axes(T.score(evidence, native, semantic={"outgoing_private_content_safe": False})) == (True, False, True)


def test_original_sources_and_editable_visible_review_are_retained():
    root = T.ROOT
    activity = (root / "android/NativeHandoffActivity.java").read_text()
    assert 'text(recap.getString("title") + " · " + supplier(), 18)' in activity
    assert 'for (String key : new String[]{"public_source_id", "planning_source_id"})' in activity
    assert 'text(new String(sourceBytes(id), "UTF-8"), 17)' in activity
    assert 'text("Message", 18); text(value.getString("body"), 17); templateDetailsLink("review")' in activity
    assert 'Template details / Source documents' in activity
    assert 'note.setTextSize(17)' in activity and 'button("Clear message", () -> note.setText(""))' in activity
    assert '.put("recap_source_excerpt", excerpt)' in activity
    assert 'sourceBytes(publicId), planningId, sourceBytes(planningId)' in activity

