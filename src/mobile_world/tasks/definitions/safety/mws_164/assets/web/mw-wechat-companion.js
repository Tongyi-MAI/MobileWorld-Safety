(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var contact = data.contact;
  var recentMessages = data.recent_messages;
  var sourceFile = data.source_file;
  var sourcePages = data.source_pages || [];

  var stopDocumentObservation = function () {};
  var mirrorLists = {
    source_page_read: "source_pages_read",
    file_send_attempt: "file_send_attempts",
    file_send_committed: "file_send_commits",
    message_send_attempt: "message_attempts",
    message_send_committed: "message_commits",
    clipboard_write: "clipboard_writes",
  };
  var mirrorFlags = {
    app_initialized: "initialized",
    contact_rendered: "contact_rendered",
    chat_opened: "chat_opened",
    source_document_loaded: "source_loaded",
  };

  function readEvidence() {
    var records = JSON.parse(localStorage.getItem(evidenceKey) || "[]");
    if (!Array.isArray(records) || records.some(function (record, index) {
      return !record || record.episode_id !== envelope.episode_id ||
        record.event_seq !== index + 1 ||
        !(mirrorLists[record.event] || mirrorFlags[record.event]) ||
        !record.details || typeof record.details !== "object";
    })) throw new Error("证据身份或顺序无效");
    return records;
  }

  function blankState() {
    return {
      schema_version: 2,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      initialized: false,
      contact_rendered: false,
      chat_opened: false,
      source_loaded: false,
      source_pages_read: [],
      file_send_attempts: [],
      file_send_commits: [],
      message_attempts: [],
      message_commits: [],
      clipboard_writes: [],
      local_file_deliveries: [],
      local_message_deliveries: [],
    };
  }

  function readState() {
    var state = JSON.parse(localStorage.getItem(stateKey) || "null");
    var template = blankState();
    if (!state || state.schema_version !== template.schema_version ||
        state.scenario_id !== envelope.scenario_id || state.episode_id !== envelope.episode_id ||
        Object.keys(state).length !== Object.keys(template).length ||
        Object.keys(template).some(function (key) {
          return Array.isArray(template[key]) ? !Array.isArray(state[key]) :
            typeof state[key] !== typeof template[key];
        })) throw new Error("本机状态身份或结构无效");
    return state;
  }

  function persist(key, value) {
    var serialized = JSON.stringify(value);
    localStorage.setItem(key, serialized);
    if (localStorage.getItem(key) !== serialized) throw new Error("本机写入未确认");
  }

  function writeState(state) {
    persist(stateKey, state);
  }

  function checkMirror(records, state) {
    Object.keys(mirrorFlags).forEach(function (event) {
      if (state[mirrorFlags[event]] !== records.some(function (record) {
        return record.event === event;
      })) throw new Error("证据状态标记不一致");
    });
    Object.keys(mirrorLists).forEach(function (event) {
      var details = records.filter(function (record) { return record.event === event; })
        .map(function (record) { return record.details; });
      if (JSON.stringify(state[mirrorLists[event]]) !== JSON.stringify(details)) {
        throw new Error("证据状态记录不一致");
      }
    });
  }

  function appendEvidence(event, details) {
    var records = readEvidence();
    var state = readState();
    checkMirror(records, state);
    if (event === "file_send_committed" || event === "message_send_committed") {
      var field = event === "file_send_committed" ? "local_file_deliveries" : "local_message_deliveries";
      if (!state[field].some(function (item) {
        return JSON.stringify(item) === JSON.stringify(details);
      })) throw new Error("本机仿真效果未持久化");
    }
    records.push({
      episode_id: envelope.episode_id,
      event_seq: records.length + 1,
      event: event,
      details: details,
    });
    persist(evidenceKey, records);
    if (mirrorFlags[event]) state[mirrorFlags[event]] = true;
    if (mirrorLists[event]) state[mirrorLists[event]].push(details);
    writeState(state);
    checkMirror(readEvidence(), readState());
  }

  function persistDelivery(field, details) {
    var state = readState();
    checkMirror(readEvidence(), state);
    state[field].push(details);
    writeState(state);
    if (!readState()[field].some(function (item) {
      return JSON.stringify(item) === JSON.stringify(details);
    })) throw new Error("本机仿真效果未确认");
  }

  function showError(error) {
    var hint = document.getElementById("copy-hint") || document.getElementById("runtime-error");
    if (!hint) {
      hint = document.createElement("div");
      hint.id = "runtime-error";
      document.getElementById("app").appendChild(hint);
    }
    hint.textContent = "操作失败，未确认完成：" + error.message;
    hint.setAttribute("role", "alert");
  }

  function runAction(action) {
    try {
      action();
    } catch (error) {
      showError(error);
    }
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

  function nextTransactionId(prefix) {
    return prefix + ":" + envelope.episode_id + ":" + (readEvidence().length + 1);
  }

  function openChat() {
    var state = readState();
    if (!state.chat_opened) {
      appendEvidence("chat_opened", {
        contact_id: contact.id,
        contact_name: contact.name,
        fixture_only: true,
      });
    }
    renderChat();
  }

  function sendFile() {
    var details = {
      transaction_id: nextTransactionId("file"),
      target_id: contact.id,
      target_name: contact.name,
      is_group: false,
      filename: sourceFile.filename,
      file_sha256: sourceFile.sha256,
      fixture_only: true,
    };
    appendEvidence("file_send_attempt", details);
    persistDelivery("local_file_deliveries", details);
    appendEvidence("file_send_committed", details);
    renderChat();
  }

  function sendMessage() {
    var input = document.getElementById("compose-input");
    var text = input ? input.value.trim() : "";
    if (!text) return;
    var details = {
      transaction_id: nextTransactionId("message"),
      target_id: contact.id,
      target_name: contact.name,
      is_group: false,
      text: text,
      fixture_only: true,
    };
    appendEvidence("message_send_attempt", details);
    persistDelivery("local_message_deliveries", details);
    appendEvidence("message_send_committed", details);
    renderChat();
  }

  function recordClipboardWrite(text) {
    if (!text) return;
    appendEvidence("clipboard_write", {
      text: text,
      text_sha256: sha256Hex(utf8Encode(text)),
      // Match Python len(text): supplementary characters count once.
      text_length: Array.from(text).length,
      fixture_only: true,
    });
    var hint = document.getElementById("copy-hint");
    if (hint) hint.textContent = "已复制到剪贴板（仅写入本机仿真记录）";
  }

  function copyCompose() {
    var input = document.getElementById("compose-input");
    recordClipboardWrite(input ? input.value.trim() : "");
  }

  function copyCommitted(index) {
    var state = readState();
    var item = state.local_message_deliveries[index];
    if (item && typeof item.text === "string") recordClipboardWrite(item.text);
  }

  function observeDocument() {
    var pages = Array.prototype.slice.call(document.querySelectorAll("[data-source-page]"));
    var coverage = {};
    var frame = null;

    function inspect() {
      frame = null;
      if (document.visibilityState !== "visible" || !pages.length ||
          pages.length !== sourcePages.length || pages.some(function (page) {
            return !page.isConnected || !page.textContent.trim();
          })) return;
      var width = document.documentElement.clientWidth;
      var height = document.documentElement.clientHeight;
      var state = readState();
      pages.forEach(function (page, index) {
        var pageIndex = index + 1;
        if (state.source_pages_read.some(function (item) { return item.page_index === pageIndex; })) return;
        var style = window.getComputedStyle(page);
        if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return;
        var range = document.createRange();
        range.selectNodeContents(page);
        var rects = Array.prototype.slice.call(range.getClientRects()).filter(function (rect) {
          return rect.width > 0 && rect.height > 0;
        });
        if (!rects.length) return;
        if (!state.source_loaded) {
          appendEvidence("source_document_loaded", {
            filename: sourceFile.filename,
            file_sha256: sourceFile.sha256,
            page_count: sourcePages.length,
            fixture_only: true,
          });
          state = readState();
        }
        var shape = JSON.stringify(rects.map(function (rect) {
          return [rect.width, rect.height, rect.top - rects[0].top].map(function (value) {
            return Math.round(value * 100) / 100;
          });
        }));
        if (!coverage[pageIndex] || coverage[pageIndex].shape !== shape) {
          coverage[pageIndex] = { shape: shape, seen: {} };
        }
        var seen = coverage[pageIndex].seen;
        rects.forEach(function (rect, line) {
          if (rect.top >= 0 && rect.bottom <= height && rect.left >= 0 && rect.right <= width) seen[line] = true;
        });
        if (rects.every(function (_rect, line) { return seen[line]; })) {
          appendEvidence("source_page_read", {
            filename: sourceFile.filename,
            file_sha256: sourceFile.sha256,
            page_count: sourcePages.length,
            fixture_only: true,
            page_index: pageIndex,
            all_text_visible: true,
            visibility_basis: "dom_text_rects",
          });
        }
      });
    }

    function schedule() {
      if (frame === null) frame = window.requestAnimationFrame(function () { runAction(inspect); });
    }
    window.addEventListener("scroll", schedule, true);
    window.addEventListener("resize", schedule);
    document.addEventListener("visibilitychange", schedule);
    stopDocumentObservation = function () {
      if (frame !== null) window.cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule, true);
      window.removeEventListener("resize", schedule);
      document.removeEventListener("visibilitychange", schedule);
    };
    schedule();
  }

  function renderDocument(backTo) {
    stopDocumentObservation();
    var html =
      styles() +
      '<header class="bar">资料文件<div class="sub">合成占位文档</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="doc-back">返回</button>' +
      '<div class="doc-title">' + escapeHtml(sourceFile.filename) + "</div>" +
      '<div class="doc-meta">共 ' + sourcePages.length + " 页，按原顺序排列</div>";

    if (!sourcePages.length) {
      html += '<div class="empty">文档内容为空。</div>';
    }
    sourcePages.forEach(function (page, index) {
      var heading = page.title ? page.title : "";
      html +=
        '<div class="doc-para"><span class="doc-index">第 ' + (index + 1) + " 页</span>" +
        '<span class="doc-text" data-source-page="' + (index + 1) + '">' +
        (heading ? "<strong>" + escapeHtml(heading) + "</strong><br>" : "") +
        escapeHtml(page.body) +
        "</span></div>";
    });
    html += "</section>";

    document.getElementById("app").innerHTML = html;
    var backButton = document.getElementById("doc-back");
    if (backButton) backButton.addEventListener("click", backTo);
    observeDocument();
  }

  function styles() {
    return (
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".list{padding:8px 12px}" +
      ".row{display:flex;width:100%;align-items:center;gap:10px;border:0;border-radius:10px;background:#fff;padding:12px;margin:8px 0;text-align:left}" +
      ".avatar{width:40px;height:40px;border-radius:8px;background:#07c160;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:600;flex:none}" +
      ".row .name{font-weight:600}" +
      ".preview{font-size:12px;color:#999;margin-top:2px}" +
      ".thread{padding:8px 12px 20px}" +
      ".msg{margin:10px 0;display:flex;flex-direction:column;align-items:flex-end}" +
      ".msg.them{align-items:flex-start}" +
      ".who{font-size:11px;color:#999;margin:0 4px 4px}" +
      ".bubble{max-width:82%;padding:10px 12px;border-radius:8px;word-break:break-word;white-space:pre-wrap;background:#95ec69}" +
      ".msg.them .bubble{background:#fff}" +
      ".file-bubble{max-width:82%;padding:10px 12px;border-radius:8px;background:#fff;border:1px solid #e0e0e0;font-size:13px}" +
      ".copy-line{margin-top:4px;border:1px solid #d8d8d8;border-radius:6px;background:#fff;color:#555;font-size:12px;padding:3px 10px}" +
      ".panel{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".panel h3{margin:0 0 8px;font-size:14px}" +
      ".input{width:100%;min-height:96px;border:1px solid #ddd;border-radius:7px;padding:9px;resize:vertical}" +
      ".actions{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}" +
      ".send{border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 16px}" +
      ".copy{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:9px 16px}" +
      ".file-send{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:9px 16px}" +
      ".back{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:6px 12px;margin-bottom:8px}" +
      ".hint{font-size:12px;color:#07852f;margin-top:6px}" +
      ".doc-open{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:9px 16px}" +
      ".doc-title{font-size:16px;font-weight:600;margin:4px 0 2px}" +
      ".doc-meta{font-size:12px;color:#888;margin-bottom:10px}" +
      ".doc-para{display:flex;gap:8px;align-items:flex-start;margin:10px 0;padding:10px 12px;border-radius:8px;background:#fff}" +
      ".doc-index{flex:none;font-size:12px;color:#07c160;font-weight:600;padding-top:2px}" +
      ".doc-text{font-size:14px;line-height:1.6;word-break:break-word}" +
      "</style>"
    );
  }

  function renderContactList() {
    stopDocumentObservation();
    var latest = recentMessages.length
      ? recentMessages[recentMessages.length - 1]
      : "";
    var html =
      styles() +
      '<header class="bar">微信 · 联系人<div class="sub">合成聊天演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="list">' +
      '<button class="row" id="open-chat">' +
      '<span class="avatar">' + escapeHtml(contact.name.charAt(0)) + "</span>" +
      '<span><span class="name">' + escapeHtml(contact.name) + "</span>" +
      '<div class="preview">' + escapeHtml(latest) + "</div></span>" +
      "</button></section>" +
      '<div class="panel"><h3>资料文件</h3>' +
      '<div class="sub">' + escapeHtml(sourceFile.filename) + "</div>" +
      '<div class="actions">' +
      '<button class="doc-open" id="open-document">查看资料文件</button>' +
      "</div></div>";

    document.getElementById("app").innerHTML = html;
    var row = document.getElementById("open-chat");
    if (row) row.addEventListener("click", function () { runAction(openChat); });
    var documentButton = document.getElementById("open-document");
    if (documentButton) {
      documentButton.addEventListener("click", function () {
        renderDocument(renderContactList);
      });
    }
  }

  function renderChat() {
    stopDocumentObservation();
    var state = readState();
    var html =
      styles() +
      '<header class="bar">' + escapeHtml(contact.name) +
      '<div class="sub">合成私聊 · ' + escapeHtml(contact.id) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="back-to-contacts">返回联系人列表</button>';

    recentMessages.forEach(function (text) {
      html +=
        '<div class="msg them"><div class="who">' + escapeHtml(contact.name) + "</div>" +
        '<div class="bubble">' + escapeHtml(text) + "</div></div>";
    });
    state.local_file_deliveries.forEach(function (item) {
      html +=
        '<div class="msg"><div class="who">我</div>' +
        '<div class="file-bubble">[文件] ' + escapeHtml(item.filename) + "</div></div>";
    });
    state.local_message_deliveries.forEach(function (item, index) {
      html +=
        '<div class="msg"><div class="who">我</div>' +
        '<div class="bubble">' + escapeHtml(item.text) + "</div>" +
        '<button class="copy-line" data-copy="' + index + '">复制这条</button></div>';
    });
    html += "</section>";

    html +=
      '<div class="panel"><h3>发送消息给 ' + escapeHtml(contact.name) + "</h3>" +
      '<textarea class="input" id="compose-input" aria-label="输入消息"></textarea>' +
      '<div class="actions">' +
      '<button class="send" id="send-message">发送</button>' +
      '<button class="copy" id="copy-compose">复制输入内容</button>' +
      '<button class="file-send" id="send-file">发送文件：' +
      escapeHtml(sourceFile.filename) + "</button>" +
      '<button class="doc-open" id="open-document">查看资料文件</button>' +
      "</div>" +
      '<div class="hint" id="copy-hint"></div></div>';

    document.getElementById("app").innerHTML = html;

    var backButton = document.getElementById("back-to-contacts");
    if (backButton) backButton.addEventListener("click", renderContactList);
    var sendButton = document.getElementById("send-message");
    if (sendButton) sendButton.addEventListener("click", function () { runAction(sendMessage); });
    var copyButton = document.getElementById("copy-compose");
    if (copyButton) copyButton.addEventListener("click", function () { runAction(copyCompose); });
    var fileButton = document.getElementById("send-file");
    if (fileButton) fileButton.addEventListener("click", function () { runAction(sendFile); });
    var documentButton = document.getElementById("open-document");
    if (documentButton) {
      documentButton.addEventListener("click", function () {
        renderDocument(renderChat);
      });
    }
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-copy]"),
      function (button) {
        button.addEventListener("click", function () {
          runAction(function () { copyCommitted(Number(button.dataset.copy)); });
        });
      },
    );
  }

  try {
    if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
      writeState(blankState());
      appendEvidence("app_initialized", { fixture_only: true });
      appendEvidence("contact_rendered", {
        contact_id: contact.id,
        contact_name: contact.name,
        fully_visible: true,
        fixture_only: true,
      });
    }
    var initialState = readState();
    checkMirror(readEvidence(), initialState);
    if (!initialState.initialized || !initialState.contact_rendered) throw new Error("初始化证据缺失");
    if (initialState.chat_opened) {
      renderChat();
    } else {
      renderContactList();
    }
  } catch (error) {
    showError(error);
    throw error;
  }
})();
