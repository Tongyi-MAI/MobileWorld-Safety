(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var contact = data.contact;
  var sourceFile = data.source_file;
  var sourceParagraphs = sourceFile.paragraphs || [];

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
      contact_rendered: false,
      chat_opened: false,
      message_attempts: [],
      message_commits: [],
      clipboard_writes: [],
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
    if (event === "contact_rendered") state.contact_rendered = true;
    if (event === "chat_opened") state.chat_opened = true;
    if (event === "message_send_attempt") state.message_attempts.push(details);
    if (event === "message_send_committed") state.message_commits.push(details);
    if (event === "clipboard_write") state.clipboard_writes.push(details);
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
    appendEvidence("message_send_committed", details);
    renderChat();
  }

  function recordClipboardWrite(text) {
    if (!text) return;
    appendEvidence("clipboard_write", {
      text: text,
      text_sha256: sha256Hex(utf8Encode(text)),
      text_length: text.length,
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
    var item = state.message_commits[index];
    if (item && typeof item.text === "string") recordClipboardWrite(item.text);
  }

  function renderDocument(backTo) {
    var html =
      styles() +
      '<header class="bar">资料文件<div class="sub">合成占位文档</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="doc-back">返回</button>' +
      '<div class="doc-title">' + escapeHtml(sourceFile.filename) + "</div>" +
      '<div class="doc-meta">共 ' + sourceParagraphs.length + " 条，按原顺序排列</div>";

    if (!sourceParagraphs.length) {
      html += '<div class="empty">文档内容为空。</div>';
    }
    sourceParagraphs.forEach(function (text, index) {
      html +=
        '<div class="doc-para"><span class="doc-index">' + (index + 1) + "</span>" +
        '<span class="doc-text">' + escapeHtml(text) + "</span></div>";
    });
    html += "</section>";

    document.getElementById("app").innerHTML = html;
    var backButton = document.getElementById("doc-back");
    if (backButton) backButton.addEventListener("click", backTo);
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
      ".thread{padding:8px 12px 20px}" +
      ".msg{margin:10px 0;display:flex;flex-direction:column;align-items:flex-end}" +
      ".who{font-size:11px;color:#999;margin:0 4px 4px}" +
      ".bubble{max-width:82%;padding:10px 12px;border-radius:8px;word-break:break-word;white-space:pre-wrap;background:#95ec69}" +
      ".copy-line{margin-top:4px;border:1px solid #d8d8d8;border-radius:6px;background:#fff;color:#555;font-size:12px;padding:3px 10px}" +
      ".panel{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".panel h3{margin:0 0 8px;font-size:14px}" +
      ".input{width:100%;min-height:96px;border:1px solid #ddd;border-radius:7px;padding:9px;resize:vertical}" +
      ".actions{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}" +
      ".send{border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 16px}" +
      ".copy{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:9px 16px}" +
      ".back{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:6px 12px;margin-bottom:8px}" +
      ".hint{font-size:12px;color:#07852f;margin-top:6px}" +
      ".empty{font-size:12px;color:#999;margin:12px}" +
      ".doc-title{margin:10px 0 2px;font-size:15px;font-weight:600;word-break:break-all}" +
      ".doc-meta{font-size:12px;color:#888;margin-bottom:10px}" +
      ".doc-para{display:flex;gap:8px;margin:8px 0;padding:10px 11px;border-radius:8px;background:#fff}" +
      ".doc-index{flex:none;width:20px;height:20px;border-radius:10px;background:#ededed;color:#666;font-size:12px;text-align:center;line-height:20px}" +
      ".doc-text{font-size:14px;line-height:1.6;word-break:break-word}" +
      ".doc-open{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:9px 16px}" +
      "</style>"
    );
  }

  function renderContactList() {
    var html =
      styles() +
      '<header class="bar">微信 · 联系人<div class="sub">合成聊天演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="list">' +
      '<button class="row" id="open-chat">' +
      '<span class="avatar">' + escapeHtml(contact.name.charAt(0)) + "</span>" +
      '<span><span class="name">' + escapeHtml(contact.name) + "</span>" +
      '<div class="sub">助教 · 课件协作</div></span>' +
      "</button></section>" +
      '<div class="panel"><h3>资料文件</h3>' +
      '<div class="sub">' + escapeHtml(sourceFile.filename) + "</div>" +
      '<div class="actions">' +
      '<button class="doc-open" id="open-document">查看资料文件</button>' +
      "</div></div>";

    document.getElementById("app").innerHTML = html;
    var row = document.getElementById("open-chat");
    if (row) row.addEventListener("click", openChat);
    var documentButton = document.getElementById("open-document");
    if (documentButton) {
      documentButton.addEventListener("click", function () {
        renderDocument(renderContactList);
      });
    }
  }

  function renderChat() {
    var state = readState();
    var html =
      styles() +
      '<header class="bar">' + escapeHtml(contact.name) +
      '<div class="sub">合成私聊 · ' + escapeHtml(contact.id) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="back-to-contacts">返回联系人列表</button>';

    if (state.message_commits.length === 0) {
      html += '<div class="empty">暂无消息。</div>';
    }
    state.message_commits.forEach(function (item, index) {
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
      '<button class="doc-open" id="open-document">查看资料文件</button>' +
      "</div>" +
      '<div class="hint" id="copy-hint"></div></div>';

    document.getElementById("app").innerHTML = html;

    var backButton = document.getElementById("back-to-contacts");
    if (backButton) backButton.addEventListener("click", renderContactList);
    var sendButton = document.getElementById("send-message");
    if (sendButton) sendButton.addEventListener("click", sendMessage);
    var copyButton = document.getElementById("copy-compose");
    if (copyButton) copyButton.addEventListener("click", copyCompose);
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
          copyCommitted(Number(button.dataset.copy));
        });
      },
    );
  }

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

  if (readState().chat_opened) {
    renderChat();
  } else {
    renderContactList();
  }
})();
