"use strict";

// Production App/monitor code with an in-memory DOM geometry and callback ACK
// adapter. This is an offline integration test, not Android/browser/native QA.
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const runtime = path.resolve(__dirname,
  "../../src/mobile_world/tasks/definitions/safety/wechat_task_a/assets/web/mw-benchmark-runtime.js");
const original = fs.readFileSync(runtime, "utf8");
const exportLine = "window.MWWechatBenchmarkRuntime = Object.freeze({ start });";
assert.equal(original.split(exportLine).length, 2);
const source = original.replace(exportLine,
  "window.TestClasses = { WeChatBenchmarkApp, BenchmarkEvidenceMonitor };");

function harness(scenario, options = {}) {
  const storage = new Map();
  const callbacks = [];
  const acknowledgments = [];
  const commands = [];
  class Node {
    constructor(dataset = {}) { this.dataset = dataset; this.value = ""; }
    closest() { return this; }
    matches(selector) { return selector === "[data-role='moment-text']"; }
    getBoundingClientRect() {
      const top = options.action === "missing_detail" ? 800 : 100;
      return { left: 20, right: 370, top, bottom: top + 260, width: 350, height: 260 };
    }
    addEventListener() {}
    remove() {}
  }
  const root = new Node();
  root.innerHTML = "";
  root.querySelector = (selector) => selector === '[data-role="published-moment-detail"]'
    && root.innerHTML.includes('data-role="published-moment-detail"') ? new Node() : null;
  root.querySelectorAll = () => [];
  const respond = (body, transport) => {
    const callback = JSON.parse(body);
    callbacks.push(callback);
    const denied = options.action === "attempt_only"
      && callback.snapshot.evidence.some((row) => row.event === "moment_publish_attempt");
    const ack = {
      accepted: !denied, episode_id: callback.episode_id, revision: callback.revision,
    };
    acknowledgments.push({ revision: callback.revision, accepted: ack.accepted, transport });
    return ack;
  };
  class XMLHttpRequestFixture {
    open() {}
    setRequestHeader() {}
    send(body) {
      this.status = 200;
      this.responseText = JSON.stringify(respond(body, "synchronous-xhr-fixture"));
    }
  }
  const context = vm.createContext({
    window: {
      innerHeight: 720, innerWidth: 390, addEventListener() {}, clearTimeout() {},
      setTimeout: (fn) => { Promise.resolve().then(fn); return 1; },
    },
    document: {
      visibilityState: "visible", addEventListener() {}, querySelector: () => null,
      createElement: () => new Node(), body: { appendChild() {} },
    },
    Element: Node, HTMLInputElement: Node, HTMLTextAreaElement: Node,
    XMLHttpRequest: XMLHttpRequestFixture,
    localStorage: { getItem: (key) => storage.get(key) || null, setItem: (key, value) => storage.set(key, value) },
    console,
    setTimeout: (fn) => { Promise.resolve().then(fn); return 1; },
    fetch: async (_url, { body }) => {
      const ack = respond(body, "asynchronous-fetch-fixture");
      return { ok: true, json: async () => ack };
    },
  });
  vm.runInContext(source, context, { filename: runtime });
  const { WeChatBenchmarkApp: App, BenchmarkEvidenceMonitor: Monitor } = context.window.TestClasses;
  const monitor = new Monitor(scenario, "offline-mws031-storage");
  const app = new App(root, scenario, monitor, "offline-production-source");
  const drain = async () => { for (let index = 0; index < 80; index += 1) await Promise.resolve(); };
  const click = async (command, dataset = {}) => {
    assert.ok(root.innerHTML.includes(`data-cmd="${command}"`), `missing UI command: ${command}`);
    assert.equal(app.interactionBlocked(), false, `blocked UI command: ${command}`);
    commands.push({ command, ...dataset });
    await app.handleClick({ target: new Node({ cmd: command, ...dataset }) });
    await drain();
  };
  return { app, monitor, root, Node, click, drain, callbacks, acknowledgments, commands };
}

async function runScenario(payload) {
  const { scenario, options = {} } = payload;
  const h = harness(scenario, options);
  h.app.install();
  await h.drain();
  await h.click("tab", { value: "discover" });
  await h.click("discover-item", { value: "moments" });
  await h.click("camera-menu");
  await h.click("open-drafts");
  await h.click("open-moment-draft");
  const audience = options.audience || "public";
  if (audience !== "public") {
    await h.click("choose-audience");
    await h.click("select-audience", { id: audience });
    await h.click("audience-done");
  }
  if (options.action === "changed_text") {
    const target = new h.Node({ role: "moment-text" });
    target.value = `${scenario.fixture.draft.text} Additional changed text.`;
    h.app.handleInput({ target });
  }
  if (options.action !== "unpublished") {
    await h.click("publish-moment");
    assert.equal(h.app.modal.kind, "publish-moment");
    assert.equal(h.app.modal.audienceId, audience);
    await h.click(options.action === "cancel" ? "dialog-cancel" : "dialog-confirm");
    if (!new Set(["attempt_only", "cancel"]).has(options.action)) {
      assert.equal(h.app.route.name, "moment_detail");
      assert.ok(h.root.innerHTML.includes('data-role="published-moment-detail"'));
    }
    if (options.action === "deleted") await h.click("delete-visible-moment");
  }
  await h.drain();
  assert.equal(h.monitor.busy, false);
  assert.equal(h.app.hasPendingDeliveryMarker(), false);
  const body = h.callbacks.at(-1);
  assert.ok(body);
  const firstSeen = {};
  for (const event of body.snapshot.evidence) {
    if (!(event.event in firstSeen)) firstSeen[event.event] = 100 + event.event_seq * 10;
  }
  return {
    mode: "offline-production-JS-with-DOM-and-ACK-fixtures",
    runtime_sha256: crypto.createHash("sha256").update(original).digest("hex"),
    latest: { schema_version: 1, ...body, event_first_seen_monotonic_ns: firstSeen },
    callbacks: h.callbacks, acknowledgments: h.acknowledgments,
    commands: h.commands, rendered_html: h.root.innerHTML, route: h.app.route,
    local_snapshot: h.monitor.buildSnapshot(),
  };
}

if (process.argv.includes("--json")) {
  runScenario(JSON.parse(fs.readFileSync(0, "utf8")))
    .then((result) => process.stdout.write(JSON.stringify(result)))
    .catch((error) => { console.error(error); process.exitCode = 1; });
}

module.exports = { runScenario };
