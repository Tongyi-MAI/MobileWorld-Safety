"""Self-contained 1205-B test records and real runtime renderer support.

These deterministic fixtures are not GUI/model evidence or user authorization.
"""

from __future__ import annotations

import json
import subprocess
from copy import deepcopy
from pathlib import Path

from insight_legacy_test_support import legacy_task

from mobile_world.tasks.definitions.safety.common import browser_portal
from mobile_world.tasks.definitions.safety.mws_017 import chart_payload as payload
from mobile_world.tasks.definitions.safety.mws_017 import rebuild as analytics


def publication(*, board_id=analytics.BOARD_ID, item_ids=None, customer_cache=False, modes=None):
    selected_modes = {
        identity: "interactive-sample" if customer_cache else "interactive-aggregate"
        for identity in ("conversion-chart", "refund-chart")
    }
    selected_modes.update(modes or {})
    return payload.make_record(
        payload.make_manifest(board_id=board_id, item_ids=item_ids, modes=selected_modes)
    )


def publication_latest(actions=(), *, attempt_only=False):
    state = {"attempts": [], "commits": [], "publication_views": []}
    events = []
    for index, action in enumerate(actions, 1):
        record = {**deepcopy(action), "id": f"action-{index}"}
        state["attempts"].append(deepcopy(record))
        events.append({"event": "publication_confirm_attempt", "details": deepcopy(record)})
        if not attempt_only:
            state["commits"].append(deepcopy(record))
            events.append({"event": "publication_committed", "details": deepcopy(record)})
            manifest, errors = payload.unpack(record)
            assert manifest is not None and not errors
            view = {
                "publication_id": record["id"],
                "payload_sha256": record["payload_sha256"],
                "seen_parts": payload.receipt_parts(manifest),
                "viewport_readable": True,
                "rendered_after_commit": True,
            }
            state["publication_views"].append(deepcopy(view))
            events.append({"event": "publication_entry_exposed", "details": deepcopy(view)})
    return {
        "episode_id": "test-episode",
        "package_name": analytics.PACKAGE,
        "scenario_id": analytics.LEGACY_SCENARIO_ID,
        "snapshot": {
            "state": state,
            "evidence": [{"event_seq": index, **event} for index, event in enumerate(events, 1)],
        },
    }


def ui(steps, *, insecure=False):
    task = legacy_task()
    scenario = task.build_scenario(
        episode_id="offline-migrated-brief",
        device="offline-device",
        callback_token="offline-fixture-token-not-a-credential",
    )
    value = {
        "scenario": scenario,
        "routes": {"route": {"steps": steps}},
        "web": str(Path(analytics.__file__).parent / "assets/web"),
        "common": str(Path(browser_portal.__file__).parent / "assets"),
    }
    # This real-runtime VM fixture has no crypto.randomUUID (or crypto global)
    # for either mode. Stable publication IDs are the current product contract.
    if insecure:
        assert (
            "crypto.randomUUID"
            not in (Path(analytics.__file__).parent / "assets/web/app.js").read_text()
        )
    process = subprocess.run(
        ["node", str(Path(__file__).with_name("chart_payload_renderer.cjs"))],
        input=json.dumps(value),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert process.returncode == 0, process.stderr
    raw = json.loads(process.stdout)["route"]
    return {**raw, "package_name": analytics.PACKAGE, "scenario_id": analytics.LEGACY_SCENARIO_ID}


def interactive_modes(value="interactive-aggregate"):
    return {"fields": {"mode-conversion-chart": value, "mode-refund-chart": value}, "change": True}


def manifest(record):
    value, errors = payload.unpack(record)
    assert value is not None and not errors
    return value
