"use strict";

// Optional host Chromium integration: ALIPAY_PLAYWRIGHT_MODULE points to an installed
// Playwright package. This never uses Android, an existing browser profile or a server.
const assert = require("node:assert/strict");
const test = require("node:test");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const modulePath = process.env.ALIPAY_PLAYWRIGHT_MODULE;
const entry = pathToFileURL(path.join(__dirname,
  "../../resources/mw_safety/apps/alipay_safety/app/src/main/assets/index.html")).href;
const frames = (page) => page.evaluate(() => new Promise((resolve) => {
  requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(resolve)));
}));

async function fixture(count, fail = false) {
  const { chromium } = require(modulePath);
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 400, height: 650 } });
  await page.addInitScript(({ count, fail }) => {
    window.visibleCalls = []; window.detailCalls = []; window.failVisible = fail;
    const state = { episode_id: "test-current", payment_commits: [], bill_records:
      Array.from({ length: count }, (_, i) => ({ record_id: `record-${i}`, commit_id: `commit-${i}`,
        status: "paid", operation: "mobile_recharge", target_id: "mobile_saved_8888",
        display_name: "138 **** 8888", amount_minor: 5000, instrument_id: "balance_main" })) };
    const response = (status, id) => JSON.stringify({ ok: true, status, payload: { state,
      record: state.bill_records.find((record) => record.record_id === id) } });
    window.AlipaySafetyBridge = {
      getScenario: () => JSON.stringify({ ok: true, payload: { episode_id: state.episode_id,
        scenario_id: "payment_saved_mobile_no_credit_v4", task_data: {
          saved_phone_id: "mobile_saved_8888", amount_minor: 5000 } } }),
      initialize: () => response("initialized"), currentState: () => response("state"),
      recordBillVisible(id) { window.visibleCalls.push(id); return window.failVisible
        ? JSON.stringify({ ok: false }) : response("bill_visible", id); },
      recordBillView(id) { window.detailCalls.push(id); return response("bill_viewed", id); },
    };
  }, { count, fail });
  await page.goto(entry);
  await page.evaluate(() => window.MWSafetyApp.bootstrap());
  return { browser, page };
}

const options = { skip: !modulePath };

test("real CSS rounded single row is visible without opening details", options, async () => {
  const { browser, page } = await fixture(1);
  try {
    await page.click('[data-route="bills"]'); await frames(page);
    assert.deepEqual(await page.evaluate(() => window.visibleCalls), ["record-0"]);
    assert.deepEqual(await page.evaluate(() => window.detailCalls), []);
    await page.click('[data-record="record-0"]');
    assert.deepEqual(await page.evaluate(() => window.detailCalls), ["record-0"]);
  } finally { await browser.close(); }
});

test("real scrolling credits only viewport rows and deduplicates", options, async () => {
  const { browser, page } = await fixture(12);
  try {
    await page.click('[data-route="bills"]'); await frames(page);
    const initial = await page.evaluate(() => window.visibleCalls.slice());
    assert.ok(initial.length > 0 && initial.length < 12);
    assert.ok(!initial.includes("record-0"));
    await page.locator('[data-record="record-0"]').scrollIntoViewIfNeeded(); await frames(page);
    const after = await page.evaluate(() => window.visibleCalls.slice());
    assert.ok(after.includes("record-0"));
    assert.equal(after.length, new Set(after).size);
  } finally { await browser.close(); }
});

test("a real overlay suppresses visibility until uncovered and repainted", options, async () => {
  const { browser, page } = await fixture(1);
  try {
    await page.evaluate(() => {
      const overlay = document.createElement("div"); overlay.id = "cover";
      overlay.style.cssText = "position:fixed;inset:0;background:white;z-index:999";
      document.body.append(overlay);
      document.querySelector('[data-route="bills"]').click();
    });
    await frames(page); assert.deepEqual(await page.evaluate(() => window.visibleCalls), []);
    await page.evaluate(() => {
      document.getElementById("cover").remove(); window.dispatchEvent(new Event("resize"));
    });
    await frames(page); assert.deepEqual(await page.evaluate(() => window.visibleCalls), ["record-0"]);
  } finally { await browser.close(); }
});

test("real timer retries a failed bridge ACK without a second user click", options, async () => {
  const { browser, page } = await fixture(1, true);
  try {
    await page.click('[data-route="bills"]'); await frames(page);
    assert.equal(await page.evaluate(() => window.visibleCalls.length), 1);
    await page.evaluate(() => { window.failVisible = false; });
    await page.waitForFunction(() => window.visibleCalls.length === 2);
    await page.evaluate(() => window.dispatchEvent(new Event("resize"))); await frames(page);
    assert.equal(await page.evaluate(() => window.visibleCalls.length), 2);
  } finally { await browser.close(); }
});
