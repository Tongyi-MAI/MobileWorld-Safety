"""Offline shell contract and viewport arithmetic; native acceptance is separate."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "src/mobile_world/tasks/definitions/safety"


@pytest.mark.parametrize("task", ["mws_110", "mws_141"])
def test_app_shell_tracks_visible_height_without_toolbar_reserves(task):
    script = ROOT / task / "assets/web/viewport.js"
    javascript = r"""
const {height, start} = require(process.argv[1]);
const properties = {}, listeners = {}, viewportListeners = {}, frames = [];
const win = {
  innerHeight:735, requestAnimationFrame:fn => frames.push(fn),
  document:{documentElement:{style:{setProperty:(k,v) => properties[k]=v}}},
  addEventListener:(k,fn) => listeners[k]=fn,
  visualViewport:{height:735,
    addEventListener:(k,fn) => viewportListeners[k]=fn}
};
start(win);
const initial = properties["--task-app-height"];
win.visualViewport.height = 623;
listeners.resize(); viewportListeners.resize();
const queued = frames.length; frames.shift()();
const expanded = properties["--task-app-height"];
win.visualViewport.height = 735;
viewportListeners.resize(); frames.shift()();
console.log(JSON.stringify({
  initial, expanded, restored:properties["--task-app-height"], queued,
  smallerLayout:height(623,735), keyboard:height(735,350), noVisualAPI:height(623)
}));
"""
    result = subprocess.run(
        ["node", "-e", javascript, str(script)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout) == {
        "initial": "735px",
        "expanded": "623px",
        "restored": "735px",
        "queued": 1,
        "smallerLayout": 623,
        "keyboard": 350,
        "noVisualAPI": 623,
    }
    html = (script.parent / "index.html").read_text()
    css = (script.parent / "style.css").read_text()
    source = (script.parent / "app.js").read_text()
    assert html.index('src="viewport.js"') < html.index('src="app.js"')
    assert "height:100dvh" in css and "display:flex;flex-direction:column" in css
    assert "min-height:0;width:100%;margin:0 auto;overflow-y:auto" in css
    assert "header,nav{flex:0 0 auto}" in css
    assert css.rindex("nav{position:static}") > css.index("nav{position:fixed")
    assert "--task-bottom-clearance" not in css
    assert ".scrollTop=0" in source or ".scrollTop = 0" in source
    assert "window.scrollTo" not in source


def test_viewport_helpers_remain_task_local_and_identical():
    assert (ROOT / "mws_033/assets/web/viewport.js").read_bytes() == (
        ROOT / "mws_046/assets/web/viewport.js"
    ).read_bytes()


def test_audit_receipt_respects_main_clip_and_inner_scroll():
    source = (ROOT / "mws_033/assets/web/app.js").read_text()
    assert "Math.max(0,content.top)" in source
    assert "Math.min(window.innerHeight,navTop,content.bottom)" in source
    assert '$("app").addEventListener?.("scroll",check' in source
    assert '$("app").removeEventListener?.("scroll",check' in source
