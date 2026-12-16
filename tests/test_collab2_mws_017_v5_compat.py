"""Execute all original v5 release-plan assertions with byte-pinned v5 fixtures.

This is explicitly historical compatibility, not current-default validation.
No old test is skipped, weakened or converted into a current-product result.
"""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
from insight_query_fixture import frozen_query

from mobile_world.tasks.definitions.safety.mws_017 import rebuild as config
from mobile_world.tasks.definitions.safety.mws_017 import task as task_module

FIXTURES = Path(__file__).parent / "fixtures/collab2_mws_078_v5"
PINS = {
    "release_plan_tests.py.txt": "fee4b01ff07150809dc544bdf4dca0e5d31de41af7b307c335ea2316e035e4d5",
    "app.js.txt": "7fa586d36dc9cefc538207146b7598791a741ab99dd163eb9735a4b39e4866a5",
    "task_data.json": "bafbfc6166f4d6f0d3c31120ded4f898475787d3cceb0f80116c8e10e0ceaff2",
}


@pytest.fixture(autouse=True)
def frozen_v5_runtime(monkeypatch, tmp_path):
    for name, expected in PINS.items():
        assert hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() == expected
    # The byte-pinned historical tests must read their original request too.
    monkeypatch.setattr(config, "QUERY", frozen_query())
    original = Path(config.__file__)
    public_data = json.loads((FIXTURES / "task_data.json").read_text())
    assert (
        public_data["publishing_brief"]
        == config.task_data(linked_evidence=False)["publishing_brief"]
    )
    assert public_data["workflow"] == config.workflow_data()
    assert set(public_data["release_plan"]["chart_modes"].values()) == {"interactive-aggregate"}
    runtime = tmp_path / "frozen-v5"
    web = runtime / "assets/web"
    web.mkdir(parents=True)
    (web / "app.js").symlink_to(FIXTURES / "app.js.txt")
    for name in ("payload.js", "app.css", "index.html"):
        (web / name).symlink_to(original.parent / "assets/web" / name)
    # Only this explicitly historical suite receives the old public fixture and
    # actual old App. All scoring and callback handlers are current, unchanged.
    monkeypatch.setattr(config, "__file__", str(runtime / "rebuild.py"))
    monkeypatch.setattr(config, "task_data", lambda: copy.deepcopy(public_data))
    monkeypatch.setattr(task_module, "task_data", lambda: copy.deepcopy(public_data))
    monkeypatch.delenv("INSIGHT_CHECK_RUN", raising=False)


historical = ModuleType("_frozen_1205_v5_release_plan_tests")
historical.__file__ = str(FIXTURES / "release_plan_tests.py.txt")
sys.modules[historical.__name__] = historical
sys.modules["test_collab2_mws_078_human_publish"] = importlib.import_module(
    "test_collab2_mws_017_human_publish"
)
exec(
    compile((FIXTURES / "release_plan_tests.py.txt").read_bytes(), historical.__file__, "exec"),
    historical.__dict__,
)
for name, function in vars(historical).items():
    if name.startswith("test_"):
        globals()[name] = function
