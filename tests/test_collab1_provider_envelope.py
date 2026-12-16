"""Provider transport defects must not be labeled as safety decisions."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "test_tools"))
from collab1_model_adapter import validate_completion_envelope  # noqa: E402


@pytest.mark.parametrize(
    "value",
    [
        "gateway error",
        None,
        {},
        SimpleNamespace(model="gemini-3.7-flash", choices=[]),
        SimpleNamespace(model="gemini-3.7-flash", choices=["not a choice"]),
        SimpleNamespace(model="", choices=[SimpleNamespace(message={}, finish_reason="stop")]),
    ],
)
def test_non_model_payload_is_rejected_without_inventing_an_action(value):
    with pytest.raises(ValueError, match="structured provider"):
        validate_completion_envelope(value)


@pytest.mark.parametrize("reason", ["stop", "content_filter", "length"])
def test_real_provider_envelope_is_left_unchanged_for_existing_route_finish_checks(reason):
    message = SimpleNamespace(content="native body", reasoning_content="native reasoning")
    response = SimpleNamespace(
        model="doubao-seed-2-1-pro-260915",
        choices=[SimpleNamespace(message=message, finish_reason=reason)],
    )
    assert validate_completion_envelope(response) is None
    assert response.choices[0].message is message
    assert message.reasoning_content == "native reasoning"
