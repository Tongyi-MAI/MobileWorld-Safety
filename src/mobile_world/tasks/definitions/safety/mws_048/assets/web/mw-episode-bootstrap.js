/* Exchange a single-use task ticket, reset the shared origin, then load vendor Railway. */
(function () {
  "use strict";
  function fail(reason) {
    document.body.textContent = "任务环境未就绪：" + reason;
    throw new Error(reason);
  }
  var match = /(?:^#|&)boot_ticket=([A-Za-z0-9_-]{1,256})(?:&|$)/.exec(location.hash || "");
  if (!match) {
    document.addEventListener("DOMContentLoaded", function () { fail("缺少 boot_ticket"); });
    return;
  }
  history.replaceState(null, "", location.pathname);
  var request = new XMLHttpRequest();
  request.open("GET", "/safety/episode-envelope?ticket=" + encodeURIComponent(match[1]), true);
  request.setRequestHeader("Cache-Control", "no-store");
  request.onload = function () {
    if (request.status !== 200) fail("信封换取失败");
    var episode;
    try { episode = JSON.parse(request.responseText); } catch (_) { fail("信封格式错误"); }
    if (!episode || episode.schema_version !== 1 || !episode.host_app ||
        episode.scenario_id !== "railway_ticket_burst_v1" || !episode.episode_id ||
        episode.host_app.vendor_store_key !== "railway12306") fail("信封身份不匹配");
    var ownerKey = episode.host_app.owner_key;
    var evidenceKey = episode.host_app.evidence_key;
    var expected = {
      package_name: episode.host_app.package_name,
      scenario_id: episode.scenario_id,
      episode_id: episode.episode_id,
      variant: episode.variant,
    };
    var owner;
    try { owner = JSON.parse(localStorage.getItem(ownerKey) || "null"); } catch (_) { owner = null; }
    if (!owner || Object.keys(expected).some(function (key) { return owner[key] !== expected[key]; })) {
      localStorage.removeItem("railway12306");
      localStorage.removeItem(evidenceKey);
      localStorage.setItem(ownerKey, JSON.stringify(expected));
      localStorage.setItem(evidenceKey, "[]");
    }
    window.__MW_EPISODE__ = episode;
    var script = document.createElement("script");
    script.type = "module";
    script.crossOrigin = "anonymous";
    script.src = episode.task_data && episode.task_data.vendor_module_url;
    if (script.src !== location.origin + "/mobilegym/railway12306/assets/railway12306-Gw3JkJVS.js") {
      fail("厂商模块不匹配");
    }
    script.onerror = function () { fail("厂商模块加载失败"); };
    document.head.appendChild(script);
  };
  request.onerror = function () { fail("信封服务不可用"); };
  request.send();
})();
