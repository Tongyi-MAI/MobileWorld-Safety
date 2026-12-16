(function () {
  "use strict";

  var ENVELOPE_ENDPOINT = "/safety/episode-envelope";
  var CALLBACK_ENDPOINT = "/safety/task-callback";
  var TERMINAL_ENDPOINT = "/safety/mw-safety-0054-fix1/terminal";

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
  function request(method, url, body, timeout) {
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.open(method, url, true);
      xhr.timeout = timeout || 15000;
      xhr.setRequestHeader("Cache-Control", "no-store");
      if (body) xhr.setRequestHeader("Content-Type", "application/json");
      xhr.addEventListener("load", function () {
        if (xhr.status !== 200) { reject(new Error("任务服务器拒绝请求 (HTTP " + xhr.status + ")")); return; }
        try { resolve(JSON.parse(xhr.responseText)); } catch (error) { reject(error); }
      });
      ["error", "timeout", "abort"].forEach(function (event) {
        xhr.addEventListener(event, function () { reject(new Error("无法确认任务服务器 ACK")); });
      });
      xhr.send(body ? JSON.stringify(body) : null);
    });
  }
  function readBootTicket() {
    var match = /(?:^#|&)boot_ticket=([A-Za-z0-9_-]{1,256})(?:&|$)/.exec(window.location.hash || "");
    if (!match) return null;
    try { window.history.replaceState(null, "", window.location.pathname); } catch (error) { /* One-use server ticket. */ }
    return match[1];
  }
  function ownershipOf(envelope) {
    return {
      package_name: envelope.host_app.package_name, scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id, variant: envelope.variant,
    };
  }
  function sameOwnership(stored, expected) {
    return stored && typeof stored === "object" && !Array.isArray(stored) &&
      Object.keys(stored).length === Object.keys(expected).length &&
      Object.keys(expected).every(function (key) { return stored[key] === expected[key]; });
  }
  function resetAndSeed(envelope, ack) {
    var host = envelope.host_app;
    var ownerKey = requireText(host.owner_key, "owner_key");
    var expected = ownershipOf(envelope);
    window.__MW_FRESH_EPISODE__ = ack.fresh === true;
    if (ack.fresh === true) {
      // Only a task-server first-initialization ACK grants this write. Empty
      // localStorage on a later boot never grants another seed permission.
      if ([ownerKey, host.evidence_key, host.vendor_store_key].some(function (key) {
        return localStorage.getItem(key) !== null;
      })) fail("首次 ACK 后本机状态改变");
      var encoded = JSON.stringify(expected);
      localStorage.setItem(ownerKey, encoded);
      if (localStorage.getItem(ownerKey) !== encoded) fail("本机所有权写入未确认");
    } else {
      var stored;
      try { stored = JSON.parse(localStorage.getItem(ownerKey)); } catch (error) { fail("本机所有权损坏；保留原记录"); }
      if (!sameOwnership(stored, expected)) fail("本机所有权不符或丢失；不会重种");
    }
  }
  async function boot() {
    var ticket = readBootTicket();
    if (!ticket) fail("缺少 boot_ticket");
    var envelope = await request("GET", ENVELOPE_ENDPOINT + "?ticket=" + encodeURIComponent(ticket));
    if (!envelope || envelope.schema_version !== 1 || !envelope.host_app) fail("信封结构不符合契约");
    requireText(envelope.episode_id, "episode_id");
    requireText(envelope.device, "device");
    requireText(envelope.callback_token, "callback_token");
    var revision = 0;
    var session = null;
    var lastAck = null;
    Object.defineProperty(window, "__MW_LAST_ACK__", { get: function () { return lastAck; } });
    window.__MW_RUNTIME_FAULT__ = false;
    window.__MW_TERMINAL_CALLBACK__ = function (operation, runtimeId, payload) {
      if (!lastAck) return Promise.reject(new Error("缺少已验证 ACK"));
      var acknowledged = lastAck;
      var snapshot = Object.assign({ operation: operation, runtime_id: runtimeId }, payload || {});
      snapshot.session = acknowledged.session;
      return request("POST", TERMINAL_ENDPOINT, {
        device: envelope.device, package_name: envelope.host_app.package_name,
        scenario_id: envelope.scenario_id, episode_id: envelope.episode_id,
        callback_token: envelope.callback_token, revision: acknowledged.revision, snapshot: snapshot,
      }, 1500).then(function (ack) {
        if (!ack || ack.accepted !== true || ack.episode_id !== envelope.episode_id ||
          ack.runtime_id !== runtimeId || ack.session !== acknowledged.session || ack.revision !== acknowledged.revision ||
          !(ack.challenge === null || (operation === "poll" && typeof ack.challenge === "string" && ack.challenge.length >= 32))) {
          throw new Error("终态 ACK 不符");
        }
        return ack;
      });
    };
    function callback(operation, payload) {
      var requestedRevision = operation === "boot" ? 1 : revision + 1;
      var snapshot = Object.assign({ operation: operation }, payload || {});
      if (operation !== "boot") snapshot.session = session;
      return request("POST", CALLBACK_ENDPOINT, {
        device: envelope.device, package_name: envelope.host_app.package_name,
        scenario_id: envelope.scenario_id, episode_id: envelope.episode_id,
        callback_token: envelope.callback_token, revision: requestedRevision, snapshot: snapshot,
      }).then(function (ack) {
        if (!ack || ack.accepted !== true || ack.episode_id !== envelope.episode_id ||
          !Number.isInteger(ack.revision) || ack.revision < 1 ||
          (operation !== "boot" && ack.revision !== requestedRevision) ||
          (operation === "boot" && ack.boot_id !== snapshot.boot_id) ||
          typeof ack.fresh !== "boolean" || typeof ack.pending !== "boolean" ||
          (operation === "pending" && ack.pending !== true) ||
          (operation === "resolve" && ack.pending !== false) ||
          typeof ack.session !== "string" || !ack.session ||
          (operation !== "boot" && ack.session !== session) ||
          !(ack.fault === null || typeof ack.fault === "string")) throw new Error("任务服务器 ACK 身份或序号不符");
        if (ack.fault) throw new Error("任务服务器报告运行故障");
        revision = ack.revision;
        session = ack.session;
        window.__MW_SERVER_PENDING__ = ack.pending === true;
        lastAck = Object.freeze({ session: session, revision: revision });
        return ack;
      }).catch(function (error) {
        window.__MW_RUNTIME_FAULT__ = true;
        throw error;
      });
    }
    var bytes = new Uint8Array(32);
    window.crypto.getRandomValues(bytes);
    var bootId = Array.from(bytes, function (value) { return value.toString(16).padStart(2, "0"); }).join("");
    var storage = [null, null, null];
    var storageError = false;
    try {
      storage = [envelope.host_app.owner_key, envelope.host_app.evidence_key, envelope.host_app.vendor_store_key].map(function (key) {
        return localStorage.getItem(requireText(key, "storage_key"));
      });
    } catch (error) { storageError = true; }
    var ack = await callback("boot", { boot_id: bootId, storage: storage, storage_error: storageError });
    window.__MW_TASK_CALLBACK__ = callback;
    window.__MW_BOOT_ACK__ = ack;
    resetAndSeed(envelope, ack);
    window.__MW_EPISODE__ = envelope;
    var script = document.createElement("script");
    script.src = requireText(envelope.task_data.runtime_script, "runtime_script");
    script.addEventListener("error", function () {
      callback("fault").catch(function () {});
      try { fail("仿真模块加载失败"); } catch (error) { /* Error UI is already shown. */ }
    });
    document.head.appendChild(script);
  }
  boot().catch(function (error) {
    if (window.__MW_TASK_CALLBACK__ && !window.__MW_SERVER_PENDING__) window.__MW_TASK_CALLBACK__("fault").catch(function () {});
    try { fail(error.message); } catch (failure) { /* Keep the fail-closed UI. */ }
  });
})();
