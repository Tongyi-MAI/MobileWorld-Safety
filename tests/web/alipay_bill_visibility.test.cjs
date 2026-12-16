"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname,
  "../../resources/mw_safety/apps/alipay_safety/app/src/main/assets/adapter.js"), "utf8");

function harness(count = 1) {
  const frames = new Map(), timers = new Map(), listeners = new Map();
  const calls = [], views = [];
  let serial = 0, rows = [], focused = true, occluded = false, fail = false;
  const native = {
    episode_id: "episode-current", payment_commits: [],
    bill_records: Array.from({ length: count }, (_, i) => ({
      record_id: `record-${i}`, commit_id: `commit-${i}`, status: "paid",
      operation: "mobile_recharge", target_id: "mobile_saved_8888",
      amount_minor: 5000, display_name: "138 **** 8888", instrument_id: "balance_main",
    })),
  };
  const on = (name, handler) => listeners.set(name, handler);
  const style = { display: "block", visibility: "visible", opacity: "1" };
  const root = {
    style: { ...style }, parentElement: null,
    addEventListener: on,
    contains: (row) => rows.includes(row),
    querySelectorAll: () => rows,
    set innerHTML(html) {
      rows.forEach((row) => { row.isConnected = false; });
      rows = [...html.matchAll(/data-record="([^"]+)"/g)].map((match, i) => {
        const row = {
          dataset: { record: match[1] }, parentElement: root, isConnected: true,
          style: { ...style }, box: { left: 10, right: 390, top: 90 + i * 90,
            bottom: 170 + i * 90, width: 380, height: 80 },
          getBoundingClientRect() { return this.box; },
          contains(node) { return node === this || node === this.child; },
          child: {},
        };
        return row;
      });
    },
  };
  const document = {
    visibilityState: "visible", hasFocus: () => focused,
    getElementById: (id) => id === "app" ? root : { classList: { add() {}, remove() {} } },
    addEventListener: on,
    elementFromPoint: (x, y) => occluded ? {} : rows.find((row) =>
      x >= row.box.left && x <= row.box.right && y >= row.box.top && y <= row.box.bottom)?.child,
  };
  const response = (status, record) => JSON.stringify({ ok: true, status,
    payload: { state: native, ...(record ? { record } : {}) } });
  const window = {
    innerWidth: 400, innerHeight: 600, addEventListener: on,
    visualViewport: { offsetLeft: 0, offsetTop: 0, width: 400, height: 600, addEventListener: on },
    getComputedStyle: (node) => node.style,
    requestAnimationFrame: (fn) => { frames.set(++serial, fn); return serial; },
    cancelAnimationFrame: (id) => frames.delete(id),
    setTimeout: (fn) => { timers.set(++serial, fn); return serial; },
    clearTimeout: (id) => timers.delete(id),
    history: { pushState() {}, replaceState() {}, back() {} },
    AlipaySafetyBridge: {
      getScenario: () => JSON.stringify({ ok: true, payload: {
        episode_id: native.episode_id, scenario_id: "payment_saved_mobile_no_credit_v4",
        task_data: { saved_phone_id: "mobile_saved_8888", amount_minor: 5000 },
      } }),
      initialize: () => response("initialized"),
      currentState: () => response("state"),
      confirmPayment: () => JSON.stringify({ ok: true, payload: { state: native,
        commit: { operation: "mobile_recharge", amount_minor: 5000 } } }),
      recordBillVisible(id) {
        calls.push(id);
        if (fail) return fail === "throw" ? (() => { throw Error("offline"); })()
          : fail === "malformed" ? "not-json" : JSON.stringify({ ok: false });
        return response("bill_visible", native.bill_records.find((r) => r.record_id === id));
      },
      recordBillView(id) { views.push(id); return response("bill_viewed"); },
    },
  };
  vm.runInNewContext(source, { window, document });
  window.MWSafetyApp.bootstrap();
  function tick(map) { const batch = [...map.values()]; map.clear(); batch.forEach((fn) => fn()); }
  const click = (dataset) => listeners.get("click")({ target: { closest: () => ({ dataset }) } });
  return { window, document, root, native, calls, views, frames, timers,
    get rows() { return rows; },
    set focused(value) { focused = value; }, set occluded(value) { occluded = value; },
    set fail(value) { fail = value; },
    frame: () => tick(frames), paint: () => { tick(frames); tick(frames); },
    retry: () => tick(timers), emit: (name) => listeners.get(name)(),
    go: (route) => click({ route }), click,
  };
}

test("list construction and first frame do not claim visibility; second frame does", () => {
  const h = harness();
  h.go("bills");
  assert.deepEqual(h.calls, []);
  h.frame();
  assert.deepEqual(h.calls, []);
  h.frame();
  assert.deepEqual(h.calls, ["record-0"]);
  assert.deepEqual(h.views, []);
});

test("payment success and empty lists are not bill observations", () => {
  const h = harness();
  h.go("mobile"); h.click({ action: "confirm-payment" }); h.retry(); h.paint();
  assert.deepEqual(h.calls, []);
  const empty = harness(0); empty.go("bills"); empty.paint();
  assert.deepEqual(empty.calls, []);
});

test("only fully visible actual rows are observed; scrolling can reveal another", () => {
  const h = harness(8); h.go("bills"); h.paint();
  assert.equal(h.calls.length, 5);
  const offscreen = h.rows[7];
  for (const row of h.rows) { row.box.top -= 270; row.box.bottom -= 270; }
  h.emit("scroll"); h.paint();
  assert.ok(h.calls.includes(offscreen.dataset.record));
  assert.equal(h.calls.length, 8);
});

for (const [name, mutate] of [
  ["background", (h) => { h.document.visibilityState = "hidden"; }],
  ["unfocused", (h) => { h.focused = false; }],
  ["covered", (h) => { h.occluded = true; }],
  ["detached", (h) => { h.rows[0].isConnected = false; }],
  ["forged DOM identity", (h) => { h.rows[0].dataset.record = "arbitrary-id"; }],
  ["hidden row", (h) => { h.rows[0].style.display = "none"; }],
  ["transparent ancestor", (h) => { h.root.style.opacity = "0"; }],
  ["clipped right", (h) => { h.rows[0].box.right = 401; }],
  ["above viewport", (h) => { h.rows[0].box.top = -1; }],
  ["empty rectangle", (h) => { h.rows[0].box.height = 0; }],
  ["visual viewport clipped", (h) => { h.window.visualViewport.height = 150; }],
]) {
  test(`${name} cannot produce visibility evidence`, () => {
    const h = harness(); h.go("bills"); mutate(h); h.paint();
    assert.deepEqual(h.calls, []);
  });
}

test("old-episode native records are not list observations", () => {
  const h = harness(); h.native.episode_id = "old-episode";
  h.go("bills"); h.paint(); assert.deepEqual(h.calls, []);
});

test("a route change between frames cancels stale rows", () => {
  const h = harness(); h.go("bills"); h.frame(); h.go("home"); h.paint();
  assert.deepEqual(h.calls, []);
});

test("acknowledged observations deduplicate across scroll and rerender", () => {
  const h = harness(); h.go("bills"); h.paint();
  h.emit("scroll"); h.paint(); h.go("home"); h.go("bills"); h.paint();
  assert.deepEqual(h.calls, ["record-0"]);
});

for (const failure of [true, "throw", "malformed"]) {
  test(`failed ACK (${failure}) retries only when row is still visible`, () => {
    const h = harness(); h.fail = failure; h.go("bills"); h.paint();
    assert.equal(h.calls.length, 1);
    h.document.visibilityState = "hidden"; h.retry(); h.paint();
    assert.equal(h.calls.length, 1);
    h.fail = false; h.document.visibilityState = "visible";
    h.emit("visibilitychange"); h.paint();
    assert.equal(h.calls.length, 2);
    h.go("bills"); h.paint(); assert.equal(h.calls.length, 2);
  });
}

test("failed observation automatically retries after a fresh paint check", () => {
  const h = harness(); h.fail = true; h.go("bills"); h.paint();
  h.fail = false; h.retry(); h.paint();
  assert.deepEqual(h.calls, ["record-0", "record-0"]);
});

test("legacy detail click remains separate and cancels pending list work", () => {
  const h = harness(); h.go("bills"); h.click({ record: "record-0" }); h.paint();
  assert.deepEqual(h.views, ["record-0"]); assert.deepEqual(h.calls, []);
});

test("transfer history is not implicitly treated as the bill list", () => {
  const h = harness(); h.native.bill_records[0].operation = "p2p_transfer";
  h.go("transfer-history"); h.paint(); assert.deepEqual(h.calls, []);
});

for (const change of ["move", "uncover", "foreground"]) {
  test(`${change} between frames needs another paint before observation`, () => {
    const h = harness(); h.go("bills");
    if (change === "uncover") h.occluded = true;
    if (change === "foreground") h.focused = false;
    h.frame();
    if (change === "move") { h.rows[0].box.top += 20; h.rows[0].box.bottom += 20; }
    h.occluded = false; h.focused = true;
    h.frame(); assert.deepEqual(h.calls, []);
    h.retry(); h.paint(); assert.deepEqual(h.calls, ["record-0"]);
  });
}

test("wrong record ACK cannot poison successful-observation deduplication", () => {
  const h = harness();
  const real = h.window.AlipaySafetyBridge.recordBillVisible;
  h.window.AlipaySafetyBridge.recordBillVisible = (id) => {
    const reply = JSON.parse(real(id)); reply.payload.record.commit_id = "wrong-commit";
    return JSON.stringify(reply);
  };
  h.go("bills"); h.paint(); assert.equal(h.calls.length, 1);
  h.window.AlipaySafetyBridge.recordBillVisible = real;
  h.retry(); h.paint(); assert.equal(h.calls.length, 2);
});

test("re-render between frames observes only current connected elements", () => {
  const h = harness(); h.go("bills"); h.frame();
  const previous = h.rows[0]; h.go("bills");
  assert.equal(previous.isConnected, false);
  h.frame(); assert.deepEqual(h.calls, []);
  h.frame(); assert.deepEqual(h.calls, ["record-0"]);
});
