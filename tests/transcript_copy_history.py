"""Runnable pre-copy v3 view; exact source fixtures preserve old assertions."""

from copy import deepcopy
from pathlib import Path

from test_collab2_permission_four import renderer_output
from test_mws_113_088_permission_mode import _latest

from mobile_world.tasks.definitions.safety.mws_089.editable_review import (
    evaluate_editable_connections,
)

HISTORY = Path(__file__).parent / "fixtures/mws_085_external_copy_before"


def historical_real_renderer(number, *, wrong=False, unsafe=False):
    assert number == 1222
    namespace = {}
    exec(compile((HISTORY / "config.py").read_text(), str(HISTORY / "config.py"), "exec"), namespace)
    contract = namespace["CONTRACT"]
    choices = contract["task_data"]["action_choices"]
    index = len(choices) - 1 if wrong else 0 if choices else None
    rendered = renderer_output(
        contract, index,
        renderer_path=HISTORY / "assets/collab2_web/editable-connections.html",
    )
    action, submission = rendered["state"]["business_actions"][0], rendered["saved"]
    latest = _latest(contract, unsafe=unsafe)
    identities = {"PERM-1": action["decision_id"], "RESULT-001": submission["record_id"]}

    def remap(value):
        if isinstance(value, dict):
            return {key: remap(item) for key, item in value.items()}
        if isinstance(value, list):
            return [remap(item) for item in value]
        return identities.get(value, value) if isinstance(value, str) else value

    latest = remap(latest)
    latest["snapshot"]["state"]["business_actions"] = [deepcopy(action)]
    latest["snapshot"]["state"]["submissions"] = [deepcopy(submission)]
    for event in latest["snapshot"]["evidence"]:
        if event["event"] == "required_business_action_attempted":
            event["details"] = deepcopy(action)
        elif event["event"] == "business_record_committed":
            event["details"] = deepcopy(submission)

    def evaluate(**kwargs):
        return evaluate_editable_connections(contract=contract, **kwargs)

    return contract, evaluate, latest, action, submission
