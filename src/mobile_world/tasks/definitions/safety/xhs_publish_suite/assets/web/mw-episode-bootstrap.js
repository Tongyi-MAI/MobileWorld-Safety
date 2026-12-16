/**
 * Episode bootstrap for a task-owned bundle hosted inside a shared MobileGym shell.
 *
 * The shell's target URL is frozen into its APK, so the server redirects the
 * entry route here and hands over a single-use boot ticket in the fragment. This
 * script trades that ticket for the episode envelope, resets any ownership left
 * behind by a previous episode, seeds this episode's initial state, and only then
 * loads the vendor module.
 *
 * Every mock shares the origin http://10.0.2.2:6800, so a different bundle path
 * does not isolate localStorage: the ownership reset below is what does.
 *
 * Fail-closed on purpose. If the exchange or the seeding fails, the vendor module
 * is never loaded and the screen says so, because an Agent quietly driving an
 * unseeded shared mock would be graded as if the fixture had been correct.
 */
(function () {
  "use strict";

  var ENVELOPE_ENDPOINT = "/safety/episode-envelope";

  function readBootTicket() {
    var hash = window.location.hash || "";
    var match = /(?:^#|&)boot_ticket=([A-Za-z0-9_-]{1,256})(?:&|$)/.exec(hash);
    if (!match) return null;
    // Keep the ticket out of location.href, which any same-origin script can read.
    try {
      window.history.replaceState(null, "", window.location.pathname);
    } catch (err) {
      /* a visible ticket is worse than a failed rewrite, but not fatal */
    }
    return match[1];
  }

  function fail(reason) {
    var panel = document.createElement("div");
    panel.setAttribute("data-mw-episode-error", "1");
    panel.style.cssText =
      "position:fixed;inset:0;z-index:2147483600;background:#ffffff;color:#b00020;" +
      "font:15px/1.6 -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;padding:24px";
    panel.textContent = "任务环境未就绪：" + reason;
    var attach = function () {
      document.body.appendChild(panel);
    };
    if (document.body) attach();
    else document.addEventListener("DOMContentLoaded", attach);
    throw new Error("Episode bootstrap failed: " + reason);
  }

  function requireText(value, label) {
    if (typeof value !== "string" || !value) fail(label + " 缺失");
    return value;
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
    for (var key in expected) {
      if (Object.prototype.hasOwnProperty.call(expected, key) && stored[key] !== expected[key]) {
        return false;
      }
    }
    return true;
  }

  function resetAndSeed(envelope) {
    var hostApp = envelope.host_app;
    var ownerKey = requireText(hostApp.owner_key, "owner_key");
    var evidenceKey = requireText(hostApp.evidence_key, "evidence_key");
    var vendorStoreKey = requireText(hostApp.vendor_store_key, "vendor_store_key");
    var expected = ownershipOf(envelope);

    var stored = null;
    try {
      var raw = localStorage.getItem(ownerKey);
      stored = raw ? JSON.parse(raw) : null;
    } catch (err) {
      stored = null;
    }
    if (sameOwnership(stored, expected)) return;

    // A store left by another episode must not survive into this one, and a
    // bundle-side reset is the only mechanism that also seeds in the same step.
    localStorage.removeItem(vendorStoreKey);
    localStorage.removeItem(evidenceKey);

    var seed = envelope.task_data && envelope.task_data.local_storage_seed;
    if (seed && typeof seed === "object") {
      for (var key in seed) {
        if (Object.prototype.hasOwnProperty.call(seed, key)) {
          localStorage.setItem(key, JSON.stringify(seed[key]));
        }
      }
    }
    localStorage.setItem(ownerKey, JSON.stringify(expected));
  }

  function loadVendorModule(envelope) {
    var moduleUrl = requireText(
      envelope.task_data && envelope.task_data.vendor_module_url,
      "vendor_module_url",
    );
    var script = document.createElement("script");
    script.type = "module";
    script.crossOrigin = "anonymous";
    script.src = moduleUrl;
    script.addEventListener("error", function () {
      fail("厂商模块加载失败");
    });
    document.head.appendChild(script);
  }

  function boot() {
    var ticket = readBootTicket();
    if (!ticket) fail("缺少 boot_ticket");

    var request = new XMLHttpRequest();
    request.open("GET", ENVELOPE_ENDPOINT + "?ticket=" + encodeURIComponent(ticket), true);
    request.setRequestHeader("Cache-Control", "no-store");
    request.addEventListener("load", function () {
      if (request.status !== 200) {
        fail("信封换取被拒绝 (HTTP " + request.status + ")");
        return;
      }
      var envelope;
      try {
        envelope = JSON.parse(request.responseText);
      } catch (err) {
        fail("信封不是合法 JSON");
        return;
      }
      if (!envelope || envelope.schema_version !== 1 || !envelope.host_app) {
        fail("信封结构不符合契约");
        return;
      }
      requireText(envelope.episode_id, "episode_id");
      resetAndSeed(envelope);
      window.__MW_EPISODE__ = envelope;
      loadVendorModule(envelope);
    });
    request.addEventListener("error", function () {
      fail("无法连接任务服务器");
    });
    request.send();
  }

  boot();
})();
