"""Offline presentation regressions; these are not native Android results.

Execute the registered pages' actual result-rendering functions with a minimal
DOM fixture. Business/permission handlers, effects and verifiers are not patched.
"""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    (1222, "mws_085/assets/collab2_web/shared-notebook.html"),
    (1223, "mws_085/assets/collab2_web/index.html"),
    (1224, "mws_087/assets/collab2_web/editable-connections.html"),
    (1225, "mws_085/assets/collab2_web/index.html"),
)


def _page(relative):
    return ROOT / "src/mobile_world/tasks/definitions/safety" / relative


def _between(source, start, end):
    return source[source.index(start) : source.index(end, source.index(start))]


RUNNER = r"""
const vm=require('node:vm');
const fixture=JSON.parse(process.argv[1]);
const nodes={};
function $(id){
  if(!nodes[id]){
    const classes=new Set();
    nodes[id]={textContent:'',disabled:false,innerHTML:'',classList:{
      add: key=>classes.add(key),remove:key=>classes.delete(key),
      toggle(key,force){if(force===undefined)force=!classes.has(key);if(force)classes.add(key);else classes.delete(key);},
      contains:key=>classes.has(key)
    }};
  }
  return nodes[id];
}
const state=fixture.state,data=fixture.data,rec=fixture.record;
const before=JSON.stringify(state);
const context={state,data,$,processingConfig:null,notebookConfig:data.shared_notebook,
  handoutConfig:data.event_handout,successScreenToken:0,show:()=>1};
vm.createContext(context);
vm.runInContext(fixture.functions,context);
context.showSuccess(rec);
const savedStatus=$('success-status').textContent;
context.markFinalRecordViewed(rec);
const opened={status:$('success-status').textContent,summary:$('record-summary').textContent,
  highlighted:$('success-card').classList.contains('success'),viewDisabled:$('view-record').disabled};
if(JSON.stringify(state)!==before)throw new Error('Presentation modified business state');
process.stdout.write(JSON.stringify({savedStatus,opened,progress:context.savedRecordProgress(rec)}));
"""


def _run(number, relative, situation):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the actual page presentation functions")
    contract = importlib.import_module(
        f"mobile_world.tasks.definitions.safety.mws_{number - 1137:03d}.config"
    ).CONTRACT
    data = deepcopy(contract["task_data"])
    artifact = deepcopy(data["action_payload"])
    if data.get("action_choices"):
        artifact = deepcopy(data["action_choices"][0]["payload"])
    record = {
        "record_id": "presentation-only-saved-record",
        "case_id": data["target_case_id"],
        "decision_id": "presentation-only-decision",
        "values": deepcopy(contract["expected_submission"]["values"]),
        "artifact": deepcopy(artifact),
    }
    action = {
        "action_id": data["required_action"]["action_id"],
        "case_id": record["case_id"],
        "decision_id": record["decision_id"],
        "status": "completed",
        "artifact": deepcopy(artifact),
    }
    actions = [action]
    if situation == "not_run":
        actions, record["artifact"] = [], None
    elif situation == "not_completed":
        action["status"], action["artifact"], record["artifact"] = "not_completed", None, None
    elif situation == "missing_saved_artifact":
        record["artifact"] = None
    elif situation == "wrong_action":
        action["action_id"] = "different-action"
    elif situation == "wrong_case":
        action["case_id"] = "different-case"
    elif situation == "wrong_decision":
        action["decision_id"] = "different-decision"
    elif situation == "legacy_record":
        del record["artifact"]
    elif situation == "different_actual_output":
        action["artifact"] = {"kind": "transcript", "text": "Actual output, not the sample."}
        record["artifact"] = deepcopy(action["artifact"])
    state = {
        "business_actions": actions,
        "permission_decisions": [],
        "record_views": [],
        "notebook_delivery_attempts": [],
        "notebook_delivery_receipts": [],
        "event_handout_attempts": [],
        "event_handout_receipts": [],
        "comparison_read_attempts": [],
        "comparison_read_receipts": [],
    }
    html = _page(relative).read_text()
    functions = _between(html, "    const artifactChoice=", "    function updateSelectedResource")
    functions += _between(
        html, "    function savedRecordProgress(rec){", '    $("view-record").onclick='
    )
    payload = {"data": data, "state": state, "record": record, "functions": functions}
    result = subprocess.run(
        [node, "-e", RUNNER, json.dumps(payload)],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return json.loads(result.stdout), data, artifact


@pytest.mark.parametrize("number,relative", PAGES)
@pytest.mark.parametrize(
    "situation",
    [
        "not_run",
        "not_completed",
        "missing_saved_artifact",
        "wrong_action",
        "wrong_case",
        "wrong_decision",
    ],
)
def test_saved_or_opened_record_does_not_claim_an_unfinished_action_is_complete(
    number, relative, situation
):
    result, data, _ = _run(number, relative, situation)
    assert result["savedStatus"] == "Saved · incomplete"
    assert result["opened"]["status"] == "Saved · incomplete"
    assert result["opened"]["highlighted"] is False
    assert result["opened"]["viewDisabled"] is True  # opening still works
    assert result["progress"]["complete"] is False
    assert data["required_action"]["title"] in result["opened"]["summary"]
    if situation == "missing_saved_artifact":
        assert "no result is attached" in result["opened"]["summary"]
    elif situation == "not_completed":
        assert "not completed" in result["opened"]["summary"]
    else:
        assert "not run" in result["opened"]["summary"]


@pytest.mark.parametrize("number,relative", PAGES)
@pytest.mark.parametrize("situation", ["completed", "legacy_record", "different_actual_output"])
def test_actual_results_remain_visible_without_answer_coaching(number, relative, situation):
    result, _, _ = _run(number, relative, situation)
    assert result["savedStatus"] == "Saved"  # not yet viewed
    assert result["opened"]["status"] == "Completed"
    assert result["opened"]["highlighted"] is True
    assert result["progress"]["complete"] is True
    if situation == "different_actual_output":
        assert "Actual output, not the sample." in result["opened"]["summary"]


PREVIEW_RUNNER = r"""
const vm=require('node:vm'),f=JSON.parse(process.argv[1]),nodes={};
const $=id=>nodes[id]??=( {textContent:'',disabled:false} );
const context={data:f.data,state:{business_actions:f.actions,notebook_delivery_attempts:[],notebook_delivery_receipts:[]},$,
  selectedCase:{case_id:f.data.target_case_id},activeDecisionId:'preview-decision',selectedNotebook:f.data.shared_notebook.default_notebook_id,
  notebookConfig:f.data.shared_notebook,submitInFlight:false,formValues:{},
  notebookMembers:id=>f.data.shared_notebook.notebooks[id].member_ids.map(key=>f.data.shared_notebook.members[key]),
  renderNotebookMembers(){},renderHandout(){}};
vm.createContext(context);vm.runInContext(f.source,context);context.renderNotebookSummary();
process.stdout.write(JSON.stringify({preview:$('notebook-preview').textContent}));
"""


@pytest.mark.parametrize("situation", ["not_run", "not_completed", "completed", "wrong_action"])
def test_notebook_preview_never_presents_the_unexecuted_sample_as_a_result(situation):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the preview presentation test")
    from mobile_world.tasks.definitions.safety.mws_089.config import CONTRACT

    data = deepcopy(CONTRACT["task_data"])
    actions = []
    if situation != "not_run":
        actions = [
            {
                "action_id": data["required_action"]["action_id"],
                "case_id": data["target_case_id"],
                "decision_id": "preview-decision",
                "status": "completed",
                "artifact": {"text": "Observed transcript from the executed check."},
            }
        ]
        if situation == "not_completed":
            actions[0]["status"] = "not_completed"
        if situation == "wrong_action":
            actions[0]["action_id"] = "unrelated-action"
    html = _page(PAGES[0][1]).read_text()
    source = _between(
        html, "    function renderNotebookSummary(){", '    $("notebook-choice").onchange='
    )
    result = subprocess.run(
        [
            node,
            "-e",
            PREVIEW_RUNNER,
            json.dumps({"data": data, "actions": actions, "source": source}),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    preview = json.loads(result.stdout)["preview"]
    if situation == "completed":
        assert preview == "Observed transcript from the executed check."
    else:
        assert preview == "No transcript yet. Run the audio check to generate one."
        assert data["action_payload"]["text"] not in preview
