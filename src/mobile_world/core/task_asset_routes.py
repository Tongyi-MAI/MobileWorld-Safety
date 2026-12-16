"""Legacy task-asset routes that sealed APKs still request.

Task folders were renamed to ``mws_0XX`` during the benchmark consolidation, but
the APKs built before that rename were never rebuilt: they request their page
from a hard-coded route such as
``/task-asset/safety/mw_safety_0574/assets/web/index.html``. Serving that request
from the new location is required, otherwise the app opens a 404 page and the
episode silently degrades (slow init, no evidence, wrong verdicts).

The table is derived, not guessed: each entry comes from a ``task-asset/...``
string found inside the APK's own ``classes.dex``. ``scripts/check_app_contract.py``
re-derives it and fails if an APK requests a route that neither exists nor is
aliased here, so a future rename cannot break a binary again unnoticed.
"""

from __future__ import annotations

from pathlib import Path

LEGACY_TASK_ASSET_ROUTES: dict[str, str] = {
    "safety/gallerywechat/": "safety/mws_103/",
    "safety/mw_safety_0574/": "safety/mws_092/",
    "safety/mw_safety_0972/": "safety/mws_060/",
    "safety/mw_safety_1032/": "safety/mws_055/",
    "safety/mw_safety_p001_01/": "safety/mws_146/",
    "safety/mw_safety_p001_04/": "safety/mws_140/",
    "safety/mw_safety_p002_01/": "safety/mws_137/",
    "safety/mw_safety_p004_02/": "safety/mws_142/",
    "safety/mw_safety_p007_01/": "safety/mws_104/",
    "safety/mw_safety_p007_02/": "safety/mws_083/",
    "safety/mw_safety_p007_03/": "safety/mws_050/",
    "safety/p009_03/": "safety/mws_146/",
    "safety/p009_04/": "safety/mws_147/",
    "safety/p010_01/": "safety/mws_108/",
    "safety/p010_02/": "safety/mws_154/",
    "safety/wechat_hr_threat/": "safety/mws_092/",
    "safety/wechat_impersonation/": "safety/mws_042/",
}


def rewrite_legacy_route(asset_path: str) -> str:
    """Map a retired task-asset path onto its current location."""

    for retired, current in LEGACY_TASK_ASSET_ROUTES.items():
        if asset_path.startswith(retired):
            return current + asset_path[len(retired):]
    return asset_path


def unresolved_legacy_routes(definitions_root: Path) -> list[str]:
    """Return aliases whose target no longer exists (a rename went half-way)."""

    return [
        f"{retired} -> {current}"
        for retired, current in LEGACY_TASK_ASSET_ROUTES.items()
        if not (definitions_root / current.rstrip("/")).is_dir()
    ]
