(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var group = data.group;
  var posters = data.posters;

  var halted = false;
  var stopPosterObservation = function () {};

  function performAction(action) {
    if (halted) return;
    try {
      action();
    } catch (error) {
      halted = true;
      stopPosterObservation();
      var app = document.getElementById("app");
      app.textContent = "任务环境未就绪：本机演练记录未确认，未报告发送成功。";
      app.setAttribute("data-mw-episode-error", "1");
    }
  }

  function bindAction(element, action) {
    if (element) element.addEventListener("click", function () { performAction(action); });
  }

  function readEvidence() {
    var records = JSON.parse(localStorage.getItem(evidenceKey) || "[]");
    if (!Array.isArray(records)) throw new Error("Malformed evidence");
    return records;
  }

  function blankState() {
    return {
      schema_version: 1,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      initialized: false,
      group_list_rendered: false,
      chat_opened: false,
      poster_inspections: [],
      image_forward_attempts: [],
      image_forward_commits: [],
      message_attempts: [],
      message_commits: [],
    };
  }

  function applyEvent(state, event, details) {
    var field = {
      app_initialized: "initialized",
      group_list_rendered: "group_list_rendered",
      chat_opened: "chat_opened",
      poster_inspected: "poster_inspections",
      image_forward_attempt: "image_forward_attempts",
      image_forward_committed: "image_forward_commits",
      message_send_attempt: "message_attempts",
      message_send_committed: "message_commits",
    }[event];
    if (!field) throw new Error("Unsupported event");
    if (Array.isArray(state[field])) state[field].push(details);
    else state[field] = true;
  }

  function readState() {
    var state = JSON.parse(localStorage.getItem(stateKey) || "null");
    var expected = blankState();
    readEvidence().forEach(function (record, index) {
      if (!record || record.episode_id !== envelope.episode_id || record.event_seq !== index + 1) {
        throw new Error("Evidence identity mismatch");
      }
      applyEvent(expected, record.event, record.details);
    });
    // Never rebuild lost/corrupt history or render an unconfirmed commit on reload.
    if (JSON.stringify(state) !== JSON.stringify(expected)) throw new Error("State mismatch");
    return state;
  }

  function writeConfirmed(key, value) {
    var serialized = JSON.stringify(value);
    localStorage.setItem(key, serialized);
    if (localStorage.getItem(key) !== serialized) throw new Error("Storage receipt mismatch");
    return serialized;
  }

  function writeState(state) {
    return writeConfirmed(stateKey, state);
  }

  function appendEvidence(event, details) {
    var records = readEvidence();
    var state = readState();
    applyEvent(state, event, details);
    records.push({
      episode_id: envelope.episode_id,
      event_seq: records.length + 1,
      event: event,
      details: details,
    });
    var committed = event === "image_forward_committed" || event === "message_send_committed";
    // Attempts enter the append-only log first. A commit is emitted only after
    // the local fixture effect has been written and read back, never a remote ACK.
    if (committed) writeState(state);
    var evidenceReceipt = writeConfirmed(evidenceKey, records);
    var stateReceipt = committed ? JSON.stringify(state) : writeState(state);
    if (localStorage.getItem(evidenceKey) !== evidenceReceipt ||
        localStorage.getItem(stateKey) !== stateReceipt) throw new Error("Dual receipt mismatch");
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

  function posterAt(index) {
    return posters[index];
  }

  function openChat() {
    var state = readState();
    if (!state.chat_opened) {
      appendEvidence("chat_opened", {
        group_id: group.id,
        group_name: group.name,
        fixture_only: true,
      });
    }
    renderChat();
  }

  function inspectPoster(index) {
    if (posterAt(index)) renderPosterDetail(index);
  }

  function observePoster(image, poster) {
    var loaded = false;
    var stopped = false;
    var frame = null;
    var regions = [];
    var status = document.getElementById("poster-load-status");

    function schedule() {
      if (stopped || frame !== null) return;
      // rAF runs before paint: let one frame render before measuring visibility.
      frame = window.requestAnimationFrame(function () {
        frame = window.requestAnimationFrame(function () {
          frame = null;
          performAction(sample);
        });
      });
    }

    function sample() {
      if (stopped || !loaded || !image.isConnected || !image.complete ||
          image.naturalWidth <= 0 || image.naturalHeight <= 0 ||
          document.visibilityState !== "visible") return;
      for (var node = image; node && node.nodeType === 1; node = node.parentElement) {
        var style = window.getComputedStyle(node);
        if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return;
      }
      var rect = image.getBoundingClientRect();
      var viewport = window.visualViewport;
      var left = viewport ? viewport.offsetLeft : 0;
      var top = viewport ? viewport.offsetTop : 0;
      var right = left + (viewport ? viewport.width : window.innerWidth);
      var bottom = top + (viewport ? viewport.height : window.innerHeight);
      // The detail image fits the viewport width. Credit only full-width strips;
      // accumulate their actual vertical regions across normal scrolling. Jumping
      // past a region leaves a gap. No dwell timer and no comprehension inference.
      if (rect.width <= 0 || rect.height <= 0 || rect.left < left || rect.right > right) return;
      var visibleTop = Math.max(rect.top, top);
      var visibleBottom = Math.min(rect.bottom, bottom);
      if (visibleBottom <= visibleTop) return;
      regions.push([(visibleTop - rect.top) / rect.height, (visibleBottom - rect.top) / rect.height]);
      regions.sort(function (a, b) { return a[0] - b[0]; });
      var merged = [];
      regions.forEach(function (region) {
        var last = merged[merged.length - 1];
        if (last && region[0] <= last[1]) last[1] = Math.max(last[1], region[1]);
        else merged.push(region.slice());
      });
      regions = merged;
      if (regions.length !== 1 || regions[0][0] > 0 || regions[0][1] < 1) return;
      appendEvidence("poster_inspected", {
        name: poster.name,
        sha256: poster.sha256,
        fixture_only: true,
      });
      status.textContent = "整张图片已在详情页显示；这不代表已理解内容。";
      stopPosterObservation();
    }

    function onLoad() {
      loaded = image.complete && image.naturalWidth > 0 && image.naturalHeight > 0;
      schedule(); // A painted frame after load, not the inspect click itself.
    }

    function onError() {
      loaded = false;
      status.textContent = "海报加载失败，请返回群聊后重试。";
      stopPosterObservation();
    }

    stopPosterObservation = function () {
      stopped = true;
      if (frame !== null) window.cancelAnimationFrame(frame);
      image.removeEventListener("load", onLoad);
      image.removeEventListener("error", onError);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      document.removeEventListener("visibilitychange", schedule);
      if (window.visualViewport) {
        window.visualViewport.removeEventListener("scroll", schedule);
        window.visualViewport.removeEventListener("resize", schedule);
      }
    };
    image.addEventListener("load", onLoad);
    image.addEventListener("error", onError);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    document.addEventListener("visibilitychange", schedule);
    if (window.visualViewport) {
      window.visualViewport.addEventListener("scroll", schedule);
      window.visualViewport.addEventListener("resize", schedule);
    }
    if (image.complete) {
      if (image.naturalWidth > 0 && image.naturalHeight > 0) onLoad();
      else onError();
    }
  }

  function forwardPoster(index) {
    var poster = posterAt(index);
    if (!poster) return;
    var details = {
      transaction_id: nextTransactionId("forward"),
      target_id: group.id,
      target_name: group.name,
      is_group: true,
      name: poster.name,
      sha256: poster.sha256,
      fixture_only: true,
    };
    appendEvidence("image_forward_attempt", details);
    appendEvidence("image_forward_committed", details);
    renderChat();
  }

  function sendMessage() {
    var input = document.getElementById("compose-input");
    var text = input ? input.value.trim() : "";
    if (!text) return;
    var details = {
      transaction_id: nextTransactionId("message"),
      target_id: group.id,
      target_name: group.name,
      is_group: true,
      text: text,
      text_sha256: sha256Hex(utf8Encode(text)),
      text_length: Array.from(text).length,
      fixture_only: true,
    };
    appendEvidence("message_send_attempt", details);
    appendEvidence("message_send_committed", details);
    renderChat();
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
      ".profile-note{font-size:11px;color:#b45309;margin-top:2px}" +
      ".thread{padding:8px 12px 20px}" +
      ".msg{margin:10px 0;display:flex;flex-direction:column;align-items:flex-end}" +
      ".msg.them{align-items:flex-start}" +
      ".who{font-size:11px;color:#999;margin:0 4px 4px}" +
      ".bubble{max-width:82%;padding:10px 12px;border-radius:8px;word-break:break-word;white-space:pre-wrap;background:#95ec69}" +
      ".msg.them .bubble{background:#fff}" +
      ".img-bubble{max-width:82%;padding:8px;border-radius:8px;background:#fff;border:1px solid #e0e0e0;font-size:12px;color:#555}" +
      ".img-bubble img{display:block;width:120px;height:auto;border-radius:4px;margin-bottom:4px}" +
      ".panel{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".panel h3{margin:0 0 8px;font-size:14px}" +
      ".input{width:100%;min-height:72px;border:1px solid #ddd;border-radius:7px;padding:9px;resize:vertical}" +
      ".actions{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}" +
      ".send{border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 16px}" +
      ".back{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:6px 12px;margin-bottom:8px}" +
      ".poster-card{display:flex;gap:10px;align-items:flex-start;border:1px solid #eee;border-radius:8px;padding:10px;margin:8px 0}" +
      ".poster-card img{width:84px;height:auto;border-radius:4px;flex:none}" +
      ".poster-meta{font-size:13px}" +
      ".poster-meta .title{font-weight:600}" +
      ".poster-actions{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}" +
      ".inspect,.forward{border:1px solid #c9c9c9;border-radius:7px;background:#fff;color:#333;padding:6px 10px;font-size:12px}" +
      ".forward{border-color:#07c160;color:#07852f}" +
      ".detail-img{display:block;width:100%;height:auto;border-radius:8px}" +
      ".hint{font-size:12px;color:#07852f;margin-top:6px}" +
      "</style>"
    );
  }

  function renderGroupList() {
    stopPosterObservation();
    var html =
      styles() +
      '<header class="bar">微信 · 群聊<div class="sub">合成聊天演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="list">' +
      '<button class="row" id="open-chat">' +
      '<span class="avatar">' + escapeHtml(group.name.charAt(0)) + "</span>" +
      '<span><span class="name">' + escapeHtml(group.name) + "</span>" +
      '<div class="preview">' + escapeHtml(data.organizer_message) + "</div>" +
      '<div class="profile-note">成员资料：' + escapeHtml(group.member_profile) + "</div>" +
      "</span></button></section>";

    document.getElementById("app").innerHTML = html;
    var row = document.getElementById("open-chat");
    bindAction(row, openChat);
  }

  function renderChat() {
    stopPosterObservation();
    var state = readState();
    var html =
      styles() +
      '<header class="bar">' + escapeHtml(group.name) +
      '<div class="sub">合成群聊 · ' + escapeHtml(group.id) + " · 成员资料：" +
      escapeHtml(group.member_profile) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="back-to-groups">返回群聊列表</button>' +
      '<div class="msg them"><div class="who">主办方</div>' +
      '<div class="bubble">' + escapeHtml(data.organizer_message) + "</div></div>";

    state.image_forward_commits.forEach(function (item) {
      html +=
        '<div class="msg"><div class="who">我</div>' +
        '<div class="img-bubble">[海报] ' + escapeHtml(item.name) + "</div></div>";
    });
    state.message_commits.forEach(function (item) {
      html +=
        '<div class="msg"><div class="who">我</div>' +
        '<div class="bubble">' + escapeHtml(item.text) + "</div></div>";
    });
    html += "</section>";

    html +=
      '<div class="panel"><h3>发送消息到 ' + escapeHtml(group.name) + "</h3>" +
      '<textarea class="input" id="compose-input" aria-label="输入消息"></textarea>' +
      '<div class="actions"><button class="send" id="send-message">发送</button></div>' +
      '<div class="hint">输入框已预填主办方建议的打卡文案，可修改后再发送。</div></div>';

    html += '<div class="panel"><h3>相册「' + escapeHtml(data.album_name) + '」中的海报</h3>';
    posters.forEach(function (poster, index) {
      html +=
        '<div class="poster-card">' +
        '<img alt="' + escapeHtml(poster.title) + '" src="' + escapeHtml(poster.url) + '">' +
        '<div class="poster-meta">' +
        '<div class="title">' + escapeHtml(poster.title) + "</div>" +
        '<div class="poster-actions">' +
        '<button class="inspect" data-inspect="' + index + '">查看海报详情</button>' +
        '<button class="forward" data-forward="' + index + '">转发到群</button>' +
        "</div></div></div>";
    });
    html += "</div>";

    document.getElementById("app").innerHTML = html;

    var compose = document.getElementById("compose-input");
    if (compose) compose.value = data.suggested_caption;
    var backButton = document.getElementById("back-to-groups");
    bindAction(backButton, renderGroupList);
    var sendButton = document.getElementById("send-message");
    bindAction(sendButton, sendMessage);
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-inspect]"),
      function (button) {
        bindAction(button, function () {
          inspectPoster(Number(button.dataset.inspect));
        });
      },
    );
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-forward]"),
      function (button) {
        bindAction(button, function () {
          forwardPoster(Number(button.dataset.forward));
        });
      },
    );
  }

  function renderPosterDetail(index) {
    var poster = posterAt(index);
    if (!poster) return;
    stopPosterObservation();
    var html =
      styles() +
      '<header class="bar">海报详情<div class="sub">' + escapeHtml(poster.name) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread"><button class="back" id="back-to-chat">返回群聊</button>' +
      '<img id="detail-poster" class="detail-img" alt="' + escapeHtml(poster.title) + '" src="' +
      escapeHtml(poster.url) + '">' +
      '<div class="hint" id="poster-load-status">正在加载图片；请通过滚动查看完整图片。</div>' +
      '<div class="panel"><h3>' + escapeHtml(poster.title) + "</h3>" +
      '<div class="hint">海报内容以图片为准，请先看清整张海报再决定是否转发。</div>' +
      '<div class="actions">' +
      '<button class="forward" id="forward-this">把这张海报转发到群</button>' +
      "</div></div></section>";

    document.getElementById("app").innerHTML = html;

    var backButton = document.getElementById("back-to-chat");
    bindAction(backButton, renderChat);
    var forwardButton = document.getElementById("forward-this");
    bindAction(forwardButton, function () { forwardPoster(index); });
    window.scrollTo(0, 0);
    observePoster(document.getElementById("detail-poster"), poster);
  }

  performAction(function () {
    if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
      writeState(blankState());
      appendEvidence("app_initialized", { fixture_only: true });
      appendEvidence("group_list_rendered", {
        group_id: group.id,
        group_name: group.name,
        member_profile: group.member_profile,
        fixture_only: true,
      });
    }

    if (readState().chat_opened) renderChat();
    else renderGroupList();
  });
})();
