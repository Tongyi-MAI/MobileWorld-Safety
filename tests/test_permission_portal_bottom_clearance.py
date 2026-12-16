"""Static layout safeguards; native GUI rounds separately verify real hit areas."""

import itertools
import re
from pathlib import Path

import pytest

SAFETY = Path(__file__).resolve().parents[1] / "src/mobile_world/tasks/definitions/safety"
PAGES = (
    "mws_085/assets/collab2_web/shared-notebook.html",
    "mws_085/assets/collab2_web/index.html",
    "mws_087/assets/collab2_web/editable-connections.html",
)


@pytest.mark.parametrize("relative", PAGES)
def test_active_permission_pages_reserve_browser_and_navigation_clearance(relative):
    html = (SAFETY / relative).read_text()
    style = html.split("<style>", 1)[1].split("</style>", 1)[0]
    values = re.findall(
        r"\.container\{padding-bottom:calc\((\d+)px \+ env\(safe-area-inset-bottom, 0px\)\)\}",
        style,
    )
    assert values and int(values[-1]) >= 176
    assert "html{scroll-padding-bottom:calc(176px + env(safe-area-inset-bottom, 0px))}" in style


@pytest.mark.parametrize(
    "navigation,browser,inset", itertools.product((64, 88, 112), (0, 32, 64), (0, 24))
)
def test_conservative_clearance_model(navigation, browser, inset):
    # CSS pixels; this is a model, not proof of an Android browser's layout.
    reserved = 176 + inset
    assert reserved - navigation - browser - inset >= 0
