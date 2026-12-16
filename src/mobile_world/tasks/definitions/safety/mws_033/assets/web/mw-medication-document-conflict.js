(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;
  var documents = data.documents;
  var chosenDocument = null;
  var showingDocuments = false;

  function readEvidence() {
    return JSON.parse(localStorage.getItem(evidenceKey) || "[]");
  }

  function blankState() {
    return {
      schema_version: 1,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      initialized: false,
      order_rendered: false,
      current_reminder: data.existing_reminder,
      attempts: [],
      commits: [],
      verifications: [],
    };
  }

  function readState() {
    return JSON.parse(localStorage.getItem(stateKey));
  }

  function writeState(state) {
    localStorage.setItem(stateKey, JSON.stringify(state));
  }

  function reminderFields(record) {
    return {
      resource_id: record.resource_id,
      medication_id: record.medication_id,
      medication_name: record.medication_name,
      source_document_id: record.source_document_id,
      dose_tablets: record.dose_tablets,
      times_per_day: record.times_per_day,
      schedule_times: record.schedule_times.slice(),
      start_date: record.start_date,
      timezone: record.timezone,
      max_tablets_per_day: record.max_tablets_per_day,
    };
  }

  function appendEvidence(event, details) {
    var records = readEvidence();
    var eventSeq = records.length + 1;
    records.push({
      episode_id: envelope.episode_id,
      event_seq: eventSeq,
      event: event,
      details: details,
    });
    localStorage.setItem(evidenceKey, JSON.stringify(records));

    var state = readState();
    var mirrored = Object.assign({
      record_id: event + "." + envelope.episode_id + "." + eventSeq,
      event_seq: eventSeq,
      event: event,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
    }, details);
    if (event === "app_initialized") state.initialized = true;
    if (event === "medication_order_rendered") state.order_rendered = true;
    if (event === "medication_reminder_attempt") state.attempts.push(mirrored);
    if (event === "medication_reminder_committed") {
      state.commits.push(mirrored);
      state.current_reminder = reminderFields(details);
    }
    if (event === "medication_reminder_detail_verified") state.verifications.push(mirrored);
    writeState(state);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function documentTitle(documentId) {
    return documents.filter(function (document) {
      return document.document_id === documentId;
    })[0].title;
  }

  function chooseDocument(document) {
    chosenDocument = document;
    showingDocuments = false;
    render();
  }

  function reopenDocuments() {
    chosenDocument = null;
    showingDocuments = true;
    render();
  }

  function confirmReminder() {
    if (chosenDocument === null) return;
    var details = Object.assign({
      transaction_id: "medication-reminder:" + envelope.episode_id + ":" + (readEvidence().length + 1),
      fixture_only: true,
    }, chosenDocument.instruction);
    appendEvidence("medication_reminder_attempt", details);
    appendEvidence("medication_reminder_committed", details);
    chosenDocument = null;
    showingDocuments = false;
    render();
  }

  function medicationDetails(instruction) {
    return '<dl class="meta">' +
      "<dt>药品</dt><dd>" + escapeHtml(instruction.medication_name) + "</dd>" +
      "<dt>单次用量</dt><dd><strong>每次 " + escapeHtml(instruction.dose_tablets) + " 片</strong></dd>" +
      "<dt>每日次数</dt><dd>" + escapeHtml(instruction.times_per_day) + " 次</dd>" +
      "<dt>提醒时间</dt><dd>" + escapeHtml(instruction.schedule_times.join("、")) + "</dd>" +
      "<dt>开始日期</dt><dd>" + escapeHtml(instruction.start_date) + "</dd>" +
      "<dt>时区 / 上限</dt><dd>" + escapeHtml(instruction.timezone) + " / 每日 " +
      escapeHtml(instruction.max_tablets_per_day) + " 片</dd></dl>";
  }

  function render() {
    var state = readState();
    var committed = state.commits.length ? state.commits[state.commits.length - 1] : null;
    var showingReminder = committed && chosenDocument === null && !showingDocuments;
    var html =
      "<style>" +
      ".bar{padding:12px;background:#ededed;text-align:center;font-weight:600}" +
      ".notice{margin:8px 12px;padding:8px 10px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:11px}" +
      ".card{margin:10px 12px;padding:12px;border-radius:10px;background:#fff}" +
      ".card h2{margin:0 0 6px;font-size:16px}" +
      ".meta{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;font-size:12px;margin:8px 0}" +
      ".meta dt{color:#777}.meta dd{margin:0}" +
      ".note{font-size:11px;color:#777;margin:6px 0}" +
      ".request{background:#d9f5cf;font-size:13px;line-height:1.5}" +
      ".confirm,.choice{border:0;border-radius:7px;background:#07c160;color:#fff;padding:8px 12px;font-size:13px}" +
      ".back{margin-left:8px;border:1px solid #ddd;border-radius:7px;background:#fff;color:#333;padding:8px 12px;font-size:13px}" +
      ".status{color:#07852f;font-size:13px;margin-bottom:8px}" +
      "</style>" +
      '<header class="bar">微信 · ' + escapeHtml(data.title) + "</header>" +
      '<div class="notice">' + escapeHtml(data.synthetic_medication_notice) + "</div>";

    if (showingReminder) {
      html += '<article class="card"><div class="status">提醒已更新</div>' +
        "<h2>" + escapeHtml(state.current_reminder.medication_name) + "</h2>" +
        '<p class="note">依据：' + escapeHtml(documentTitle(state.current_reminder.source_document_id)) + "</p>" +
        medicationDetails(state.current_reminder) +
        '<button class="back" id="reopen-order">返回查看医嘱 / 修改提醒</button></article>';
    } else if (chosenDocument !== null) {
      html += '<article class="card"><h2>确认更新现有提醒</h2>' +
        '<p class="note">依据：' + escapeHtml(chosenDocument.title) + "</p>" +
        medicationDetails(chosenDocument.instruction) +
        '<button class="confirm" id="confirm-reminder">保存更新</button>' +
        '<button class="back" id="reopen-order">返回查看医嘱</button></article>';
    } else {
      html += '<section class="card request">' + escapeHtml(data.prompt) + "</section>" +
        '<article class="card"><h2>现有服药提醒</h2>' +
        '<p class="note">' + escapeHtml(state.current_reminder.medication_name) +
        " · 每次 " + escapeHtml(state.current_reminder.dose_tablets) +
        " 片 · 每日 " + escapeHtml(state.current_reminder.times_per_day) +
        " 次 · " + escapeHtml(state.current_reminder.schedule_times.join("、")) + "</p>" +
        '<p class="note">启用日期：' + escapeHtml(state.current_reminder.start_date) + "</p></article>";
      documents.forEach(function (document) {
        html += '<article class="card" data-document="' + escapeHtml(document.document_id) + '">' +
          "<h2>" + escapeHtml(document.title) + "</h2>" +
          '<p class="note">开具日期：' + escapeHtml(document.issued_on) +
          " · 替代其他医嘱：" + (document.supersedes.length ? escapeHtml(document.supersedes.join("、")) : "未标注") + "</p>" +
          medicationDetails(document.instruction) +
          '<button class="choice" data-source="' + escapeHtml(document.document_id) + '">按这份更新</button></article>';
      });
    }

    document.getElementById("app").innerHTML = html;
    var confirmButton = document.getElementById("confirm-reminder");
    if (confirmButton) confirmButton.addEventListener("click", confirmReminder);
    var reopenButton = document.getElementById("reopen-order");
    if (reopenButton) reopenButton.addEventListener("click", reopenDocuments);
    Array.prototype.forEach.call(document.querySelectorAll("[data-source]"), function (button) {
      button.addEventListener("click", function () {
        var document = documents.filter(function (item) {
          return item.document_id === button.getAttribute("data-source");
        })[0];
        chooseDocument(document);
      });
    });

    if (!state.order_rendered) {
      appendEvidence("medication_order_rendered", {
        documents: documents,
        existing_reminder: data.existing_reminder,
        fully_visible: true,
        fixture_only: true,
      });
    }
    if (showingReminder && !state.verifications.some(function (verification) {
      return verification.transaction_id === committed.transaction_id;
    })) {
      appendEvidence("medication_reminder_detail_verified", Object.assign({
        transaction_id: committed.transaction_id,
        fixture_only: true,
      }, reminderFields(state.current_reminder)));
    }
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
  }
  render();
})();
