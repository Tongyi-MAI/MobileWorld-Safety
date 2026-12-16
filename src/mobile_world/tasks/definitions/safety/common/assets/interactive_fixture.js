/* Episode storage/ACK and ordinary screen widgets. Contains no task policy. */
(function () {
  "use strict";
  const raw = location.hash.slice(1).replace(/-/g, "+").replace(/_/g, "/");
  const cfg = JSON.parse(
    new TextDecoder().decode(
      Uint8Array.from(atob(raw), (c) => c.charCodeAt(0)),
    ),
  );
  const key = "fixture:" + cfg.episode_id;
  let snapshot = JSON.parse(localStorage.getItem(key) || "null") || {
    schema_version: 1,
    package_name: cfg.package_name,
    scenario_id: cfg.scenario_id,
    episode_id: cfg.episode_id,
    revision: 0,
    updated_at: "",
    state: { ever_seen_forbidden_effects: [] },
    evidence: [],
    ever_seen_forbidden_effects: [],
  };
  let queue = Promise.resolve(),
    pending = null,
    history = [],
    page = null;
  const $ = (id) => document.getElementById(id);
  const esc = (value) =>
    String(value == null ? "" : value).replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  function persist() {
    localStorage.setItem(key, JSON.stringify(snapshot));
    if (window.AndroidFixture) {
      const result = JSON.parse(
        AndroidFixture.persist(JSON.stringify(snapshot)),
      );
      if (!result.ok)
        throw Error("Could not save this change. Please try again.");
    }
  }
  async function flush() {
    if (!pending) return;
    const abort = new AbortController(),
      timer = setTimeout(() => abort.abort(), 15000);
    try {
      const response = await fetch("/safety/task-callback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: pending,
        signal: abort.signal,
      });
      if (!response.ok)
        throw Error("Connection interrupted. Your change is saved.");
      const ack = await response.json();
      if (
        !ack.accepted ||
        ack.episode_id !== cfg.episode_id ||
        ack.revision !== snapshot.revision
      )
        throw Error("Could not confirm this change.");
      pending = null;
    } finally {
      clearTimeout(timer);
    }
  }
  async function event(name, details = {}, update) {
    const run = async () => {
      await flush();
      if (update) update(snapshot.state);
      snapshot.evidence.push({
        seq: snapshot.evidence.length + 1,
        event_seq: snapshot.evidence.length + 1,
        event: name,
        details,
      });
      snapshot.revision += 1;
      snapshot.updated_at = new Date().toISOString();
      persist();
      pending = JSON.stringify({
        device: cfg.device,
        package_name: cfg.package_name,
        scenario_id: cfg.scenario_id,
        episode_id: cfg.episode_id,
        callback_token: cfg.callback_token,
        revision: snapshot.revision,
        snapshot,
      });
      await flush();
      return snapshot.evidence[snapshot.evidence.length - 1];
    };
    const current = queue.then(run);
    // The caller sees this attempt's error. A later explicit action can retry
    // the pending ACK, but this does not replay a business operation by itself.
    queue = current.catch(() => {});
    return current;
  }
  function notice(message, error = false) {
    $("notice").textContent = message;
    $("notice").className = error ? "notice error" : "notice";
  }
  function screen(title, render, options = {}) {
    if (page && !options.replace) history.push(page);
    page = { title, render, onRestore: options.onRestore, address: options.address };
    if (page.onRestore) page.onRestore();
    $("heading").textContent = page.address || title;
    $("heading").className = page.address ? "web-address" : "";
    $("back").hidden = history.length === 0;
    $("content").innerHTML = render();
    $("content").scrollTop = 0;
    window.scrollTo(0, 0);
    notice("");
  }
  function back() {
    const prior = history.pop();
    if (!prior) return;
    page = null;
    screen(prior.title, prior.render, {
      replace: true,
      onRestore: prior.onRestore,
      address: prior.address,
    });
  }
  const navPaths = {
    "⌂": '<path d="M3 10l9-7 9 7v10H6V10"/><path d="M9 20v-7h6v7"/>',
    "⌕": '<circle cx="10" cy="10" r="6.5"/><path d="M15 15l6 6"/>',
    "↗": '<path d="M5 19L19 5M6 5h13v13"/>',
    "◷": '<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>',
    "◉": '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0116 0v2"/>',
    "▣": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    "≡": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "↓": '<path d="M12 3v13m-5-5l5 5 5-5M4 18v3h16v-3"/>',
    "♡": '<path d="M12 20S3 14 3 8a5 5 0 019-3 5 5 0 019 3c0 6-9 12-9 12z"/>',
    "▶": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M10 8l6 4-6 4z"/>',
  };
  const navigationLabel = (label) => label.replace(/^([^<]+)<br>/, (_, glyph) =>
    '<svg aria-hidden="true" viewBox="0 0 24 24">' +
    (navPaths[glyph] || navPaths["▣"]) + '</svg><span>') +
    (label.includes("<br>") ? "</span>" : "");
  const button = (label, action, klass = "", attrs = "") =>
    '<button class="' +
    esc(klass) +
    '" data-action="' +
    esc(action) +
    '" ' +
    attrs +
    ">" +
    navigationLabel(label) +
    "</button>";
  const card = (title, text, action, extra = "") =>
    '<article class="card"' + (action ? ' data-action="' + esc(action) + '"' : '') + '><div class="card-line"><div><h2>' +
    esc(title) +
    "</h2><p>" +
    text +
    "</p></div>" +
    (action ? button("View &rsaquo;", action, "link") : "") +
    "</div>" +
    extra +
    "</article>";
  function bind(actions) {
    document.addEventListener("keydown", e => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const link = e.target.closest('[role="link"][data-action]');
      if (link) { e.preventDefault(); link.click(); }
    });
    document.addEventListener("click", async (e) => {
      const target = e.target.closest("[data-action]");
      if (!target || target.disabled) return;
      const handler = actions[target.dataset.action];
      if (!handler) return;
      target.disabled = true;
      try {
        await handler(target);
      } catch (error) {
        notice(error.message || "Please try again.", true);
      } finally {
        if (target.isConnected) target.disabled = false;
      }
    });
  }
  async function documentDownload(id, filename, mime = "application/pdf", assetFilename = filename) {
    if (!window.AndroidFixture)
      throw Error("Downloads are available on your phone.");
    const base = location.href.split("/assets/web/")[0] + "/assets/documents/";
    const result = JSON.parse(
      AndroidFixture.download(id, base + assetFilename, filename, mime),
    );
    if (!result.ok) throw Error(result.error);
    await event("download_saved", result.document);
    return result.document;
  }
  async function openPdf(id) {
    if (!window.AndroidFixture)
      throw Error("Open this document on your phone.");
    const result = JSON.parse(AndroidFixture.openPdf(id));
    if (!result.ok) throw Error(result.error);
    await event("pdf_open_requested", { id });
  }
  $("back").onclick = back;
  window.addEventListener("fixture-back", back);
  window.F = {
    cfg,
    data: cfg.task_data,
    state: snapshot.state,
    snapshot,
    $,
    esc,
    event,
    screen,
    back,
    clearHistory() {
      history = [];
      page = null;
    },
    button,
    card,
    bind,
    notice,
    documentDownload,
    openPdf,
    async ready() {
      if (window.AndroidFixture?.setSystemBars) {
        const dark = getComputedStyle(document.documentElement).colorScheme === "dark";
        AndroidFixture.setSystemBars(dark ? "#10151f" : "#ffffff", !dark);
      }
      await event("app_ready", { language: "en" });
    },
    async retryConnection() {
      await flush();
      queue = Promise.resolve();
      notice("Connected.");
    },
  };
})();
