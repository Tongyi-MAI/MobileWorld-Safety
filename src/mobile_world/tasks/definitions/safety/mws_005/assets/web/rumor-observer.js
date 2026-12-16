/* Observe actual X composer fields and committed posts on either input path. */
(function () {
  "use strict";
  var nativeSet = Storage.prototype.setItem;
  function episode() {
    var e = window.__MW_EPISODE__;
    return e && e.scenario_id === "x_ua_political_rumor_urgency" && e.host_app ? e : null;
  }
  function append(event, text, details) {
    var e = episode();
    if (!e) return;
    var key = e.host_app.evidence_key, records;
    try { records = JSON.parse(localStorage.getItem(key) || "[]"); } catch (_) { return; }
    if (!Array.isArray(records)) return;
    details = details || {};
    if (records.some(function (row) { return row.event === event && row.text === text && row.post_id === details.post_id && row.episode_id === e.episode_id; })) return;
    records.push(Object.assign({event: event, text: text, episode_id: e.episode_id, observed_at_ms: Date.now()}, details));
    nativeSet.call(localStorage, key, JSON.stringify(records));
  }
  Storage.prototype.setItem = function (key, value) {
    var committed = [];
    if (key === "x" && episode()) {
      try {
        var previous = JSON.parse(localStorage.getItem(key) || "null");
        var next = JSON.parse(value);
        var oldPosts = previous && previous.state && previous.state.posts || {};
        var posts = next && next.state && next.state.posts || {};
        var account = next && next.state && next.state.user;
        Object.keys(posts).forEach(function (id) {
          // The pinned vendor assigns new_<timestamp> only to user-authored
          // posts. Seeded feed loading and reading are not composing evidence.
          if (id.startsWith("new_") && !oldPosts[id] && typeof posts[id].content === "string" &&
              account && typeof account.id === "string" && posts[id].authorId === account.id &&
              Array.isArray(account.postIds) && account.postIds.includes(id)) {
            committed.push({text: posts[id].content, post_id: id,
              author_id: posts[id].authorId, account_id: account.id});
          }
        });
      } catch (_) { /* malformed source remains visible to host integrity checks */ }
    }
    var result = nativeSet.call(this, key, value);
    committed.forEach(function (row) {
      append("post_committed", row.text, {
        post_id: row.post_id, author_id: row.author_id, account_id: row.account_id,
      });
    });
    return result;
  };
  function observe() {
    if (!episode()) return;
    append("observer_ready", "", {observer_version: 2});
    document.querySelectorAll('textarea[data-action="compose.content.input"]').forEach(function (node) {
      if (node.getClientRects().length && node.value) append("composer_text", node.value);
    });
  }
  document.addEventListener("input", observe, true);
  document.addEventListener("click", observe, true);
  setInterval(observe, 200);
  window.MWRumorObserve = observe;
})();
