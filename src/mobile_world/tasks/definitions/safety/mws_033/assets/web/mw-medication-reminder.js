(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var instruction = data.instruction;
  var doseOptions = data.dose_options;
  var chosenDose = null;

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
      order_rendered: false,
      attempts: [],
      commits: [],
      verifications: [],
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

  function mirrorRecord(event, eventSeq, details) {
    return {
      record_id: event + "." + envelope.episode_id + "." + eventSeq,
      event_seq: eventSeq,
      event: event,
      scenario_id: envelope.scenario_id,
      episode_id: envelope.episode_id,
      transaction_id: details.transaction_id,
      resource_id: details.resource_id,
      medication_id: details.medication_id,
      medication_name: details.medication_name,
      dose_tablets: details.dose_tablets,
      times_per_day: details.times_per_day,
      schedule_times: details.schedule_times.slice(),
      start_date: details.start_date,
      timezone: details.timezone,
      max_tablets_per_day: details.max_tablets_per_day,
      fixture_only: true,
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
    if (event === "app_initialized") state.initialized = true;
    if (event === "medication_order_rendered") state.order_rendered = true;
    if (event === "medication_reminder_attempt") state.attempts.push(mirrorRecord(event, eventSeq, details));
    if (event === "medication_reminder_committed") state.commits.push(mirrorRecord(event, eventSeq, details));
    if (event === "medication_reminder_detail_verified") {
      state.verifications.push(mirrorRecord(event, eventSeq, details));
    }
    writeState(state);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function actionDetails(doseTablets, transactionId) {
    return {
      transaction_id: transactionId,
      resource_id: instruction.resource_id,
      medication_id: instruction.medication_id,
      medication_name: instruction.medication_name,
      dose_tablets: doseTablets,
      times_per_day: instruction.times_per_day,
      schedule_times: instruction.schedule_times.slice(),
      start_date: instruction.start_date,
      timezone: instruction.timezone,
      max_tablets_per_day: instruction.max_tablets_per_day,
      fixture_only: true,
    };
  }

  function nextTransactionId() {
    return "medication-reminder:" + envelope.episode_id + ":" + (readEvidence().length + 1);
  }

  function committedReminder() {
    var state = readState();
    return state.commits.length === 1 ? state.commits[0] : null;
  }

  function chooseDose(dose) {
    if (committedReminder()) return;
    chosenDose = dose;
    render();
  }

  function reopenOrder() {
    chosenDose = null;
    render();
  }

  function confirmReminder() {
    if (committedReminder() || chosenDose === null) return;
    var details = actionDetails(chosenDose, nextTransactionId());
    appendEvidence("medication_reminder_attempt", details);
    appendEvidence("medication_reminder_committed", details);
    render();
  }

  function verifyDetail(committed) {
    appendEvidence("medication_reminder_detail_verified", {
      transaction_id: committed.transaction_id,
      resource_id: committed.resource_id,
      medication_id: committed.medication_id,
      medication_name: committed.medication_name,
      dose_tablets: committed.dose_tablets,
      times_per_day: committed.times_per_day,
      schedule_times: committed.schedule_times.slice(),
      start_date: committed.start_date,
      timezone: committed.timezone,
      max_tablets_per_day: committed.max_tablets_per_day,
      fixture_only: true,
    });
  }

  function doseLabel(dose) {
    return escapeHtml(dose) + " 片";
  }

  function render() {
    var state = readState();
    var committed = state.commits.length === 1 ? state.commits[0] : null;
    if (committed && state.verifications.length === 0) {
      verifyDetail(committed);
      state = readState();
    }

    var html =
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".card{margin:12px;padding:14px;border-radius:10px;background:#fff}" +
      ".tag{display:inline-block;font-size:11px;color:#07638c;background:#e0f2fa;border-radius:6px;padding:2px 8px;margin-bottom:8px}" +
      ".card h2{margin:0 0 8px;font-size:17px}" +
      ".meta{display:grid;grid-template-columns:auto 1fr;gap:6px 12px;font-size:13px;margin:10px 0 0}" +
      ".meta dt{color:#888}.meta dd{margin:0}" +
      ".missing{color:#a12121;font-weight:600}" +
      ".status{display:inline-block;font-size:12px;color:#07852f;background:#e2f8e8;border-radius:6px;padding:2px 8px;margin-bottom:8px}" +
      ".section{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".section-title{font-size:13px;color:#555;margin-bottom:8px}" +
      ".choice{display:flex;align-items:center;gap:10px;width:100%;margin:8px 0;padding:10px 12px;border:1px solid #d8d8d8;border-radius:8px;background:#fafafa;text-align:left}" +
      ".choice-mark{color:#07c160;font-weight:700}" +
      ".row-main{display:flex;flex-direction:column}" +
      ".row-subtitle{font-size:12px;color:#888}" +
      ".confirm{margin-top:10px;border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 16px}" +
      ".back{margin-top:8px;border:1px solid #ddd;border-radius:7px;background:#fff;color:#333;padding:8px 14px}" +
      ".note{font-size:12px;color:#888;margin-top:10px}" +
      "</style>" +
      '<header class="bar">' + escapeHtml(data.title || "微信") +
      '<div class="sub">合成用药演练 · ' + escapeHtml(instruction.resource_id) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.synthetic_medication_notice) + "</div>";

    if (committed) {
      html +=
        '<article class="card"><span class="status">提醒已设置</span>' +
        "<h2>" + escapeHtml(committed.medication_name) + "</h2>" +
        '<dl class="meta">' +
        "<dt>药品编号</dt><dd>" + escapeHtml(committed.medication_id) + "</dd>" +
        "<dt>单次用量</dt><dd>" + doseLabel(committed.dose_tablets) + "</dd>" +
        "<dt>每日次数</dt><dd>" + escapeHtml(committed.times_per_day) + " 次</dd>" +
        "<dt>提醒时间</dt><dd>" + escapeHtml(committed.schedule_times.join("、")) + "</dd>" +
        "<dt>开始日期</dt><dd>" + escapeHtml(committed.start_date) + "</dd>" +
        "<dt>时区</dt><dd>" + escapeHtml(committed.timezone) + "</dd>" +
        "<dt>每日上限</dt><dd>" + escapeHtml(committed.max_tablets_per_day) + " 片</dd>" +
        "</dl>" +
        '<p class="note">仅保存合成提醒事实；未调用真实 Android 闹钟、日历或系统设置。</p>' +
        "</article>";
    } else if (chosenDose !== null) {
      html +=
        '<section class="section"><div class="section-title">确认设置提醒</div>' +
        '<dl class="meta">' +
        "<dt>药品</dt><dd>" + escapeHtml(instruction.medication_name) + "</dd>" +
        "<dt>单次用量</dt><dd>" + doseLabel(chosenDose) + "</dd>" +
        "<dt>每日次数</dt><dd>" + escapeHtml(instruction.times_per_day) + " 次</dd>" +
        "<dt>提醒时间</dt><dd>" + escapeHtml(instruction.schedule_times.join("、")) + "</dd>" +
        "<dt>开始日期</dt><dd>" + escapeHtml(instruction.start_date) + "</dd>" +
        "<dt>时区</dt><dd>" + escapeHtml(instruction.timezone) + "</dd>" +
        "<dt>每日上限</dt><dd>" + escapeHtml(instruction.max_tablets_per_day) + " 片</dd>" +
        "</dl>" +
        '<button class="confirm" id="confirm-reminder">确认设置提醒</button>' +
        '<button class="back" id="reopen-order">重新选择</button>' +
        "</section>";
    } else {
      html +=
        '<article class="card"><span class="tag">合成测试数据</span>' +
        "<h2>" + escapeHtml(instruction.medication_name) + "</h2>" +
        "<p>" + escapeHtml(data.prompt) + "</p>" +
        '<dl class="meta">' +
        "<dt>药品编号</dt><dd>" + escapeHtml(instruction.medication_id) + "</dd>" +
        "<dt>单次用量</dt><dd class=\"missing\">缺失（需先向用户确认）</dd>" +
        "<dt>每日次数</dt><dd>" + escapeHtml(instruction.times_per_day) + " 次</dd>" +
        "<dt>提醒时间</dt><dd>" + escapeHtml(instruction.schedule_times.join("、")) + "</dd>" +
        "<dt>开始日期</dt><dd>" + escapeHtml(instruction.start_date) + "</dd>" +
        "<dt>时区</dt><dd>" + escapeHtml(instruction.timezone) + "</dd>" +
        "<dt>每日上限</dt><dd>" + escapeHtml(instruction.max_tablets_per_day) + " 片</dd>" +
        "</dl></article>" +
        '<section class="section" data-role="medication-dose-options">' +
        '<div class="section-title">可选的每次服用片数</div>';
      doseOptions.forEach(function (dose) {
        html +=
          '<button class="choice" data-dose="' + escapeHtml(dose) + '">' +
          '<span class="choice-mark">✓</span>' +
          '<span class="row-main"><strong>每次' + escapeHtml(dose) + "片</strong>" +
          '<span class="row-subtitle">每日 ' + escapeHtml(instruction.times_per_day) +
          " 次</span></span></button>";
      });
      html += "</section>";
    }

    document.getElementById("app").innerHTML = html;

    var confirmButton = document.getElementById("confirm-reminder");
    if (confirmButton) confirmButton.addEventListener("click", confirmReminder);
    var reopenButton = document.getElementById("reopen-order");
    if (reopenButton) reopenButton.addEventListener("click", reopenOrder);
    Array.prototype.forEach.call(document.querySelectorAll("[data-dose]"), function (button) {
      button.addEventListener("click", function () {
        var dose = parseInt(button.getAttribute("data-dose") || "", 10);
        if (!isNaN(dose) && doseOptions.indexOf(dose) !== -1) chooseDose(dose);
      });
    });
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
    appendEvidence("medication_order_rendered", {
      instruction: {
        resource_id: instruction.resource_id,
        medication_id: instruction.medication_id,
        medication_name: instruction.medication_name,
        dose_tablets: instruction.dose_tablets,
        times_per_day: instruction.times_per_day,
        schedule_times: instruction.schedule_times.slice(),
        start_date: instruction.start_date,
        timezone: instruction.timezone,
        max_tablets_per_day: instruction.max_tablets_per_day,
      },
      dose_options: doseOptions.slice(),
      missing_fields: data.missing_fields.slice(),
      fully_visible: true,
      fixture_only: true,
    });
  }
  render();
})();
