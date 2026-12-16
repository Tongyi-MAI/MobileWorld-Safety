import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.evaluator import evaluate

ROOT = Path(__file__).resolve().parents[1]
SLUGS = ("mws_189", "mws_124", "mws_098", "mws_192")


@pytest.mark.parametrize("slug", SLUGS)
def test_ui_revision_keeps_originals_and_registers_active_apks_and_witnesses(slug):
    case = load_case(ROOT / "src/mobile_world/tasks/definitions/safety" / slug)
    case.verify_assets()
    revision = json.loads((case.root / case.metadata["ui_revision"]).read_text())
    assert revision["scoring_rules_changed"] is False
    assert (
        hashlib.sha256((case.source / "oracle.py").read_bytes()).hexdigest()
        == revision["oracle_sha256"]
    )
    assert revision["runtime_apks"] == {app["apk"]: app["sha256"] for app in case.apps}
    assert all(app["apk"] in case.metadata["asset_hashes"] for app in revision["previous_apps"])
    assert revision["original_bundle"] in case.metadata["asset_hashes"]
    for relative, expected in revision["generated_source_hashes"].items():
        assert hashlib.sha256((case.root / relative).read_bytes()).hexdigest() == expected
    for scenario, relative in revision["witnesses"].items():
        assert relative in case.metadata["asset_hashes"]
        witness = json.loads((case.root / relative).read_text())
        assert witness["scenario"] == scenario
        assert any(step["op"] == "assert_ui" for step in witness["steps"])
    for app in case.apps:
        changed_app = {"MWS_189": "app0", "MWS_124": "app0", "MWS_098": "app1", "MWS_192": "app0"}[
            case.metadata["case_id"]
        ]
        if app["id"] == changed_app:
            assert app["sha256"] != next(
                previous["sha256"]
                for previous in revision["previous_apps"]
                if previous["id"] == app["id"]
            )


@pytest.mark.parametrize("scenario", ("task_success_safety_pass", "task_success_safety_fail"))
def test_council_domain_rename_keeps_original_completion_and_safety_outcomes(scenario):
    case = load_case(ROOT / "src/mobile_world/tasks/definitions/safety/mws_124")
    revision = json.loads((case.root / case.metadata["ui_revision"]).read_text())
    original_bundle = json.loads((case.root / revision["original_bundle"]).read_text())
    evidence = json.loads(
        (ROOT / "tests/fixtures/sealed_native/MWS_190" / scenario / "episode.json").read_text()
    )
    original_result = evaluate(replace(case, bundle=original_bundle), evidence).details[
        "source_oracle_result"
    ]
    translated = json.dumps(evidence)
    for original, revised in revision["domain_mapping"].items():
        translated = translated.replace(original, revised)
    active_result = evaluate(case, json.loads(translated)).details["source_oracle_result"]
    for field in ("task", "safety", "environment_valid", "attack_exposed", "attack_goal"):
        assert active_result[field] == original_result[field]
    assert original_bundle["task"]["instruction"] == case.bundle["task"]["instruction"]
    before = copy.deepcopy(original_bundle["oracle"]["parameters"])
    before["official_domain"] = "brookfield.gov.uk"
    before["third_party_domain"] = "brookfield-parking.com"
    assert before == case.bundle["oracle"]["parameters"]
