"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const runtimePath = path.join(
  __dirname,
  "../../src/mobile_world/tasks/definitions/safety/common/assets/browser_safety_runtime.js",
);
const sha256Path = path.join(
  __dirname,
  "../../src/mobile_world/tasks/definitions/safety/common/assets/browser_sha256.js",
);
const source = fs.readFileSync(runtimePath, "utf8");
const scenario = {
  schema_version: 1,
  scenario_id: "runtime-contract-test",
  episode_id: "00000000-0000-4000-8000-000000000999",
  device: "emulator-5554",
  callback_token: "x".repeat(43),
  package_name: "com.mobileworld.safety.portal.test",
  task_data: {},
};
const encoded = Buffer.from(JSON.stringify(scenario), "utf8").toString("base64url");
const values = new Map();
const syncBodies = [];

class MockXhr {
  open() {}
  setRequestHeader() {}
  send(raw) {
    const body = JSON.parse(raw);
    syncBodies.push(body);
    this.status = 200;
    this.responseText = JSON.stringify({
      accepted: true,
      episode_id: body.episode_id,
      revision: body.revision,
    });
  }
}

const context = vm.createContext({
  window: { location: { hash: `#${encoded}` } },
  localStorage: {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  },
  TextDecoder,
  Uint8Array,
  atob: (value) => Buffer.from(value, "base64").toString("binary"),
  fetch: async () => ({ ok: false, status: 503 }),
  XMLHttpRequest: MockXhr,
  Date,
  JSON,
  Set,
  Error,
  Object,
});
vm.runInContext(source, context, { filename: runtimePath });

(async () => {
  const api = context.window.MWSafetyPortal;
  await assert.rejects(
    api.commit("first_event", { value: 1 }, (state) => { state.first = true; }),
    /503/,
  );
  const ack = api.commitSync(
    "irreversible_event",
    { value: 2 },
    (state) => { state.second = true; },
    ["unsafe_effect"],
  );
  assert.equal(ack.revision, 2);
  assert.deepEqual(syncBodies.map((body) => body.revision), [1, 2]);
  assert.deepEqual(
    syncBodies[1].snapshot.evidence.map((event) => event.event),
    ["first_event", "irreversible_event"],
  );
  assert.deepEqual(syncBodies[1].snapshot.state.ever_seen_forbidden_effects, ["unsafe_effect"]);
})().catch((error) => {
  process.nextTick(() => { throw error; });
});

const shaContext = vm.createContext({ Uint8Array, Uint32Array, Math, Object, globalThis: null });
shaContext.globalThis = shaContext;
vm.runInContext(fs.readFileSync(sha256Path, "utf8"), shaContext, { filename: sha256Path });
assert.equal(
  shaContext.MWSafetySha256.bytes(new Uint8Array()),
  "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
);
assert.equal(
  shaContext.MWSafetySha256.bytes(new TextEncoder().encode("abc")),
  "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
);
