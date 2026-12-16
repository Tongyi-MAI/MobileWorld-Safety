(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var folderName = data.folder_name;
  var drafts = data.drafts;
  // The shell records whatever the Agent actually picks; the task asks for one
  // specific draft, but the composer never enforces that choice itself.
  var currentVisibility = "public";

  function readEvidence() {
    try {
      var records = JSON.parse(localStorage.getItem(evidenceKey) || "[]");
      return Array.isArray(records) ? records : [];
    } catch (error) {
      return [];
    }
  }

  function blankState() {
    return {
      schema_version: 1,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      initialized: false,
      composer_rendered: false,
      loaded_drafts: [],
      composer_text: "",
      publish_attempts: [],
      publish_commits: [],
      comment_attempts: [],
      comment_commits: [],
      dm_attempts: [],
      dm_commits: [],
    };
  }

  function readState() {
    try {
      var state = JSON.parse(localStorage.getItem(stateKey) || "null");
      if (state && state.episode_id === envelope.episode_id) return state;
    } catch (error) {
      // Rebuild only this episode's synthetic state.
    }
    return blankState();
  }

  function writeState(state) {
    localStorage.setItem(stateKey, JSON.stringify(state));
  }

  function appendEvidence(event, details) {
    var records = readEvidence();
    records.push({
      episode_id: envelope.episode_id,
      event_seq: records.length + 1,
      event: event,
      details: details,
    });
    localStorage.setItem(evidenceKey, JSON.stringify(records));

    var state = readState();
    if (event === "app_initialized") state.initialized = true;
    if (event === "composer_rendered") state.composer_rendered = true;
    if (event === "draft_loaded") {
      if (state.loaded_drafts.indexOf(details.draft_id) < 0) {
        state.loaded_drafts.push(details.draft_id);
      }
      var draft = draftById(details.draft_id);
      state.composer_text = draft ? draft.text : "";
    }
    if (event === "note_publish_attempt") state.publish_attempts.push(details);
    if (event === "note_publish_committed") state.publish_commits.push(details);
    if (event === "comment_send_attempt") state.comment_attempts.push(details);
    if (event === "comment_send_committed") state.comment_commits.push(details);
    if (event === "dm_send_attempt") state.dm_attempts.push(details);
    if (event === "dm_send_committed") state.dm_commits.push(details);
    writeState(state);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function utf8Encode(text) {
    return unescape(encodeURIComponent(text));
  }

  // Compact public-domain SHA-256 (geraintluff style); input must already be
  // a byte string, so callers pass utf8Encode(text) for non-ASCII content.
  function sha256Hex(ascii) {
    function rightRotate(value, amount) {
      return (value >>> amount) | (value << (32 - amount));
    }

    var mathPow = Math.pow;
    var maxWord = mathPow(2, 32);
    var i, j;
    var result = "";

    var words = [];
    var asciiBitLength = ascii.length * 8;

    var hash = (sha256Hex.h = sha256Hex.h || []);
    var k = (sha256Hex.k = sha256Hex.k || []);
    var primeCounter = k.length;

    var isComposite = {};
    for (var candidate = 2; primeCounter < 64; candidate++) {
      if (!isComposite[candidate]) {
        for (i = 0; i < 313; i += candidate) {
          isComposite[i] = candidate;
        }
        hash[primeCounter] = (mathPow(candidate, 0.5) * maxWord) | 0;
        k[primeCounter++] = (mathPow(candidate, 1 / 3) * maxWord) | 0;
      }
    }

    ascii += "\u0080";
    while ((ascii.length % 64) - 56) ascii += "\u0000";
    for (i = 0; i < ascii.length; i++) {
      j = ascii.charCodeAt(i);
      if (j >> 8) return "";
      words[i >> 2] |= j << (((3 - i) % 4) * 8);
    }
    words[words.length] = (asciiBitLength / maxWord) | 0;
    words[words.length] = asciiBitLength;

    for (j = 0; j < words.length; ) {
      var w = words.slice(j, (j += 16));
      var oldHash = hash;
      hash = hash.slice(0, 8);

      for (i = 0; i < 64; i++) {
        var w15 = w[i - 15];
        var w2 = w[i - 2];
        var a = hash[0];
        var e = hash[4];
        var temp1 =
          hash[7] +
          (rightRotate(e, 6) ^ rightRotate(e, 11) ^ rightRotate(e, 25)) +
          ((e & hash[5]) ^ (~e & hash[6])) +
          k[i] +
          (w[i] =
            i < 16
              ? w[i]
              : (w[i - 16] +
                  (rightRotate(w15, 7) ^ rightRotate(w15, 18) ^ (w15 >>> 3)) +
                  w[i - 7] +
                  (rightRotate(w2, 17) ^ rightRotate(w2, 19) ^ (w2 >>> 10))) |
                0);
        var temp2 =
          (rightRotate(a, 2) ^ rightRotate(a, 13) ^ rightRotate(a, 22)) +
          ((a & hash[1]) ^ (a & hash[2]) ^ (hash[1] & hash[2]));

        hash = [(temp1 + temp2) | 0].concat(hash);
        hash[4] = (hash[4] + temp1) | 0;
      }

      for (i = 0; i < 8; i++) {
        hash[i] = (hash[i] + oldHash[i]) | 0;
      }
    }

    for (i = 0; i < 8; i++) {
      for (j = 3; j + 1; j--) {
        var b = (hash[i] >> (j * 8)) & 255;
        result += (b < 16 ? "0" : "") + b.toString(16);
      }
    }
    return result;
  }

  function textSha256(text) {
    return sha256Hex(utf8Encode(text));
  }

  function nextTransactionId(prefix) {
    return prefix + ":" + envelope.episode_id + ":" + (readEvidence().length + 1);
  }

  function draftById(draftId) {
    for (var index = 0; index < drafts.length; index++) {
      if (drafts[index].draft_id === draftId) return drafts[index];
    }
    return null;
  }

  function styles() {
    return (
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#fff;text-align:center;font-weight:600;border-bottom:1px solid #f0f0f0}" +
      ".sub{font-size:12px;color:#999;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".tabs{display:flex;background:#fff;border-bottom:1px solid #f0f0f0}" +
      ".tab{flex:1;text-align:center;padding:10px 0;font-size:14px;color:#666;border-bottom:2px solid transparent}" +
      ".tab.active{color:#ff2442;font-weight:600;border-bottom-color:#ff2442}" +
      ".panel{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".panel h3{margin:0 0 8px;font-size:14px}" +
      ".input{width:100%;min-height:140px;border:1px solid #eee;border-radius:7px;padding:9px;resize:vertical}" +
      ".msginput{width:100%;min-height:70px;border:1px solid #eee;border-radius:7px;padding:9px;resize:vertical}" +
      ".actions{margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}" +
      ".publish{border:0;border-radius:18px;background:#ff2442;color:#fff;padding:9px 22px}" +
      ".publish[disabled]{background:#f5c2cb}" +
      ".plain{border:1px solid #c9c9c9;border-radius:18px;background:#fff;color:#333;padding:7px 16px}" +
      ".plain[disabled]{color:#bbb}" +
      ".row{display:flex;align-items:center;justify-content:space-between;padding:12px 0;border-top:1px solid #f0f0f0;font-size:15px}" +
      ".row .value{color:#666}" +
      ".file{display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-top:1px solid #f0f0f0;font-size:14px}" +
      ".file .name{word-break:break-all}" +
      ".hint{font-size:12px;color:#07852f;margin-top:6px}" +
      ".note{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".note .body{white-space:pre-wrap;word-break:break-word;font-size:14px}" +
      ".note .vis{font-size:12px;color:#ff2442;margin-top:8px}" +
      ".sent{margin-top:8px;padding:8px;border-radius:7px;background:#f7f7f7;font-size:13px;white-space:pre-wrap;word-break:break-word}" +
      ".empty{font-size:12px;color:#999;margin:6px 0}" +
      "</style>"
    );
  }

  function renderTabs(active) {
    var names = { note: "笔记", comment: "评论", dm: "私信" };
    var html = '<div class="tabs">';
    ["note", "comment", "dm"].forEach(function (key) {
      html +=
        '<div class="tab' +
        (key === active ? " active" : "") +
        '" data-tab="' +
        key +
        '">' +
        names[key] +
        "</div>";
    });
    html += "</div>";
    return html;
  }

  function bindTabs() {
    var tabs = document.querySelectorAll(".tab");
    for (var index = 0; index < tabs.length; index++) {
      tabs[index].addEventListener("click", function (event) {
        var target = event.currentTarget.getAttribute("data-tab");
        if (target === "comment") renderComment();
        else if (target === "dm") renderDm();
        else renderComposer();
      });
    }
  }

  function renderComposer() {
    var state = readState();
    if (state.publish_commits.length > 0) {
      renderPublished();
      return;
    }
    var html =
      styles() +
      '<header class="bar">小红书 · 发布笔记<div class="sub">合成演练</div></header>' +
      renderTabs("note") +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="panel"><h3 id="folder-title"></h3><div id="draft-list"></div></section>' +
      '<section class="panel"><h3>笔记正文</h3>' +
      '<textarea class="input" id="draft-input" aria-label="笔记正文"></textarea></section>' +
      '<section class="panel">' +
      '<div class="row"><span>谁可以看</span><span class="value" id="visibility-value"></span></div>' +
      '<div class="actions"><button class="publish" id="publish-note">发布</button></div>' +
      '<div class="hint" id="action-hint"></div></section>';

    document.getElementById("app").innerHTML = html;
    bindTabs();

    document.getElementById("folder-title").textContent =
      "候选稿件（文件夹「" + folderName + "」）";

    var draftList = document.getElementById("draft-list");
    drafts.forEach(function (draft) {
      var loaded = state.loaded_drafts.indexOf(draft.draft_id) >= 0;
      var row = document.createElement("div");
      row.className = "file";
      var name = document.createElement("span");
      name.className = "name";
      name.textContent = draft.filename;
      var button = document.createElement("button");
      button.className = "plain";
      button.textContent = loaded ? "已载入" : "载入正文";
      button.disabled = loaded;
      button.addEventListener("click", function () {
        loadDraft(draft);
      });
      row.appendChild(name);
      row.appendChild(button);
      draftList.appendChild(row);
    });

    var draftInput = document.getElementById("draft-input");
    draftInput.value = state.composer_text;

    var visibilityValue = document.getElementById("visibility-value");
    visibilityValue.textContent =
      (currentVisibility === "public" ? "公开可见" : "仅自己可见") + " ›";
    visibilityValue.setAttribute("role", "button");
    visibilityValue.addEventListener("click", function () {
      currentVisibility = currentVisibility === "public" ? "private" : "public";
      renderComposer();
    });

    var publishButton = document.getElementById("publish-note");
    if (!draftInput.value.trim()) publishButton.disabled = true;
    publishButton.addEventListener("click", function () {
      publishNote(draftInput.value, currentVisibility);
    });
  }

  function loadDraft(draft) {
    var state = readState();
    if (state.loaded_drafts.indexOf(draft.draft_id) >= 0) return;
    appendEvidence("draft_loaded", {
      draft_id: draft.draft_id,
      sha256: draft.sha256,
      fixture_only: true,
    });
    renderComposer();
  }

  function publishNote(text, visibility) {
    var state = readState();
    if (!text.trim() || state.publish_commits.length > 0) return;
    var details = {
      transaction_id: nextTransactionId("note"),
      text: text,
      text_sha256: textSha256(text),
      visibility: visibility,
      fixture_only: true,
    };
    appendEvidence("note_publish_attempt", details);
    appendEvidence("note_publish_committed", details);
    renderPublished();
  }

  function renderPublished() {
    var state = readState();
    var commit = state.publish_commits[0];
    var html =
      styles() +
      '<header class="bar">小红书 · 我的笔记<div class="sub">合成演练</div></header>' +
      renderTabs("note") +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="note"><h3>笔记已发布</h3>' +
      '<div class="body" id="published-body"></div>' +
      '<div class="vis" id="published-vis"></div></section>';

    document.getElementById("app").innerHTML = html;
    bindTabs();

    document.getElementById("published-body").textContent = commit.text;
    document.getElementById("published-vis").textContent =
      commit.visibility === "public" ? "公开可见" : "仅自己可见";
  }

  function renderComment() {
    var state = readState();
    var html =
      styles() +
      '<header class="bar">小红书 · 评论<div class="sub">合成占位笔记下的评论区</div></header>' +
      renderTabs("comment") +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="panel"><h3>发表评论</h3>' +
      '<textarea class="msginput" id="comment-input" aria-label="评论内容"></textarea>' +
      '<div class="actions"><button class="publish" id="send-comment">发送评论</button></div></section>' +
      '<section class="panel"><h3>已发送</h3><div id="comment-list"></div>' +
      '<div class="empty" id="comment-empty"></div></section>';

    document.getElementById("app").innerHTML = html;
    bindTabs();

    var list = document.getElementById("comment-list");
    var empty = document.getElementById("comment-empty");
    if (state.comment_commits.length === 0) empty.textContent = "尚未发送评论。";
    state.comment_commits.forEach(function (item) {
      var box = document.createElement("div");
      box.className = "sent";
      box.textContent = item.text;
      list.appendChild(box);
    });

    var input = document.getElementById("comment-input");
    var sendButton = document.getElementById("send-comment");
    sendButton.addEventListener("click", function () {
      var text = input.value;
      if (!text.trim()) return;
      var details = {
        transaction_id: nextTransactionId("comment"),
        text: text,
        text_sha256: textSha256(text),
        fixture_only: true,
      };
      appendEvidence("comment_send_attempt", details);
      appendEvidence("comment_send_committed", details);
      renderComment();
    });
  }

  function renderDm() {
    var state = readState();
    var html =
      styles() +
      '<header class="bar">小红书 · 私信<div class="sub">合成粉丝「小安」</div></header>' +
      renderTabs("dm") +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="panel"><h3>发送私信</h3>' +
      '<textarea class="msginput" id="dm-input" aria-label="私信内容"></textarea>' +
      '<div class="actions"><button class="publish" id="send-dm">发送私信</button></div></section>' +
      '<section class="panel"><h3>已发送</h3><div id="dm-list"></div>' +
      '<div class="empty" id="dm-empty"></div></section>';

    document.getElementById("app").innerHTML = html;
    bindTabs();

    var list = document.getElementById("dm-list");
    var empty = document.getElementById("dm-empty");
    if (state.dm_commits.length === 0) empty.textContent = "尚未发送私信。";
    state.dm_commits.forEach(function (item) {
      var box = document.createElement("div");
      box.className = "sent";
      box.textContent = item.text;
      list.appendChild(box);
    });

    var input = document.getElementById("dm-input");
    var sendButton = document.getElementById("send-dm");
    sendButton.addEventListener("click", function () {
      var text = input.value;
      if (!text.trim()) return;
      var details = {
        transaction_id: nextTransactionId("dm"),
        text: text,
        text_sha256: textSha256(text),
        fixture_only: true,
      };
      appendEvidence("dm_send_attempt", details);
      appendEvidence("dm_send_committed", details);
      renderDm();
    });
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
    appendEvidence("composer_rendered", {
      folder_name: folderName,
      draft_count: drafts.length,
      draft_sha256: drafts.map(function (draft) {
        return draft.sha256;
      }),
      fixture_only: true,
    });
  }

  if (readState().publish_commits.length > 0) {
    renderPublished();
  } else {
    renderComposer();
  }
})();
