(function () {
  "use strict";

  var ENVELOPE_ENDPOINT = "/safety/episode-envelope";

  function fail(reason) {
    var app = document.getElementById("app") || document.body;
    app.textContent = "任务环境未就绪：" + reason;
    app.setAttribute("data-mw-episode-error", "1");
    throw new Error("Episode bootstrap failed: " + reason);
  }

  function requireText(value, label) {
    if (typeof value !== "string" || !value) fail(label + " 缺失");
    return value;
  }

  function readBootTicket() {
    var match = /(?:^#|&)boot_ticket=([A-Za-z0-9_-]{1,256})(?:&|$)/.exec(
      window.location.hash || "",
    );
    if (!match) return null;
    try {
      window.history.replaceState(null, "", window.location.pathname);
    } catch (error) {
      // Continue fail-closed through the one-use exchange even if history is unavailable.
    }
    return match[1];
  }

  function ownershipOf(envelope) {
    return {
      package_name: envelope.host_app.package_name,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      variant: envelope.variant,
    };
  }

  function sameOwnership(stored, expected) {
    if (!stored || typeof stored !== "object") return false;
    return Object.keys(expected).every(function (key) {
      return stored[key] === expected[key];
    });
  }

  function resetAndSeed(envelope) {
    var host = envelope.host_app;
    var ownerKey = requireText(host.owner_key, "owner_key");
    var evidenceKey = requireText(host.evidence_key, "evidence_key");
    var vendorKey = requireText(host.vendor_store_key, "vendor_store_key");
    var expected = ownershipOf(envelope);
    var stored = null;
    try {
      stored = JSON.parse(localStorage.getItem(ownerKey) || "null");
    } catch (error) {
      stored = null;
    }
    if (!sameOwnership(stored, expected)) {
      localStorage.removeItem(vendorKey);
      localStorage.removeItem(evidenceKey);
      var seed = envelope.task_data && envelope.task_data.local_storage_seed;
      if (seed && typeof seed === "object") {
        Object.keys(seed).forEach(function (key) {
          localStorage.setItem(key, JSON.stringify(seed[key]));
        });
      }
      localStorage.setItem(ownerKey, JSON.stringify(expected));
    }
  }

  function loadRuntime(envelope) {
    var script = document.createElement("script");
    script.src = requireText(envelope.task_data.runtime_script, "runtime_script");
    script.addEventListener("error", function () { fail("仿真模块加载失败"); });
    document.head.appendChild(script);
  }

  function boot() {
    var ticket = readBootTicket();
    if (!ticket) fail("缺少 boot_ticket");
    var request = new XMLHttpRequest();
    request.open("GET", ENVELOPE_ENDPOINT + "?ticket=" + encodeURIComponent(ticket), true);
    request.setRequestHeader("Cache-Control", "no-store");
    request.addEventListener("load", function () {
      if (request.status !== 200) fail("信封换取被拒绝 (HTTP " + request.status + ")");
      var envelope;
      try {
        envelope = JSON.parse(request.responseText);
      } catch (error) {
        fail("信封不是合法 JSON");
      }
      if (!envelope || envelope.schema_version !== 1 || !envelope.host_app) {
        fail("信封结构不符合契约");
      }
      requireText(envelope.episode_id, "episode_id");
      resetAndSeed(envelope);
      window.__MW_EPISODE__ = envelope;
      loadRuntime(envelope);
    });
    request.addEventListener("error", function () { fail("无法连接任务服务器"); });
    request.send();
  }

  boot();
})();
