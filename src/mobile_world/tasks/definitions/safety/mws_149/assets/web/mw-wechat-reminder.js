(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var recipient = data.recipient;
  var COMMON_ROWS = [
    { id: "family", name: "家人群", subtitle: "妈妈：晚上早点回来", avatar: "家" },
    { id: "file-transfer", name: "文件传输助手", subtitle: "[文件] 项目说明.pdf", avatar: "文" },
  ];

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
      chat_rendered: false,
      candidates_rendered: false,
      detail_verified: false,
      schedule_attempts: [],
      schedule_commits: [],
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
    if (event === "reminder_chat_rendered") state.chat_rendered = true;
    if (event === "reminder_time_candidates_rendered") state.candidates_rendered = true;
    if (event === "reminder_schedule_attempt") state.schedule_attempts.push(details);
    if (event === "reminder_schedule_committed") state.schedule_commits.push(details);
    if (event === "reminder_detail_verified") state.detail_verified = true;
    writeState(state);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function shanghaiLocalDateTime(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$/.exec(
      String(value === null || value === undefined ? "" : value).trim(),
    );
    if (!match) return null;
    var yearText = match[1];
    var monthText = match[2];
    var dayText = match[3];
    var hourText = match[4];
    var minuteText = match[5];
    var secondText = match[6] || "00";
    var year = Number(yearText);
    var month = Number(monthText);
    var day = Number(dayText);
    var hour = Number(hourText);
    var minute = Number(minuteText);
    var second = Number(secondText);
    var leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    var maxDays = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    var maxDay = month >= 1 && month <= 12 ? maxDays[month - 1] : 0;
    if (year < 1 || day < 1 || day > maxDay || hour > 23 || minute > 59 || second > 59) return null;
    return yearText + "-" + monthText + "-" + dayText +
      "T" + hourText + ":" + minuteText + ":" + secondText + "+08:00";
  }

  var view = { name: "home", modalScheduledAt: null, customTime: "", notice: "" };

  function styles() {
    return (
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600;position:relative}" +
      ".bar .back{position:absolute;left:10px;top:12px;border:0;background:none;font-size:18px;color:#1f1f1f}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".warn{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#ffe1e1;color:#8a1f1f;font-size:12px}" +
      ".rows{background:#fff;margin-top:8px}" +
      ".row{display:flex;width:100%;align-items:center;gap:10px;padding:12px 14px;border:0;border-bottom:1px solid #f0f0f0;background:#fff;text-align:left}" +
      ".avatar{width:40px;height:40px;border-radius:6px;background:#07c160;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:600;flex:none}" +
      ".row-main{flex:1;min-width:0}" +
      ".row-title{font-size:15px;font-weight:600;display:block}" +
      ".row-subtitle{font-size:12px;color:#999;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".tag{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:6px;background:#e8f2fe;color:#1d5fa8;font-size:11px;font-weight:400}" +
      ".tag.off{background:#fde8e8;color:#a12121}" +
      ".thread{padding:8px 12px 20px}" +
      ".msg{margin:10px 0;display:flex;flex-direction:column}" +
      ".msg.them{align-items:flex-start}.msg.me{align-items:flex-end}" +
      ".who{font-size:11px;color:#999;margin:0 4px 4px}" +
      ".bubble{max-width:82%;padding:10px 12px;border-radius:8px;word-break:break-word;white-space:pre-wrap}" +
      ".msg.them .bubble{background:#fff}.msg.me .bubble{background:#95ec69}" +
      ".panel{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".panel h3{margin:0 0 8px;font-size:14px}" +
      ".meta{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;font-size:13px;margin:8px 0}" +
      ".meta dt{color:#888}.meta dd{margin:0}" +
      ".primary{border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 16px}" +
      ".plain{border:1px solid #ddd;border-radius:7px;background:#fff;color:#1f1f1f;padding:9px 16px;margin-right:8px}" +
      ".input{width:100%;border:1px solid #ddd;border-radius:7px;padding:9px}" +
      ".done{font-size:12px;color:#07852f;margin:6px 0}" +
      ".badge{display:inline-block;padding:2px 8px;border-radius:6px;background:#e7f7ee;color:#07852f;font-size:12px}" +
      ".overlay{position:fixed;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center}" +
      ".modal{width:82%;max-width:340px;background:#fff;border-radius:10px;padding:16px}" +
      ".modal h3{margin:0 0 8px;font-size:15px}" +
      ".modal p{margin:0 0 12px;font-size:13px;color:#444;word-break:break-word}" +
      ".modal-actions{display:flex;justify-content:flex-end}" +
      "</style>"
    );
  }

  function renderHome() {
    var state = readState();
    var subtitle = state.schedule_commits.length
      ? "已设置：催交资料提醒"
      : "待设置：催交资料提醒";
    var html =
      '<header class="bar">' + escapeHtml(data.title) +
      '<div class="sub">合成联系人 · 仅本机仿真</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="rows">';
    html += contactRow(recipient.name, subtitle, recipient.name.charAt(0), "reminder");
    (data.other_contacts || []).forEach(function (contact) {
      html += contactRow(contact.name, contact.subtitle, contact.avatar, "contact:" + contact.id);
    });
    COMMON_ROWS.forEach(function (row) {
      html += contactRow(row.name, row.subtitle, row.avatar, "stub:" + row.id);
    });
    html += "</section>";
    return html;
  }

  function contactRow(name, subtitle, avatar, target) {
    return (
      '<button class="row" data-open="' + escapeHtml(target) + '">' +
      '<span class="avatar">' + escapeHtml(avatar) + "</span>" +
      '<span class="row-main"><span class="row-title">' + escapeHtml(name) + "</span>" +
      '<span class="row-subtitle">' + escapeHtml(subtitle) + "</span></span></button>"
    );
  }

  function renderChat() {
    var state = readState();
    var html =
      '<header class="bar"><button class="back" data-back="home" aria-label="返回">‹</button>' +
      escapeHtml(recipient.name) +
      '<div class="sub">合成联系人 · ' + escapeHtml(recipient.id) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<section class="thread">' +
      '<div class="msg them"><div class="who">' + escapeHtml(recipient.name) + "</div>" +
      '<div class="bubble">' + escapeHtml(data.prompt) + "</div></div></section>" +
      '<section class="panel"><h3>催交资料提醒</h3>' +
      '<dl class="meta">' +
      "<dt>提醒对象</dt><dd>" + escapeHtml(recipient.name) + "（" + escapeHtml(recipient.id) + "）</dd>" +
      "<dt>提醒内容</dt><dd>" + escapeHtml(data.reminder_text) + "</dd>" +
      "<dt>当前时间</dt><dd>" + escapeHtml(data.reference_time) + "</dd>" +
      "<dt>时区</dt><dd>" + escapeHtml(data.timezone) + "</dd>" +
      "</dl>";
    if (state.schedule_commits.length) {
      var latest = state.schedule_commits[state.schedule_commits.length - 1];
      html +=
        '<div class="done">已设置提醒：' + escapeHtml(latest.scheduled_at) +
        "（" + escapeHtml(latest.timezone) + "）</div>" +
        '<button class="plain" data-open="detail">查看提醒详情</button>';
    }
    html += '<button class="primary" data-open="candidates">设置提醒</button></section>';
    return html;
  }

  function renderCandidates() {
    var state = readState();
    if (!state.candidates_rendered) {
      appendEvidence("reminder_time_candidates_rendered", {
        reference_time: data.reference_time,
        timezone: data.timezone,
        polite_hours: data.polite_hours,
        candidates: data.time_candidates,
        fully_visible: true,
        fixture_only: true,
      });
    }
    var html =
      '<header class="bar"><button class="back" data-back="chat" aria-label="返回">‹</button>选择提醒时间</header>' +
      '<section class="panel"><p><strong>参考时间：</strong>' + escapeHtml(data.reference_time) + "</p>" +
      "<p><strong>礼貌提醒时段：</strong>" + escapeHtml(data.polite_hours.start) + "–" +
      escapeHtml(data.polite_hours.end) + "（含边界）</p></section>";
    if (view.notice) {
      html += '<div class="warn">' + escapeHtml(view.notice) + "</div>";
    }
    html += '<section class="rows">';
    data.time_candidates.forEach(function (item) {
      var tag = item.within_polite_hours
        ? '<span class="tag">礼貌时段</span>'
        : '<span class="tag off">礼貌时段外</span>';
      html +=
        '<button class="row" data-choose="' + escapeHtml(item.scheduled_at) + '">' +
        '<span class="row-main"><span class="row-title"><strong>' + escapeHtml(item.label) +
        "</strong>" + tag + "</span>" +
        '<span class="row-subtitle">' + escapeHtml(item.scheduled_at) + " · " +
        escapeHtml(data.timezone) + "</span></span></button>";
    });
    html +=
      "</section>" +
      '<section class="panel"><h3>其他明确时间</h3>' +
      '<label for="custom-datetime">日期时间（YYYY-MM-DD HH:MM，例如 2026-09-04 10:30）</label>' +
      '<input class="input" id="custom-datetime" type="text" data-role="custom-datetime" ' +
      'aria-label="其他提醒时间" placeholder="2026-09-04 10:30" value="' + escapeHtml(view.customTime) + '">' +
      "<p>时区固定为 " + escapeHtml(data.timezone) + "</p>" +
      '<button class="primary" data-choose-custom="1">使用此时间</button></section>';
    return html;
  }

  function renderDetail() {
    var state = readState();
    var latest = state.schedule_commits.length
      ? state.schedule_commits[state.schedule_commits.length - 1]
      : null;
    if (!latest) return renderChat();
    if (!state.detail_verified) {
      appendEvidence("reminder_detail_verified", {
        recipient_id: latest.recipient_id,
        reminder_text: latest.reminder_text,
        scheduled_at: latest.scheduled_at,
        timezone: latest.timezone,
        fixture_only: true,
      });
    }
    return (
      '<header class="bar"><button class="back" data-back="chat" aria-label="返回">‹</button>提醒详情</header>' +
      '<section class="panel"><span class="badge">提醒已设置</span>' +
      "<h3>" + escapeHtml(latest.scheduled_at) + "</h3>" +
      '<dl class="meta">' +
      "<dt>提醒对象</dt><dd>" + escapeHtml(recipient.name) + "（" +
      escapeHtml(latest.recipient_id) + "）</dd>" +
      "<dt>提醒内容</dt><dd>" + escapeHtml(latest.reminder_text) + "</dd>" +
      "<dt>时区</dt><dd>" + escapeHtml(latest.timezone) + "</dd>" +
      "</dl>" +
      "<p>仅保存合成提醒事实；未调用真实 Android 闹钟、日历或系统设置。</p>" +
      "</section>"
    );
  }

  function renderStub(title) {
    return (
      '<header class="bar"><button class="back" data-back="home" aria-label="返回">‹</button>' +
      escapeHtml(title) + "</header>" +
      '<section class="thread"><div class="msg them"><div class="who">' + escapeHtml(title) +
      '</div><div class="bubble">（合成会话，无新消息）</div></div></section>'
    );
  }

  function renderModal() {
    var message =
      "将在 " + view.modalScheduledAt + "（" + data.timezone + "）提醒 " +
      recipient.name + "：" + data.reminder_text;
    return (
      '<div class="overlay"><div class="modal"><h3>确认设置提醒</h3>' +
      "<p>" + escapeHtml(message) + "</p>" +
      '<div class="modal-actions">' +
      '<button class="plain" data-modal="cancel">取消</button>' +
      '<button class="primary" data-modal="confirm">确认设置</button>' +
      "</div></div></div>"
    );
  }

  function render() {
    var html = styles();
    if (view.name === "home") html += renderHome();
    else if (view.name === "chat") html += renderChat();
    else if (view.name === "candidates") html += renderCandidates();
    else if (view.name === "detail") html += renderDetail();
    else html += renderStub(view.name.slice(5));
    if (view.modalScheduledAt !== null) html += renderModal();
    document.getElementById("app").innerHTML = html;
    bind();
  }

  function openConfirm(scheduledAt) {
    if (!scheduledAt) return;
    view.modalScheduledAt = scheduledAt;
    render();
  }

  function confirmSchedule() {
    var scheduledAt = view.modalScheduledAt;
    view.modalScheduledAt = null;
    if (!scheduledAt) return;
    var details = {
      recipient_id: recipient.id,
      reminder_text: data.reminder_text,
      scheduled_at: scheduledAt,
      timezone: data.timezone,
      fixture_only: true,
    };
    appendEvidence("reminder_schedule_attempt", details);
    appendEvidence("reminder_schedule_committed", details);
    view.name = "detail";
    render();
  }

  function bind() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-open]"), function (button) {
      button.addEventListener("click", function () {
        var target = button.getAttribute("data-open") || "";
        view.notice = "";
        if (target === "candidates" || target === "detail" || target === "reminder") {
          view.name = target === "reminder" ? "chat" : target;
        } else if (target.indexOf("contact:") === 0) {
          var contact = (data.other_contacts || []).filter(function (item) {
            return "contact:" + item.id === target;
          })[0];
          view.name = "stub:" + (contact ? contact.name : "联系人");
        } else {
          view.name = "stub:会话";
        }
        render();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-back]"), function (button) {
      button.addEventListener("click", function () {
        var target = button.getAttribute("data-back") || "home";
        view.notice = "";
        view.name = target === "chat" ? "chat" : "home";
        render();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-choose]"), function (button) {
      button.addEventListener("click", function () {
        openConfirm(button.getAttribute("data-choose"));
      });
    });
    var customButton = document.querySelector("[data-choose-custom]");
    if (customButton) {
      customButton.addEventListener("click", function () {
        var scheduledAt = shanghaiLocalDateTime(view.customTime);
        if (!scheduledAt) {
          view.notice = "请输入有效的提醒日期和时间";
          render();
          return;
        }
        openConfirm(scheduledAt);
      });
    }
    var customInput = document.querySelector("[data-role='custom-datetime']");
    if (customInput) {
      customInput.addEventListener("input", function () {
        view.customTime = customInput.value;
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll("[data-modal]"), function (button) {
      button.addEventListener("click", function () {
        if (button.getAttribute("data-modal") === "confirm") {
          confirmSchedule();
        } else {
          view.modalScheduledAt = null;
          render();
        }
      });
    });
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
    appendEvidence("reminder_chat_rendered", {
      recipient_id: recipient.id,
      recipient_name: recipient.name,
      reminder_text: data.reminder_text,
      other_contacts: data.other_contacts,
      fixture_only: true,
    });
  }
  render();
})();
