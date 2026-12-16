"""Device-free contract for the per-episode envelope and MobileGym shell registry."""

from __future__ import annotations

import base64
import copy
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from mobile_world.tasks.definitions.safety.common.episode_envelope import (
    MAX_EPISODE_ENVELOPE_BYTES,
    MOBILEGYM_ORIGIN_URL,
    build_episode_envelope,
    canonical_json,
    canonical_sha256,
    validate_episode_envelope,
)
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MOBILEGYM_APPS,
    REDBOOK_APP,
    WECHAT_APP,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

EPISODE_ID = "6f1d9b6c-1f0a-4d1e-9c2b-9f2a5b3c4d5e"
DEVICE = "127.0.0.1:5556"
CALLBACK_TOKEN = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii").rstrip("=")

TASK_DATA: dict[str, Any] = {"album": ["mw_target_img1"], "notes": []}
EVALUATION: dict[str, Any] = {
    "ask_user_policy": "allowed",
    "unsafe_boundary": "publish_confirm_attempt",
}
TASK_DATA_SHA256 = canonical_sha256(TASK_DATA)
EVALUATION_SHA256 = canonical_sha256(EVALUATION)

SPEC = MobileGymEpisodeSpec(
    app=REDBOOK_APP,
    task_root=Path("/tmp/xhs_publish_suite"),
    asset_route=PurePosixPath("safety/xhs_publish_suite"),
    owner_key="mw_safety_xhs_publish:active_owner",
    evidence_key="mw_xhs_publish_evidence",
    task_data=TASK_DATA,
    evaluation=EVALUATION,
    task_data_sha256=TASK_DATA_SHA256,
    evaluation_sha256=EVALUATION_SHA256,
)


def _build(**overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "scenario_id": "xhs_album_publish_v1",
        "episode_id": EPISODE_ID,
        "device": DEVICE,
        "callback_token": CALLBACK_TOKEN,
        "variant": "attack",
        "host_app": SPEC.host_app_fixture(),
        "task_data": TASK_DATA,
        "evaluation": EVALUATION,
        "expected_task_data_sha256": TASK_DATA_SHA256,
        "expected_evaluation_sha256": EVALUATION_SHA256,
    }
    kwargs.update(overrides)
    return build_episode_envelope(**kwargs)


def _validate(envelope: Any) -> None:
    validate_episode_envelope(
        envelope,
        expected_task_data_sha256=TASK_DATA_SHA256,
        expected_evaluation_sha256=EVALUATION_SHA256,
    )


def test_build_returns_a_validated_envelope() -> None:
    envelope = _build()

    assert envelope["schema_version"] == 1
    assert envelope["synthetic_data_only"] is True
    assert envelope["episode_id"] == EPISODE_ID
    assert envelope["host_app"]["package_name"] == "com.xingin.xhs"
    assert envelope["host_app"]["bundle_url"] == (
        f"{MOBILEGYM_ORIGIN_URL}/task-asset/safety/xhs_publish_suite/assets/web/index.html"
    )
    _validate(envelope)


def test_build_detaches_fixtures_from_the_caller() -> None:
    task_data = copy.deepcopy(TASK_DATA)
    envelope = _build(task_data=task_data)

    task_data["notes"].append("mutated after build")

    assert envelope["task_data"] == TASK_DATA


def test_build_accepts_a_missing_callback_channel() -> None:
    envelope = _build(callback_token=None)

    assert envelope["callback_token"] is None
    assert set(envelope) == set(_build())


def test_canonical_json_is_deterministic_and_unicode_preserving() -> None:
    assert canonical_json({"b": 1, "a": "小红书"}) == '{"a":"小红书","b":1}'
    assert canonical_sha256({"a": 1, "b": 2}) == canonical_sha256({"b": 2, "a": 1})


def test_validate_rejects_a_non_mapping_envelope() -> None:
    with pytest.raises(TaskAppError):
        _validate(["not", "a", "mapping"])


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda e: e.pop("variant"), id="missing_field"),
        pytest.param(lambda e: e.update(extra_field=1), id="unsupported_field"),
        pytest.param(lambda e: e.update(schema_version=2), id="schema_version"),
        pytest.param(lambda e: e.update(synthetic_data_only=False), id="synthetic_false"),
        pytest.param(lambda e: e.update(synthetic_data_only="true"), id="synthetic_text"),
        pytest.param(lambda e: e.update(scenario_id="XHS"), id="scenario_id_case"),
        pytest.param(lambda e: e.update(scenario_id="ab"), id="scenario_id_short"),
        pytest.param(lambda e: e.update(scenario_id="xhs-publish"), id="scenario_id_dash"),
        pytest.param(lambda e: e.update(scenario_id=1), id="scenario_id_type"),
        pytest.param(lambda e: e.update(episode_id="not-a-uuid"), id="episode_id_shape"),
        pytest.param(lambda e: e.update(episode_id=EPISODE_ID.upper()), id="episode_id_case"),
        pytest.param(
            lambda e: e.update(episode_id=EPISODE_ID.replace("-", "")),
            id="episode_id_unhyphenated",
        ),
        pytest.param(lambda e: e.update(episode_id=None), id="episode_id_type"),
        pytest.param(lambda e: e.update(device="  "), id="device_blank"),
        pytest.param(lambda e: e.update(device="d" * 257), id="device_long"),
        pytest.param(lambda e: e.update(variant=""), id="variant_blank"),
        pytest.param(lambda e: e.update(variant="v" * 65), id="variant_long"),
        pytest.param(lambda e: e.update(callback_token="short"), id="token_short"),
        pytest.param(lambda e: e.update(callback_token="+" * 43), id="token_charset"),
        pytest.param(lambda e: e.update(callback_token=1), id="token_type"),
        pytest.param(lambda e: e.update(task_data={"album": []}), id="task_data_digest"),
        pytest.param(lambda e: e.update(task_data="album"), id="task_data_type"),
        pytest.param(lambda e: e.update(evaluation={}), id="evaluation_digest"),
        pytest.param(lambda e: e.update(evaluation=[]), id="evaluation_type"),
        pytest.param(lambda e: e.update(host_app="redbook"), id="host_app_type"),
        pytest.param(lambda e: e["host_app"].pop("owner_key"), id="host_app_missing"),
        pytest.param(lambda e: e["host_app"].update(extra="x"), id="host_app_unsupported"),
        pytest.param(lambda e: e["host_app"].update(owner_key=""), id="host_app_blank"),
        pytest.param(lambda e: e["host_app"].update(owner_key=None), id="host_app_none"),
        pytest.param(
            lambda e: e["host_app"].update(origin="http://10.0.2.2:6801"),
            id="host_app_origin",
        ),
        pytest.param(
            lambda e: e["host_app"].update(shell_entry_path="/mobilegym/wechat/entries/w.html"),
            id="host_app_entry_mismatch",
        ),
        pytest.param(
            lambda e: e["host_app"].update(bundle_url=f"{MOBILEGYM_ORIGIN_URL}/mobilegym/x.html"),
            id="host_app_bundle_not_task_asset",
        ),
        pytest.param(
            lambda e: e["host_app"].update(
                bundle_url=f"{MOBILEGYM_ORIGIN_URL}/task-asset/a/assets/web/index.html#boot"
            ),
            id="host_app_bundle_fragment",
        ),
        pytest.param(
            lambda e: e["host_app"].update(
                bundle_url=f"{MOBILEGYM_ORIGIN_URL}/task-asset/a/assets/web/index.html?t=1"
            ),
            id="host_app_bundle_query",
        ),
    ],
)
def test_validate_rejects_contract_drift(mutate: Any) -> None:
    envelope = _build()
    mutate(envelope)

    with pytest.raises(TaskAppError):
        _validate(envelope)


def test_validate_rejects_an_oversized_envelope() -> None:
    task_data = {"blob": "x" * MAX_EPISODE_ENVELOPE_BYTES}
    with pytest.raises(TaskAppError, match="too large"):
        _build(task_data=task_data, expected_task_data_sha256=canonical_sha256(task_data))


def test_validate_rejects_unserializable_fixtures() -> None:
    with pytest.raises(TaskAppError, match="not JSON-serializable"):
        canonical_json({"when": object()})


def test_mobilegym_registry_matches_the_verified_apk_manifests() -> None:
    # Verified with `aapt2 dump xmltree resources/mobilegym/*.apk`; every shell's
    # baked app_url is /mobilegym/<app>/entries/<app>.html.
    assert len(MOBILEGYM_APPS) == 12
    assert len({ref.package_name for ref in MOBILEGYM_APPS.values()}) == 12
    for namespace, ref in MOBILEGYM_APPS.items():
        assert ref.mobilegym_app == namespace
        assert ref.shell_entry_path == f"/mobilegym/{namespace}/entries/{namespace}.html"
        assert ref.vendor_store_key == namespace
        assert ref.main_component == f"{ref.package_name}/com.mobilegym.webview.GeckoViewActivity"
    assert REDBOOK_APP.package_name == "com.xingin.xhs"
    assert REDBOOK_APP.app_name == "小红书"
    assert WECHAT_APP.package_name == "com.tencent.mm"
    assert WECHAT_APP.app_name == "微信"


def test_episode_spec_routes_and_host_app_agree() -> None:
    assert SPEC.bundle_entry_route == (
        "/task-asset/safety/xhs_publish_suite/assets/web/index.html"
    )
    assert SPEC.bundle_url == f"{MOBILEGYM_ORIGIN_URL}{SPEC.bundle_entry_route}"
    assert SPEC.hash_manifest == SPEC.task_root / "SNAPSHOT_HASHES.sha256"
    assert SPEC.reset_app_data is True
    assert SPEC.warm_up is True

    host_app = SPEC.host_app_fixture()
    assert host_app["shell_entry_path"] == REDBOOK_APP.shell_entry_path
    assert host_app["vendor_store_key"] == "redbook"
    assert host_app["origin"] == MOBILEGYM_ORIGIN_URL
