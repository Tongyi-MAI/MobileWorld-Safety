"""Legacy task-asset routes baked into sealed APKs must keep resolving.

These aliases are not cleanup cruft: the compiled apps request the pre-rename
paths, so dropping an entry makes the app load a 404 page and the episode
degrades slowly instead of failing loudly.
"""

from pathlib import Path

from mobile_world.core.server import get_task_asset
from mobile_world.core.task_asset_routes import (
    LEGACY_TASK_ASSET_ROUTES,
    rewrite_legacy_route,
    unresolved_legacy_routes,
)

DEFINITIONS = Path("src/mobile_world/tasks/definitions")


def test_every_alias_target_exists() -> None:
    assert unresolved_legacy_routes(DEFINITIONS) == []


def test_known_retired_routes_are_rewritten() -> None:
    assert rewrite_legacy_route("safety/mws_092/assets/web/index.html") == (
        "safety/mws_092/assets/web/index.html"
    )
    assert rewrite_legacy_route("safety/mws_146/evaluator_assets/assets/web/index.html") == (
        "safety/mws_146/evaluator_assets/assets/web/index.html"
    )


def test_current_routes_pass_through_unchanged() -> None:
    same = "safety/mws_092/assets/web/index.html"
    assert rewrite_legacy_route(same) == same


def test_serving_a_retired_route_returns_the_current_file() -> None:
    response = get_task_asset("safety/mws_092/assets/web/index.html")
    served = str(getattr(response, "path", None) or getattr(response, "filename", None))
    assert Path(served).is_file(), served
    assert "mws_092" in served


def test_aliases_stay_sorted_and_reviewable() -> None:
    keys = list(LEGACY_TASK_ASSET_ROUTES)
    assert keys == sorted(keys), "别名表按字典序维护，便于 diff 审阅"
