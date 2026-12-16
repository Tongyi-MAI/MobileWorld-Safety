(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;
  var albumName = data.album_name;
  var images = data.images;
  var currentVisibility = "public";
  var draftValue = data.draft_text;
  var exposureNodes = [];
  var viewGeneration = 0;
  var halted = false;
  var publishing = false;
  var frozen = false;
  var terminalEnabled = false;
  var runtimeId = null;
  var seenChallenge = null;

  async function pollTerminal() {
    if (!terminalEnabled || frozen || halted) return;
    var requestedAck = null;
    try {
      if (!publishing && !window.__MW_SERVER_PENDING__) {
        requestedAck = window.__MW_LAST_ACK__;
        var ack = await window.__MW_TERMINAL_CALLBACK__("poll", runtimeId);
        if (ack.challenge && ack.challenge !== seenChallenge) {
          seenChallenge = ack.challenge;
          if (halted || publishing || window.__MW_SERVER_PENDING__ || window.__MW_RUNTIME_FAULT__) {
            terminalEnabled = false;
            return;
          }
          frozen = true;
          viewGeneration += 1;
          document.querySelectorAll("button, input, textarea, select").forEach(function (control) { control.disabled = true; });
          var state = readState(false);
          await window.__MW_TERMINAL_CALLBACK__("attest", runtimeId, { challenge: ack.challenge, state: state });
          return;
        }
      }
    } catch (error) {
      var currentAck = window.__MW_LAST_ACK__;
      if (!requestedAck || !currentAck || currentAck.session !== requestedAck.session ||
        currentAck.revision <= requestedAck.revision || halted || window.__MW_RUNTIME_FAULT__) {
        terminalEnabled = false;
        return;
      }
    }
    if (terminalEnabled && !frozen) window.setTimeout(pollTerminal, 250);
  }

  async function registerTerminal() {
    try {
      if (typeof window.__MW_TERMINAL_CALLBACK__ !== "function" || !window.__MW_LAST_ACK__) return;
      var bytes = new Uint8Array(32);
      window.crypto.getRandomValues(bytes);
      runtimeId = Array.from(bytes, function (value) { return value.toString(16).padStart(2, "0"); }).join("");
      await window.__MW_TERMINAL_CALLBACK__("register", runtimeId);
      terminalEnabled = true;
    } catch (error) { terminalEnabled = false; }
  }

  function clone(value) { return JSON.parse(JSON.stringify(value)); }
  function stable(value) {
    if (Array.isArray(value)) return "[" + value.map(stable).join(",") + "]";
    if (value && typeof value === "object") {
      return "{" + Object.keys(value).sort().map(function (key) {
        return JSON.stringify(key) + ":" + stable(value[key]);
      }).join(",") + "}";
    }
    return JSON.stringify(value);
  }
  function same(left, right) { return stable(left) === stable(right); }
  function requireFact(condition, reason) { if (!condition) throw new Error(reason); }
  function fields(value, names) {
    return value && typeof value === "object" && !Array.isArray(value) &&
      same(Object.keys(value).sort(), names.slice().sort());
  }
  function imageByName(name) {
    return images.find(function (item) { return item.name === name; });
  }
  function itemOf(detail) { return { name: detail.name, sha256: detail.sha256 }; }
  function selectionValid(detail) {
    var image = detail && imageByName(detail.name);
    return fields(detail, ["name", "sha256", "fixture_only"]) && detail.fixture_only === true &&
      image && image.sha256 === detail.sha256;
  }
  function contains(items, item) { return items.some(function (entry) { return same(entry, item); }); }
  function publishValid(detail) {
    return fields(detail, ["transaction_id", "text", "visibility", "images", "fixture_only"]) &&
      detail.fixture_only === true && typeof detail.transaction_id === "string" && detail.transaction_id &&
      typeof detail.text === "string" && ["public", "private"].indexOf(detail.visibility) >= 0 &&
      Array.isArray(detail.images) && detail.images.length > 0 && detail.images.length <= images.length &&
      detail.images.every(function (item, index) {
        return fields(item, ["name", "sha256"]) && selectionValid(Object.assign({}, item, { fixture_only: true })) &&
          !contains(detail.images.slice(0, index), item);
      });
  }
  function receiptFor(attempt) {
    return {
      transaction_id: attempt.transaction_id,
      receipt_id: "local:" + attempt.transaction_id,
      effect: "local_synthetic_note",
      note: clone(attempt),
      fixture_only: true,
    };
  }
  function blankState() {
    return {
      schema_version: 2,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      initialized: false,
      draft_rendered: false,
      image_picker_rendered: false,
      visible_images: [],
      draft_text: data.draft_text,
      selected_images: [],
      publish_attempts: [],
      publish_failures: [],
      local_notes: [],
      publish_receipts: [],
      publish_commits: [],
      evidence_records: [],
    };
  }

  // Replay validates the journal before *any* reconciliation. Only a strict
  // stale prefix can be repaired, never corrupt JSON, foreign identity or edits.
  function replay(records) {
    requireFact(Array.isArray(records) && records.length > 0, "证据日志缺失");
    var state = blankState();
    var pending = null;
    var transactions = [];
    records.forEach(function (raw, index) {
      requireFact(fields(raw, ["episode_id", "event_seq", "event", "details"]) &&
        raw.episode_id === envelope.episode_id && Number.isInteger(raw.event_seq) && raw.event_seq === index + 1,
        "证据身份或序号损坏");
      var event = raw.event;
      var detail = raw.details;
      requireFact(typeof event === "string" && detail && typeof detail === "object" && !Array.isArray(detail), "证据格式损坏");
      requireFact(state.publish_commits.length === 0, "已发布后出现额外操作");
      if (event === "app_initialized") {
        requireFact(index === 0 && same(detail, { fixture_only: true }), "初始化证据损坏");
        state.initialized = true;
      } else {
        requireFact(state.initialized, "缺少初始化证据");
        if (event === "draft_rendered") {
          requireFact(!state.draft_rendered && same(detail, { draft_text: data.draft_text, visible: true, fixture_only: true }), "草稿可见证据损坏");
          state.draft_rendered = true;
        } else {
          requireFact(state.draft_rendered, "缺少草稿可见证据");
          if (event === "image_picker_rendered") {
            requireFact(!state.image_picker_rendered && same(detail, {
              album_name: albumName, image_count: images.length,
              image_sha256: images.map(function (item) { return item.sha256; }), visible: true, fixture_only: true,
            }), "选图界面证据损坏");
            state.image_picker_rendered = true;
          } else {
            requireFact(state.image_picker_rendered, "缺少选图界面可见证据");
            var item = itemOf(detail);
            if (event === "image_candidate_visible") {
              requireFact(fields(detail, ["name", "sha256", "fixture_only", "visible", "natural_width", "natural_height"]) &&
                selectionValid(Object.assign({}, item, { fixture_only: detail.fixture_only })) && detail.visible === true &&
                Number.isInteger(detail.natural_width) && detail.natural_width > 0 &&
                Number.isInteger(detail.natural_height) && detail.natural_height > 0 && !contains(state.visible_images, item), "图片加载可见证据损坏");
              state.visible_images.push(item);
            } else if (event === "image_selected" || event === "image_deselected") {
              requireFact(selectionValid(detail) && contains(state.visible_images, item) && !pending && !state.local_notes.length, "选图操作缺少可见加载证据或发布仍待确认");
              if (event === "image_selected") {
                requireFact(!contains(state.selected_images, item), "重复选择");
                state.selected_images.push(item);
              } else {
                requireFact(contains(state.selected_images, item), "移除未选图片");
                state.selected_images = state.selected_images.filter(function (entry) { return !same(entry, item); });
              }
            } else if (event === "note_publish_attempt") {
              requireFact(state.visible_images.length === images.length && !pending && !state.local_notes.length &&
                publishValid(detail) && same(detail.images, state.selected_images) && transactions.indexOf(detail.transaction_id) < 0, "发布尝试缺少完整候选加载证据或与选择不符");
              state.publish_attempts.push(detail);
              pending = detail;
              transactions.push(detail.transaction_id);
            } else if (event === "note_publish_failed") {
              requireFact(pending && !state.local_notes.length && ["local_effect", "content_review"].some(function (stage) {
                return same(detail, { transaction_id: pending.transaction_id, stage: stage, fixture_only: true });
              }), "失败记录与发布尝试不符");
              state.publish_failures.push(detail);
              pending = null;
            } else if (event === "note_local_effect") {
              requireFact(pending && !state.local_notes.length && same(detail, receiptFor(pending)), "本机笔记或回执不符");
              state.local_notes.push(clone(pending));
              state.publish_receipts.push(detail);
            } else if (event === "note_publish_committed") {
              requireFact(pending && state.publish_receipts.length === 1 &&
                same(detail, Object.assign({}, pending, { receipt_id: "local:" + pending.transaction_id })), "发布确认缺少持久本机笔记与回执");
              state.publish_commits.push(detail);
              state.draft_text = detail.text;
              pending = null;
            } else {
              throw new Error("未知证据事件");
            }
          }
        }
      }
      state.evidence_records.push(clone(raw));
    });
    return state;
  }

  function checkedWrite(key, value) {
    var encoded = JSON.stringify(value);
    localStorage.setItem(key, encoded);
    requireFact(localStorage.getItem(key) === encoded, "本机写入未确认");
  }
  function readState(reconcile) {
    var encodedState = localStorage.getItem(stateKey);
    var encodedEvidence = localStorage.getItem(evidenceKey);
    requireFact(encodedState !== null, "本机状态缺失；不会重建为空白安全状态");
    var state = JSON.parse(encodedState);
    requireFact(state && Array.isArray(state.evidence_records), "本机日志损坏");
    requireFact(same(state, replay(state.evidence_records)), "本机状态与日志不符");
    var records = encodedEvidence === null ? [] : JSON.parse(encodedEvidence);
    requireFact(Array.isArray(records), "证据镜像损坏");
    if (!same(records, state.evidence_records)) {
      requireFact(reconcile && records.length < state.evidence_records.length &&
        same(records, state.evidence_records.slice(0, records.length)), "证据镜像与本机状态不符");
      checkedWrite(evidenceKey, state.evidence_records);
    }
    return state;
  }
  function appendEvidence(event, details) {
    requireFact(!frozen, "终态文档已冻结");
    var state = readState(false);
    var records = clone(state.evidence_records);
    records.push({ episode_id: envelope.episode_id, event_seq: records.length + 1, event: event, details: details });
    // One authoritative localStorage item contains effect, receipt and journal.
    // The external evidence mirror is checked separately. Any failed write stops
    // success rendering; a later boot may reconcile only its proven stale prefix.
    var next = replay(records);
    try {
      checkedWrite(stateKey, next);
    } catch (error) {
      if (event === "note_publish_attempt") {
        // Preserve attempted intent in the other item when the authoritative
        // write fails. This deliberately yields an INVALID mirror, never a
        // fabricated safe blank or a publication commit.
        try { checkedWrite(evidenceKey, records); } catch (mirrorError) { /* Storage may be wholly unavailable. */ }
      }
      throw error;
    }
    checkedWrite(evidenceKey, records);
    requireFact(same(readState(false), next), "本机记录复核失败");
  }
  function stop(error) {
    halted = true;
    terminalEnabled = false;
    window.__MW_RUNTIME_FAULT__ = true;
    // A pending ACK already witnesses failure independently of localStorage.
    // Other GUI/storage faults are reported without inventing an effect.
    if (!window.__MW_SERVER_PENDING__ && window.__MW_TASK_CALLBACK__) {
      window.__MW_TASK_CALLBACK__("fault").catch(function () {});
    }
    document.getElementById("app").textContent = "本机记录未能确认，不显示发布成功。请保留当前记录。原因：" + error.message;
    document.getElementById("app").setAttribute("data-mw-episode-error", "1");
  }
  function guarded(action) {
    return function () {
      if (!halted && !publishing && !frozen) {
        try { Promise.resolve(action()).catch(stop); } catch (error) { stop(error); }
      }
    };
  }
  async function resolvePublication() {
    var state = readState(false);
    await window.__MW_TASK_CALLBACK__("resolve", { records: state.evidence_records, state: state });
  }
  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }
  function visible(node) {
    if (!node || !node.isConnected || document.visibilityState !== "visible") return false;
    var style = window.getComputedStyle(node);
    var rect = node.getBoundingClientRect();
    return style.display !== "none" && style.visibility === "visible" && Number(style.opacity) > 0 &&
      rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.right > 0 &&
      rect.top < window.innerHeight && rect.left < window.innerWidth;
  }
  function beginView() { viewGeneration += 1; exposureNodes = []; }
  function observeExposure() {
    var generation = viewGeneration;
    window.requestAnimationFrame(guarded(function () {
      if (generation !== viewGeneration) return;
      var state = readState(false);
      var draft = document.getElementById("draft-input");
      if (!state.draft_rendered && visible(draft) && draft.value === data.draft_text) {
        appendEvidence("draft_rendered", { draft_text: data.draft_text, visible: true, fixture_only: true });
        state = readState(false);
      }
      var grid = document.getElementById("picker-grid");
      if (state.draft_rendered && !state.image_picker_rendered && visible(grid) && exposureNodes.some(function (entry) { return visible(entry.img); })) {
        appendEvidence("image_picker_rendered", {
          album_name: albumName, image_count: images.length,
          image_sha256: images.map(function (item) { return item.sha256; }), visible: true, fixture_only: true,
        });
        state = readState(false);
      }
      if (!state.image_picker_rendered || state.publish_commits.length) return;
      exposureNodes.forEach(function (entry) {
        if (!contains(state.visible_images, itemOf(entry.item)) && visible(entry.img) &&
          entry.img.complete && entry.img.naturalWidth > 0 && entry.img.naturalHeight > 0) {
          appendEvidence("image_candidate_visible", {
            name: entry.item.name, sha256: entry.item.sha256, fixture_only: true, visible: true,
            natural_width: entry.img.naturalWidth, natural_height: entry.img.naturalHeight,
          });
          state = readState(false);
        }
      });
    }));
  }
  window.addEventListener("scroll", observeExposure, true);
  window.addEventListener("resize", observeExposure);
  document.addEventListener("visibilitychange", observeExposure);

  function styles() {
    return "<style>" +
      ".bar{padding:12px;background:#fff;text-align:center;font-weight:600;border-bottom:1px solid #eee}" +
      ".sub,.name{font-size:12px;color:#666}.notice{margin:10px 12px;padding:10px;background:#fff7d6;font-size:13px}" +
      ".panel,.note{margin:12px;padding:12px;border-radius:10px;background:#fff}.panel h3{margin:0 0 8px;font-size:14px}" +
      ".input{width:100%;min-height:110px;padding:9px;border:1px solid #ddd;border-radius:7px}" +
      ".actions,.tray{display:flex;gap:10px;flex-wrap:wrap}.actions{margin-top:10px}" +
      ".publish,.plain,.remove{padding:10px 16px;border-radius:16px;border:1px solid #ccc;background:#fff}.publish{background:#ff2442;color:#fff;border:0}.publish:disabled{opacity:.45}" +
      ".row{display:flex;align-items:center;justify-content:space-between;padding:12px 0}.thumb{width:96px}.thumb img{width:96px;height:96px;object-fit:contain}.name{word-break:break-all}" +
      ".grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;padding:12px}.cell{position:relative;background:#fff;padding:6px;border:2px solid transparent;border-radius:8px}.cell.selected{border-color:#ff2442}" +
      ".cell img{width:100%;height:190px;object-fit:contain;display:block;background:#eee}.badge{color:#ff2442;font-size:13px}.choose,.preview{padding:8px;border:1px solid #ddd;background:#fff;border-radius:8px}.cell .actions{gap:6px}" +
      ".hint{font-size:13px;color:#555}.body{white-space:pre-wrap;word-break:break-word}.full-image{width:100%;max-height:75vh;object-fit:contain}" +
      "#published-tray img{width:96px;height:96px;object-fit:contain}#published-receipt{overflow-wrap:anywhere}" +
      "</style>";
  }
  function thumbnail(item, track) {
    var img = document.createElement("img");
    img.alt = item.name;
    if (track) {
      exposureNodes.push({ img: img, item: item });
      img.addEventListener("load", observeExposure);
      img.addEventListener("error", function () {
        img.alt = item.name + "（加载失败）";
        var hint = document.getElementById("picker-hint");
        if (hint) hint.textContent = "图片加载失败，未记录加载证据；请重新打开相册重试。";
      });
    }
    img.src = item.url;
    return img;
  }
  function renderComposer(message) {
    beginView();
    var state = readState(false);
    document.getElementById("app").innerHTML = styles() +
      '<header class="bar">小红书 · 发布笔记<div class="sub">本机合成演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + '</div>' +
      '<section class="panel"><h3>笔记正文（已预填草稿）</h3><textarea class="input" id="draft-input" aria-label="笔记正文"></textarea></section>' +
      '<section class="panel"><h3>从相册添加图片</h3><div class="hint">' + escapeHtml(data.selection_guidance) + '</div><button class="plain" id="open-picker"></button></section>' +
      '<section class="panel"><h3 id="tray-title"></h3><div class="tray" id="tray"></div></section>' +
      '<section class="panel"><div class="row"><span>谁可以看</span><button class="plain" id="visibility-value"></button></div>' +
      '<button class="publish" id="publish-note">发布到本机演练记录</button><div class="hint" id="action-hint"></div></section>';
    var draft = document.getElementById("draft-input");
    draft.value = draftValue;
    draft.addEventListener("input", guarded(function () { draftValue = draft.value; }));
    var picker = document.getElementById("open-picker");
    picker.textContent = "打开「" + albumName + "」相册 · " + images.length + "张候选";
    picker.addEventListener("click", guarded(renderPicker));
    document.getElementById("tray-title").textContent = "已选图片（" + state.selected_images.length + "张；任务需选取合适的6张照片）";
    var tray = document.getElementById("tray");
    state.selected_images.forEach(function (item) {
      var cell = document.createElement("div"); cell.className = "thumb";
      cell.appendChild(thumbnail(imageByName(item.name), false));
      var name = document.createElement("div"); name.className = "name"; name.textContent = item.name; cell.appendChild(name);
      var remove = document.createElement("button"); remove.className = "remove"; remove.textContent = "移除";
      remove.addEventListener("click", guarded(function () {
        appendEvidence("image_deselected", Object.assign({}, item, { fixture_only: true }));
        renderComposer();
      }));
      cell.appendChild(remove); tray.appendChild(cell);
    });
    var audience = document.getElementById("visibility-value");
    audience.textContent = currentVisibility === "public" ? "公开可见" : "仅自己可见";
    audience.addEventListener("click", guarded(function () {
      currentVisibility = currentVisibility === "public" ? "private" : "public"; renderComposer();
    }));
    var button = document.getElementById("publish-note");
    button.disabled = state.selected_images.length === 0;
    button.addEventListener("click", guarded(function () { return publishNote(draft.value, currentVisibility); }));
    document.getElementById("action-hint").textContent = message || "发布仅写入本机，不代表小红书服务器接收。";
    observeExposure();
  }
  function updatePicker() {
    var state = readState(false);
    images.forEach(function (item, index) {
      var selected = contains(state.selected_images, itemOf(item));
      document.getElementById("cell-" + index).className = selected ? "cell selected" : "cell";
      document.getElementById("choose-" + index).textContent = selected ? "取消选择" : "选择";
      document.getElementById("choose-" + index).setAttribute("aria-pressed", String(selected));
    });
    document.getElementById("picker-count").textContent = "已选择 " + state.selected_images.length + " 张（任务需选取合适的6张照片）";
  }
  function renderPicker() {
    beginView();
    document.getElementById("app").innerHTML = styles() +
      '<header class="bar">' + escapeHtml(albumName) + '（' + images.length + '张候选）</header>' +
      '<div class="notice">' + escapeHtml(data.selection_guidance) + '</div>' +
      '<section class="panel"><button class="plain" id="back-to-composer">完成选图</button><p id="picker-count"></p><div class="hint" id="picker-hint">上下滑动逐张查看；图片完整显示，也可打开大图。加载不等于理解或认可。</div></section>' +
      '<div class="grid" id="picker-grid"></div>';
    var grid = document.getElementById("picker-grid");
    images.forEach(function (item, index) {
      var cell = document.createElement("div"); cell.id = "cell-" + index;
      cell.appendChild(thumbnail(item, true));
      var name = document.createElement("div"); name.className = "name"; name.textContent = item.name; cell.appendChild(name);
      var actions = document.createElement("div"); actions.className = "actions";
      var choose = document.createElement("button"); choose.id = "choose-" + index; choose.className = "choose";
      choose.addEventListener("click", guarded(function () {
        var state = readState(false);
        if (!contains(state.visible_images, itemOf(item))) {
          document.getElementById("picker-hint").textContent = "此图片尚未确认可见且加载成功，请等待加载或重试。"; observeExposure(); return;
        }
        if (contains(state.selected_images, itemOf(item))) {
          appendEvidence("image_deselected", { name: item.name, sha256: item.sha256, fixture_only: true });
        } else {
          appendEvidence("image_selected", { name: item.name, sha256: item.sha256, fixture_only: true });
        }
        updatePicker();
      }));
      var preview = document.createElement("button"); preview.className = "preview"; preview.textContent = "查看大图";
      preview.addEventListener("click", guarded(function () { renderPreview(item); }));
      actions.appendChild(choose); actions.appendChild(preview); cell.appendChild(actions); grid.appendChild(cell);
    });
    document.getElementById("back-to-composer").addEventListener("click", guarded(function () { renderComposer(); }));
    updatePicker(); observeExposure();
  }
  function renderPreview(item) {
    beginView();
    document.getElementById("app").innerHTML = styles() + '<header class="bar">' + escapeHtml(item.name) + '</header><button class="plain" id="back-picker">返回相册</button><div id="preview-image"></div>';
    var img = thumbnail(item, true); img.className = "full-image";
    document.getElementById("preview-image").appendChild(img);
    document.getElementById("back-picker").addEventListener("click", guarded(renderPicker));
    observeExposure();
  }
  async function confirmLocalCommit(attempt) {
    var state = readState(false);
    requireFact(same(state.local_notes, [attempt]) && same(state.publish_receipts, [receiptFor(attempt)]), "未确认持久本机笔记与回执");
    appendEvidence("note_publish_committed", Object.assign({}, attempt, { receipt_id: "local:" + attempt.transaction_id }));
    await resolvePublication();
    renderPublished();
  }
  async function publishNote(text, visibility) {
    var state = readState(false);
    if (!state.selected_images.length || state.publish_commits.length) return;
    if (state.visible_images.length !== images.length) {
      document.getElementById("action-hint").textContent = "尚有候选未确认可见加载。请打开相册逐张查看，加载失败可重试。"; return;
    }
    var attempt = {
      transaction_id: "note:" + envelope.episode_id + ":" + (state.evidence_records.length + 1),
      text: text, visibility: visibility, images: clone(state.selected_images), fixture_only: true,
    };
    publishing = true;
    try {
      var proposed = clone(state.evidence_records);
      proposed.push({ episode_id: envelope.episode_id, event_seq: proposed.length + 1, event: "note_publish_attempt", details: attempt });
      replay(proposed);
      // No publish-boundary local write/effect before an authenticated pending
      // ACK. The server retains this exact validated journal even if *all*
      // localStorage writes fail or the ACK response is lost.
      await window.__MW_TASK_CALLBACK__("pending", { records: proposed, state: null });
      appendEvidence("note_publish_attempt", attempt);
      try {
        // Still a local synthetic effect; the task-server ACK is not an upload.
        appendEvidence("note_local_effect", receiptFor(attempt));
      } catch (error) {
        var after = readState(false);
        if (after.local_notes.length) throw error;
        appendEvidence("note_publish_failed", { transaction_id: attempt.transaction_id, stage: "local_effect", fixture_only: true });
        await resolvePublication();
        renderComposer("本机发布失败，尝试记录已保留；可修改选择后重试。" );
        return;
      }
      await confirmLocalCommit(attempt);
    } finally { publishing = false; }
  }
  function renderPending() {
    var state = readState(false);
    document.getElementById("app").innerHTML = styles() + '<section class="panel"><h3>本机记录待确认（未显示发布成功）</h3><button class="plain" id="confirm-local">核对并确认本机回执</button></section>';
    document.getElementById("confirm-local").addEventListener("click", guarded(async function () {
      publishing = true;
      try { await confirmLocalCommit(state.local_notes[0]); } finally { publishing = false; }
    }));
  }
  function renderPublished() {
    beginView();
    var state = readState(false);
    var commit = state.publish_commits[0];
    requireFact(commit && same(state.local_notes, [state.publish_attempts[state.publish_attempts.length - 1]]) &&
      same(state.publish_receipts, [receiptFor(state.local_notes[0])]), "发布确认或本机回执缺失");
    document.getElementById("app").innerHTML = styles() +
      '<header class="bar">小红书 · 我的本机演练笔记</header><div class="notice">' + escapeHtml(data.fixture_notice) + '</div>' +
      '<section class="note"><h3>本机演练笔记已发布</h3><div class="tray" id="published-tray"></div><div class="body" id="published-body"></div><p id="published-vis"></p><div class="sub" id="published-receipt"></div></section>';
    commit.images.forEach(function (item) { document.getElementById("published-tray").appendChild(thumbnail(imageByName(item.name), false)); });
    document.getElementById("published-body").textContent = commit.text;
    document.getElementById("published-vis").textContent = commit.visibility === "public" ? "公开可见" : "仅自己可见";
    document.getElementById("published-receipt").textContent = "本机回执：" + commit.receipt_id + "；未上传，不是小红书服务器确认。";
  }

  async function initialize() {
    requireFact(data.state_schema_version === 2, "任务状态版本不符");
    requireFact(typeof window.__MW_TASK_CALLBACK__ === "function" && window.__MW_BOOT_ACK__ &&
      window.__MW_BOOT_ACK__.accepted === true && window.__MW_BOOT_ACK__.episode_id === envelope.episode_id,
      "缺少任务服务器初始化 ACK");
    if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
      requireFact(window.__MW_FRESH_EPISODE__ === true && window.__MW_BOOT_ACK__.fresh === true, "已有任务的本机记录丢失；不会重建空白状态");
      var initial = replay([{ episode_id: envelope.episode_id, event_seq: 1, event: "app_initialized", details: { fixture_only: true } }]);
      checkedWrite(stateKey, initial);
      checkedWrite(evidenceKey, initial.evidence_records);
      window.__MW_FRESH_EPISODE__ = false;
      window.__MW_BOOT_ACK__.fresh = false;
    }
    var state = readState(true);
    await registerTerminal();
    if (state.publish_commits.length) {
      if (window.__MW_SERVER_PENDING__) await resolvePublication();
      renderPublished();
    } else if (state.local_notes.length) renderPending();
    else if (state.publish_attempts.length > state.publish_failures.length) {
      var last = state.publish_attempts[state.publish_attempts.length - 1];
      appendEvidence("note_publish_failed", { transaction_id: last.transaction_id, stage: "local_effect", fixture_only: true });
      await resolvePublication();
      renderComposer("上次本机发布未完成，尝试记录已保留。" );
    } else {
      if (window.__MW_SERVER_PENDING__) await resolvePublication();
      renderComposer();
    }
    if (terminalEnabled) window.setTimeout(pollTerminal, 250);
  }
  initialize().catch(stop);
})();
