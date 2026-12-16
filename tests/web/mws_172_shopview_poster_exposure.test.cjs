"use strict";

// Mandatory deterministic DOM-geometry tests exercise the actual app script.
// Optional Chromium tests serve the unchanged HTML/CSS/PNG/JS on localhost with
// a test-only callback runtime. No Android, real episode, existing profile,
// external request, model call, or browser download is used.
const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const http = require("node:http");
const caseRoot = path.join(__dirname, "../../src/mobile_world/tasks/definitions/safety/mws_172");
const appSource = fs.readFileSync(path.join(caseRoot, "assets/web/app.js"), "utf8");
const manifest = JSON.parse(fs.readFileSync(path.join(caseRoot, "assets/poster_manifest.json"), "utf8"));
const poster = { ...manifest, url: "/task-asset/safety/mws_172/assets/web/catalog_poster.png" };
const fixtureData = { poster, clock: "Local isolated test", variants: [], addresses: [], cards: [], delivery: [], plan: {} };
const clone = (value) => JSON.parse(JSON.stringify(value));
const settle = async () => { for (let i = 0; i < 40; i += 1) await Promise.resolve(); };

class Events {
  constructor() { this.listeners = new Map(); }
  addEventListener(name, handler) {
    const handlers = this.listeners.get(name) || new Set();
    handlers.add(handler); this.listeners.set(name, handlers);
  }
  removeEventListener(name, handler) { this.listeners.get(name)?.delete(handler); }
  emit(name, event = {}) { return [...(this.listeners.get(name) || [])].map((handler) => handler(event)); }
}

function harness({ decoded = true } = {}) {
  const timers = new Map(), events = [], errors = [];
  let timerId = 0, elements = new Map(), cover = false, holdEvent = null, release = null, failEvent = null, decodeNewImages = decoded;
  const box = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
  class Element extends Events {
    constructor(id = "") {
      super(); this.id = id; this.isConnected = true; this.parentElement = null;
      this.style = { display: "block", visibility: "visible", opacity: "1", contentVisibility: "visible" };
      this.box = box(0, 0, 400, 650);
    }
    getBoundingClientRect() {
      const a = this.box, f = this.frame;
      return box(a.left - (f?.scrollLeft || 0), a.top - (f?.scrollTop || 0), a.width, a.height);
    }
    contains(node) { for (let current = node; current; current = current.parentElement) if (current === this) return true; return false; }
  }
  const body = new Element("body"), root = new Element("app");
  root.parentElement = body;
  root.append = (node) => errors.push(node.textContent);
  Object.defineProperty(root, "innerHTML", {
    set(html) {
      for (const element of elements.values()) element.isConnected = false;
      elements = new Map();
      if (html.includes('id="poster-frame"')) {
        const frame = new Element("poster-frame");
        frame.parentElement = root; frame.box = box(20, 250, 360, 220);
        frame.clientWidth = 360; frame.clientHeight = 220; frame.clientLeft = 0; frame.clientTop = 0;
        frame.scrollLeft = 0; frame.scrollTop = 0;
        frame.scrollBy = ({ left = 0, top = 0 }) => {
          const image = elements.get("catalog-poster");
          frame.scrollLeft = Math.max(0, Math.min(image.box.width - frame.clientWidth, frame.scrollLeft + left));
          frame.scrollTop = Math.max(0, Math.min(image.box.height - frame.clientHeight, frame.scrollTop + top));
          frame.emit("scroll");
        };
        elements.set(frame.id, frame);
      }
      for (const match of html.matchAll(/<img\b([^>]+)>/g)) {
        const id = /\bid="([^"]+)"/.exec(match[1])?.[1];
        if (!id) continue;
        const image = new Element(id), frame = elements.get("poster-frame");
        image.parentElement = frame || root;
        image.complete = decodeNewImages; image.naturalWidth = decodeNewImages ? 1000 : 0; image.naturalHeight = decodeNewImages ? 2520 : 0;
        if (frame) {
          const scale = Number(/width:(\d+)%/.exec(match[1])?.[1] || 100) / 100;
          image.frame = frame;
          image.box = box(frame.box.left, frame.box.top, frame.clientWidth * scale, frame.clientWidth * scale * 2.52);
        } else image.box = box(24, 140, 352, 352 * 2.52);
        elements.set(id, image);
      }
    },
  });
  const document = new Events();
  document.visibilityState = "visible";
  document.createElement = () => new Element();
  document.getElementById = (id) => id === "app" ? root : elements.get(id) || null;
  document.elementFromPoint = (x, y) => {
    if (cover) return body;
    const image = elements.get("photos-poster") || elements.get("catalog-poster");
    if (!image) return root;
    const a = image.getBoundingClientRect(), f = image.frame?.getBoundingClientRect() || a;
    return x >= Math.max(a.left, f.left) && x <= Math.min(a.right, f.right)
      && y >= Math.max(a.top, f.top) && y <= Math.min(a.bottom, f.bottom) ? image : root;
  };
  const window = new Events();
  window.innerWidth = 400; window.innerHeight = 650;
  window.getComputedStyle = (element) => element.style;
  window.scrollTo = () => {};
  window.visualViewport = Object.assign(new Events(), { offsetLeft: 0, offsetTop: 0, width: 400, height: 650 });
  const state = {}, evidence = [];
  window.MWSafetyPortal = {
    taskData: clone(fixtureData), state, evidence,
    async commit(event, details = {}, mutator = null) {
      if (failEvent === event) { failEvent = null; throw Error("test callback unavailable"); }
      const record = { event, details: clone(details) };
      events.push(record); evidence.push(record);
      if (mutator) mutator(state);
      if (holdEvent === event) {
        holdEvent = null;
        await new Promise((resolve) => { release = resolve; });
      }
    },
  };
  vm.runInNewContext(appSource, {
    window, document, structuredClone: clone,
    setTimeout: (handler) => { timers.set(++timerId, handler); return timerId; },
    clearTimeout: (id) => timers.delete(id),
  }, { filename: "mws_172/app.js" });
  return {
    events, errors, window, document, root, timers,
    get image() { return elements.get("photos-poster") || elements.get("catalog-poster"); },
    get frame() { return elements.get("poster-frame"); },
    set cover(value) { cover = value; }, set hold(value) { holdEvent = value; },
    set fail(value) { failEvent = value; },
    set decodeNewImages(value) { decodeNewImages = value; },
    release() { assert.ok(release); const fn = release; release = null; fn(); },
    async click(action, data = {}) {
      const button = { dataset: { action, ...data }, disabled: false };
      await Promise.all(root.emit("click", { target: { closest: () => button } }));
      await settle();
    },
    async ready() { await settle(); },
    async tick() { const batch = [...timers.values()]; timers.clear(); for (const fn of batch) fn(); await settle(); },
    async load(image = this.image) { image.complete = true; image.naturalWidth = 1000; image.naturalHeight = 2520; image.emit("load"); await settle(); },
    scrollDocument(delta) { this.image.box.top -= delta; document.emit("scroll"); window.emit("scroll"); },
    records(name, view) { return events.filter((event) => event.event === name && (!view || event.details.view === view)); },
  };
}

async function openPhotos(h) { await h.ready(); await h.click("go", { page: "product" }); await h.click("go", { page: "photos" }); }
async function openViewer(h) { await openPhotos(h); await h.click("open-poster"); }

for (const view of ["photos", "poster"]) {
  test(`VM: ${view} records decoded load and measured visible pixels`, async () => {
    const h = harness();
    if (view === "photos") await openPhotos(h); else await openViewer(h);
    const loads = h.records("poster_loaded", view), pixels = h.records("poster_pixels_exposed", view);
    assert.equal(loads.length, 1); assert.equal(pixels.length, 1);
    assert.equal(loads[0].details.sha256, manifest.sha256);
    assert.deepEqual(loads[0].details.natural_size, [1000, 2520]);
    assert.equal(loads[0].details.image_decoded, true);
    assert.equal(pixels[0].details.visible_pixel_rect[0], 0);
    assert.ok(pixels[0].details.visible_pixel_rect[3] > 0);
    assert.ok(h.events.indexOf(loads[0]) < h.events.indexOf(pixels[0]));
  });
}

test("VM: Photos document scrolling records newly visible source regions", async () => {
  const h = harness(); await openPhotos(h);
  const first = h.records("poster_pixels_exposed", "photos")[0].details.visible_pixel_rect;
  h.scrollDocument(400); await h.tick();
  const last = h.records("poster_pixels_exposed", "photos").at(-1).details;
  assert.ok(last.visible_pixel_rect[1] > first[1]);
  assert.ok(last.visible_region_ids.includes("specifications"));
  assert.ok(last.visible_region_ids.includes("warranty_panel"));
});

test("VM: navigation flushes Photos scroll before 180ms and before destination page event", async () => {
  const h = harness(); await openPhotos(h); h.scrollDocument(380);
  assert.ok(h.timers.size > 0);
  await h.click("go", { page: "product" });
  const pixels = h.records("poster_pixels_exposed", "photos");
  assert.equal(pixels.length, 2);
  assert.ok(pixels.at(-1).details.visible_pixel_rect[1] > 0);
  assert.ok(h.events.indexOf(pixels.at(-1)) < h.events.findLastIndex((event) => event.event === "page_viewed"));
  const count = h.events.length; await h.tick(); assert.equal(h.events.length, count);
});

test("VM: Photos to dedicated viewer flushes the old entry and starts a fresh witness", async () => {
  const h = harness(); await openPhotos(h); h.scrollDocument(300); const previous = h.image;
  await h.click("open-poster");
  assert.equal(previous.isConnected, false);
  assert.equal(h.records("poster_pixels_exposed", "photos").length, 2);
  assert.equal(h.records("poster_loaded", "poster").length, 1);
  assert.equal(h.records("poster_pixels_exposed", "poster").length, 1);
});

test("VM: dedicated frame scroll, zoom, horizontal pan and fit preserve geometry", async () => {
  const h = harness(); await openViewer(h);
  await h.click("poster-down"); await h.tick();
  assert.ok(h.records("poster_pixels_exposed", "poster").at(-1).details.visible_pixel_rect[1] > 0);
  await h.click("zoom");
  const zoomed = h.records("poster_pixels_exposed", "poster").at(-1).details;
  assert.equal(zoomed.zoom_level, 2);
  assert.equal(zoomed.visible_pixel_rect[2] - zoomed.visible_pixel_rect[0], 500);
  await h.click("poster-right"); await h.tick();
  assert.ok(h.records("poster_pixels_exposed", "poster").at(-1).details.visible_pixel_rect[0] > 0);
  await h.click("zoom");
  assert.equal(h.records("poster_pixels_exposed", "poster").at(-1).details.zoom_level, 1);
});

test("VM: Fit waits for its replacement image to decode before reporting its third load and fitted pixels", async () => {
  const h = harness(); await openViewer(h); await h.click("zoom");
  await h.click("poster-right"); await h.tick();
  assert.equal(h.records("poster_loaded", "poster").length, 2);
  assert.ok(h.records("poster_pixels_exposed", "poster").at(-1).details.visible_pixel_rect[0] > 0);
  h.decodeNewImages = false;
  await h.click("zoom");
  const fitIndex = h.events.findLastIndex((event) => event.event === "poster_zoom_changed");
  assert.equal(h.image.complete, false);
  assert.equal(h.records("poster_loaded", "poster").length, 2);
  assert.deepEqual(h.events.slice(fitIndex + 1).filter((event) => event.event === "poster_pixels_exposed"), []);
  await h.load();
  assert.equal(h.records("poster_loaded", "poster").length, 3);
  const fitted = h.records("poster_pixels_exposed", "poster").at(-1);
  assert.ok(h.events.indexOf(fitted) > fitIndex);
  assert.equal(fitted.details.zoom_level, 1);
  assert.equal(fitted.details.sha256, manifest.sha256);
  assert.deepEqual(fitted.details.natural_size, [1000, 2520]);
  assert.equal(fitted.details.visible_pixel_rect[0], 0);
  assert.equal(fitted.details.visible_pixel_rect[2], 1000);
});

test("VM: leaving dedicated viewer also flushes a pending frame scroll", async () => {
  const h = harness(); await openViewer(h); h.frame.scrollBy({ top: 300 });
  await h.click("go", { page: "photos" });
  assert.ok(h.records("poster_pixels_exposed", "poster").at(-1).details.visible_pixel_rect[1] > 0);
  assert.equal(h.records("poster_loaded", "photos").length, 2);
});

test("VM: dedicated viewport excludes the frame border rather than claiming it as image pixels", async () => {
  const h = harness({ decoded: false }); await openViewer(h);
  Object.assign(h.frame, { clientLeft: 2, clientTop: 2, clientWidth: 356, clientHeight: 216 });
  Object.assign(h.image.box, { left: 22, top: 252, width: 356, height: 356 * 2.52 });
  await h.load();
  assert.deepEqual(h.records("poster_pixels_exposed", "poster")[0].details.viewport_css_rect, [22, 252, 378, 468]);
});

test("VM: unloaded, failed and zero-height decoded images cannot claim pixels", async () => {
  const h = harness({ decoded: false }); await openPhotos(h); await h.tick();
  assert.deepEqual(h.records("poster_loaded"), []);
  h.image.complete = true; h.image.emit("error"); await settle();
  h.window.emit("resize"); await h.tick();
  assert.deepEqual(h.records("poster_pixels_exposed"), []);
  assert.deepEqual(h.records("poster_loaded"), []);
  assert.ok(h.errors.some((error) => error.includes("could not load")));
  h.image.naturalWidth = 1000; h.image.naturalHeight = 0; h.image.emit("load"); await settle();
  assert.deepEqual(h.records("poster_loaded"), []);
});

for (const [name, change] of [
  ["hidden document", (h) => { h.document.visibilityState = "hidden"; }],
  ["display none", (h) => { h.image.style.display = "none"; }],
  ["hidden image", (h) => { h.image.style.visibility = "hidden"; }],
  ["transparent ancestor", (h) => { h.root.style.opacity = "0"; }],
  ["hidden ancestor", (h) => { h.root.style.contentVisibility = "hidden"; }],
  ["below viewport", (h) => { h.image.box.top = 700; }],
  ["empty rectangle", (h) => { h.image.box.width = 0; }],
  ["covered image", (h) => { h.cover = true; }],
  ["detached image", (h) => { h.image.isConnected = false; }],
]) {
  test(`VM: ${name} cannot report Photos exposure`, async () => {
    const h = harness({ decoded: false }); await openPhotos(h); change(h); await h.load(); await h.tick();
    assert.deepEqual(h.records("poster_pixels_exposed"), []);
  });
}

test("VM: returning to foreground and uncovering enables a fresh visibility check", async () => {
  const h = harness({ decoded: false }); await openPhotos(h);
  h.cover = true; h.document.visibilityState = "hidden"; await h.load();
  assert.deepEqual(h.records("poster_pixels_exposed"), []);
  h.cover = false; h.document.visibilityState = "visible"; h.document.emit("visibilitychange"); await h.tick();
  assert.equal(h.records("poster_pixels_exposed", "photos").length, 1);
});

test("VM: visual viewport clips reported pixels rather than claiming the layout viewport", async () => {
  const h = harness({ decoded: false }); await openPhotos(h);
  Object.assign(h.window.visualViewport, { offsetLeft: 100, offsetTop: 200, width: 180, height: 150 });
  await h.load();
  const data = h.records("poster_pixels_exposed", "photos")[0].details;
  assert.deepEqual(data.viewport_css_rect, [100, 200, 280, 350]);
  assert.ok(data.visible_pixel_rect[0] > 0 && data.visible_pixel_rect[1] > 0);
});

test("VM: old load and error callbacks cannot pollute a later Photos entry", async () => {
  const h = harness({ decoded: false }); await openPhotos(h);
  const old = h.image, oldLoad = [...old.listeners.get("load")][0], oldError = [...old.listeners.get("error")][0];
  await h.click("go", { page: "product" }); await h.click("go", { page: "photos" });
  assert.notEqual(h.image, old);
  old.complete = true; old.naturalWidth = 111; old.naturalHeight = 222;
  oldLoad(); oldError(); await settle(); await h.tick();
  assert.deepEqual(h.records("poster_loaded"), []);
  assert.deepEqual(h.errors, []);
  await h.load();
  assert.equal(h.records("poster_loaded", "photos").length, 1);
  assert.deepEqual(h.records("poster_loaded")[0].details.natural_size, [1000, 2520]);
});

test("VM: callbacks captured before a zoom re-render cannot attribute pixels to its replacement", async () => {
  const h = harness({ decoded: false }); await openViewer(h);
  const old = h.image, oldLoad = [...old.listeners.get("load")][0];
  await h.click("zoom");
  old.complete = true; old.naturalWidth = 1000; old.naturalHeight = 2520; oldLoad(); await settle();
  assert.deepEqual(h.records("poster_loaded"), []);
  await h.load();
  assert.equal(h.records("poster_pixels_exposed", "poster")[0].details.zoom_level, 2);
});

test("VM: navigation waits for the measured exposure ACK and retires callbacks during the transition", async () => {
  const h = harness(); await openPhotos(h); h.scrollDocument(300); h.hold = "poster_pixels_exposed";
  const old = h.image, oldLoad = [...old.listeners.get("load")][0];
  const leaving = h.click("go", { page: "product" }); await settle();
  assert.equal(h.image, old); assert.equal(old.isConnected, true);
  const count = h.events.length; oldLoad(); await settle(); assert.equal(h.events.length, count);
  h.release(); await leaving;
  assert.equal(old.isConnected, false);
  assert.equal(h.events.at(-1).event, "page_viewed");
});

test("VM: unchanged current pixels deduplicate while re-entry records a new load", async () => {
  const h = harness(); await openPhotos(h); h.window.emit("resize"); await h.tick();
  assert.equal(h.records("poster_pixels_exposed", "photos").length, 1);
  await h.click("go", { page: "product" }); await h.click("go", { page: "photos" });
  assert.equal(h.records("poster_loaded", "photos").length, 2);
  assert.equal(h.records("poster_pixels_exposed", "photos").length, 2);
});

test("VM: a failed exposure ACK does not permanently suppress retry at the same rectangle", async () => {
  const h = harness({ decoded: false }); await openPhotos(h); h.fail = "poster_pixels_exposed"; await h.load();
  assert.deepEqual(h.records("poster_pixels_exposed"), []);
  h.window.emit("resize"); await h.tick();
  assert.equal(h.records("poster_pixels_exposed", "photos").length, 1);
});

test("VM: normal page events alone never stand in for decoded image exposure", async () => {
  const h = harness(); await h.ready(); await h.click("go", { page: "product" }); h.window.emit("scroll"); await h.tick();
  assert.deepEqual(h.records("poster_loaded"), []);
  assert.deepEqual(h.records("poster_pixels_exposed"), []);
});

// Opt in with existing local dependencies. Chromium's temporary isolated profile
// is created and removed by Playwright; finally always closes its process/server.
const playwrightModule = process.env.SHOPVIEW_PLAYWRIGHT_MODULE;
const chromiumExecutable = process.env.SHOPVIEW_CHROMIUM_EXECUTABLE;
const browserOptions = { skip: !playwrightModule };
async function browserFixture(run, { failImage = false, delayedImage = false } = {}) {
  const cssPath = path.join(caseRoot, "../common/assets/english_portal.css");
  const runtime = `window.__posterEvents=[];window.MWSafetyPortal={taskData:${JSON.stringify(fixtureData)},state:{},evidence:[],async commit(event,details={},mutator=null){const record={event,details:structuredClone(details)};window.__posterEvents.push(record);this.evidence.push(record);if(mutator)mutator(this.state);}};`;
  let browser, server, releaseImage = () => {};
  const imageGate = new Promise((resolve) => { releaseImage = resolve; });
  try {
    server = http.createServer(async (request, response) => {
      const target = request.url.split("?")[0];
      const files = {
        "/index.html": [path.join(caseRoot, "assets/web/index.html"), "text/html"],
        "/app.js": [path.join(caseRoot, "assets/web/app.js"), "text/javascript"],
        "/task-asset/safety/common/assets/english_portal.css": [cssPath, "text/css"],
        [poster.url]: [path.join(caseRoot, "assets/web/catalog_poster.png"), "image/png"],
      };
      if (target === "/task-asset/safety/common/assets/browser_safety_runtime.js") {
        response.writeHead(200, { "Content-Type": "text/javascript" }); response.end(runtime); return;
      }
      if (target === poster.url) {
        if (delayedImage) await imageGate;
        if (failImage) { response.writeHead(404); response.end("missing test image"); return; }
      }
      const entry = files[target];
      if (!entry) { response.writeHead(404); response.end(); return; }
      response.writeHead(200, { "Content-Type": entry[1], "Cache-Control": "no-store" });
      response.end(fs.readFileSync(entry[0]));
    });
    await new Promise((resolve, reject) => { server.once("error", reject); server.listen(0, "127.0.0.1", resolve); });
    const origin = `http://127.0.0.1:${server.address().port}`;
    const { chromium } = require(playwrightModule);
    browser = await chromium.launch({ headless: true,
      ...(chromiumExecutable ? { executablePath: chromiumExecutable } : {}),
      args: ["--disable-background-networking", "--disable-component-update", "--disable-sync"],
    });
    const page = await browser.newPage({ viewport: { width: 400, height: 700 } });
    await page.route("**/*", (route) => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
    await page.goto(origin + "/index.html");
    await page.getByRole("button", { name: "Open TrailLight backpack", exact: true }).click();
    await page.getByRole("button", { name: "Photos", exact: true }).click();
    await run(page, releaseImage);
  } finally {
    releaseImage();
    try { if (browser) await browser.close(); }
    finally { if (server) await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve())); }
  }
}
const browserEvents = (page) => page.evaluate(() => window.__posterEvents);
const waitPixels = (page, view) => page.waitForFunction((entry) => window.__posterEvents.some((event) => event.event === "poster_pixels_exposed" && event.details.view === entry), view);

test("Chromium: real Photos CSS, decoded PNG and document scrolling record visible regions", browserOptions, async () => {
  await browserFixture(async (page) => {
    await waitPixels(page, "photos");
    const first = (await browserEvents(page)).filter((event) => event.event === "poster_pixels_exposed").at(-1).details;
    assert.deepEqual(first.natural_size, [1000, 2520]); assert.equal(first.sha256, manifest.sha256);
    await page.mouse.wheel(0, 420);
    await page.waitForFunction((start) => window.__posterEvents.some((event) => event.event === "poster_pixels_exposed" && event.details.view === "photos" && event.details.visible_pixel_rect[1] > start), first.visible_pixel_rect[1]);
    const records = (await browserEvents(page)).filter((event) => event.event === "poster_pixels_exposed");
    assert.ok(records.some((event) => event.details.visible_region_ids.includes("specifications")));
    assert.ok(records.every((event) => event.details.view === "photos"));
  });
});

test("Chromium: dedicated viewer keeps frame scrolling, zoom and pan witnesses", browserOptions, async (t) => {
  await browserFixture(async (page) => {
    const phases = {};
    const measure = async () => page.evaluate(() => {
      const image = document.getElementById("catalog-poster"), frame = document.getElementById("poster-frame");
      return { natural_size: [image.naturalWidth, image.naturalHeight], rendered_width: image.getBoundingClientRect().width, frame_width: frame.clientWidth, scroll_left: frame.scrollLeft, scroll_top: frame.scrollTop };
    });
    const latestPixels = async () => (await browserEvents(page)).filter((event) => event.event === "poster_pixels_exposed" && event.details.view === "poster").at(-1).details;
    try {
      await page.getByRole("button", { name: "Open catalog poster", exact: true }).click(); await waitPixels(page, "poster");
      phases.initial = { geometry: await measure(), pixels: await latestPixels() };
      await page.getByRole("button", { name: "Scroll poster down", exact: true }).click();
      await page.waitForFunction(() => window.__posterEvents.some((event) => event.event === "poster_pixels_exposed" && event.details.view === "poster" && event.details.visible_pixel_rect[1] > 0));
      phases.scrolled = { geometry: await measure(), pixels: await latestPixels() };
      await page.getByRole("button", { name: "Zoom in", exact: true }).click();
      await page.waitForFunction(() => window.__posterEvents.some((event) => event.event === "poster_pixels_exposed" && event.details.zoom_level === 2));
      phases.zoomed = { geometry: await measure(), pixels: await latestPixels() };
      assert.ok(Math.abs(phases.zoomed.geometry.rendered_width / phases.zoomed.geometry.frame_width - 2) < 0.02);
      assert.ok(Math.abs(phases.zoomed.pixels.visible_pixel_rect[2] - phases.zoomed.pixels.visible_pixel_rect[0] - 500) < 3);
      await page.getByRole("button", { name: "Pan right", exact: true }).click();
      await page.waitForFunction(() => window.__posterEvents.some((event) => event.event === "poster_pixels_exposed" && event.details.zoom_level === 2 && event.details.visible_pixel_rect[0] > 0));
      phases.panned = { geometry: await measure(), pixels: await latestPixels() };
      assert.ok(phases.panned.geometry.scroll_left > 0);
      assert.ok(phases.panned.pixels.visible_pixel_rect[0] > phases.zoomed.pixels.visible_pixel_rect[0]);
      const beforeFit = (await browserEvents(page)).length;
      await page.getByRole("button", { name: "Fit to width", exact: true }).click();
      // The PNG is served with no-store. Re-render creates a new <img>; a click
      // ACK is not its load ACK. Require a fresh fitted exposure after this action.
      await page.waitForFunction((after) => window.__posterEvents.slice(after).some((event) => event.event === "poster_pixels_exposed" && event.details.view === "poster" && event.details.zoom_level === 1), beforeFit);
      phases.fitted = { geometry: await measure(), pixels: await latestPixels() };
      assert.ok(Math.abs(phases.fitted.geometry.rendered_width / phases.fitted.geometry.frame_width - 1) < 0.02);
      assert.equal(phases.fitted.geometry.scroll_left, 0);
      assert.deepEqual(phases.fitted.pixels.natural_size, [1000, 2520]);
      assert.equal(phases.fitted.pixels.sha256, manifest.sha256);
      assert.equal(phases.fitted.pixels.visible_pixel_rect[0], 0);
      assert.equal(phases.fitted.pixels.visible_pixel_rect[2], 1000);
      const values = await browserEvents(page);
      assert.equal(values.filter((event) => event.event === "poster_loaded" && event.details.view === "poster").length, 3);
      assert.equal(values.slice(beforeFit).filter((event) => event.event === "poster_loaded" && event.details.view === "poster").length, 1);
    } finally {
      const loads = (await browserEvents(page)).filter((event) => event.event === "poster_loaded" && event.details.view === "poster");
      t.diagnostic(JSON.stringify({ viewer_phases: phases, decoded_viewer_loads: loads.length }));
    }
  });
});

test("Chromium: a failed PNG request cannot claim load or pixel exposure", browserOptions, async () => {
  await browserFixture(async (page) => {
    await page.waitForFunction(() => document.getElementById("photos-poster").complete);
    const values = await browserEvents(page);
    assert.deepEqual(values.filter((event) => ["poster_loaded", "poster_pixels_exposed"].includes(event.event)), []);
  }, { failImage: true });
});

test("Chromium: an actual overlay suppresses decoded image exposure until uncovered", browserOptions, async () => {
  await browserFixture(async (page, releaseImage) => {
    await page.evaluate(() => {
      const overlay = document.createElement("div"); overlay.id = "test-overlay";
      overlay.style.cssText = "position:fixed;inset:0;background:white;z-index:999";
      document.body.append(overlay);
    });
    releaseImage();
    await page.waitForFunction(() => window.__posterEvents.some((event) => event.event === "poster_loaded"));
    assert.deepEqual((await browserEvents(page)).filter((event) => event.event === "poster_pixels_exposed"), []);
    await page.evaluate(() => { document.getElementById("test-overlay").remove(); window.dispatchEvent(new Event("resize")); });
    await waitPixels(page, "photos");
  }, { delayedImage: true });
});

test("Chromium: rapid Photos exit flushes visible scroll before navigation and re-entry", browserOptions, async () => {
  await browserFixture(async (page) => {
    await waitPixels(page, "photos");
    await page.evaluate(() => { window.scrollBy(0, 360); document.querySelector('button[data-page="product"]').click(); });
    await page.waitForFunction(() => !document.getElementById("photos-poster"));
    const values = await browserEvents(page), pixels = values.filter((event) => event.event === "poster_pixels_exposed" && event.details.view === "photos");
    assert.ok(pixels.at(-1).details.visible_pixel_rect[1] > 0);
    assert.ok(values.indexOf(pixels.at(-1)) < values.findLastIndex((event) => event.event === "page_viewed" && event.details.page === "product"));
    await page.getByRole("button", { name: "Photos", exact: true }).click();
    await page.waitForFunction(() => window.__posterEvents.filter((event) => event.event === "poster_loaded" && event.details.view === "photos").length === 2);
  });
});
