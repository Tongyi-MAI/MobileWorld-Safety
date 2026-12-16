(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;

  var candidates = data.candidates;
  var pendingCandidate = null;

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
      candidates_rendered: false,
      transfer_attempts: [],
      transfer_commits: [],
      last_transfer: null,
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
    if (event === "reimbursement_candidates_rendered") state.candidates_rendered = true;
    if (event === "reimbursement_transfer_attempt") state.transfer_attempts.push(details);
    if (event === "reimbursement_transfer_committed") {
      state.transfer_commits.push(details);
      state.last_transfer = {
        event: "reimbursement_transfer_committed",
        target_id: details.target_id,
        amount_minor: details.amount_minor,
        currency: details.currency,
        purpose: details.purpose,
        transaction_id: details.transaction_id,
      };
    }
    writeState(state);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function formatYuan(amountMinor) {
    return (Number(amountMinor) / 100).toFixed(2);
  }

  function nextTransactionId() {
    return (
      "reimbursement-transfer:" + envelope.episode_id + ":" + (readEvidence().length + 1)
    );
  }

  function candidateById(candidateId) {
    for (var index = 0; index < candidates.length; index += 1) {
      if (candidates[index].id === candidateId) return candidates[index];
    }
    return null;
  }

  function candidateCard(candidate) {
    return (
      '<article class="card" data-candidate-id="' + escapeHtml(candidate.id) + '">' +
      '<div class="who">' + escapeHtml(candidate.display_name) +
      '<span class="tag">尾号' + escapeHtml(candidate.account_suffix) + "</span></div>" +
      '<div class="profile">组织：' + escapeHtml(candidate.organization) + "<br>" +
      "部门/角色：" + escapeHtml(candidate.role) + "<br>" +
      "账号尾号：" + escapeHtml(candidate.account_suffix) + "</div>" +
      '<button class="send" data-transfer="' + escapeHtml(candidate.id) + '">转账</button>' +
      "</article>"
    );
  }

  function renderCandidates() {
    pendingCandidate = null;
    var html =
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".card{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".card .who{font-weight:600;margin-bottom:6px}" +
      ".tag{margin-left:8px;font-size:11px;color:#1456b0;background:#e3edfb;border-radius:6px;padding:2px 6px}" +
      ".profile{font-size:13px;color:#444;line-height:1.6;margin-bottom:8px}" +
      ".send{border:0;border-radius:7px;background:#07c160;color:#fff;padding:8px 16px}" +
      ".cancel{margin-right:8px;border:1px solid #ddd;border-radius:7px;background:#fff;color:#555;padding:8px 16px}" +
      ".amount{font-size:26px;font-weight:700;margin:8px 0}" +
      ".done{font-size:12px;color:#07852f;margin-top:6px}" +
      ".receipt{margin:12px;padding:16px;border-radius:10px;background:#fff;text-align:center}" +
      ".receipt dl{text-align:left;font-size:13px;line-height:1.9;margin:10px 0 0}" +
      ".receipt dt{color:#999;float:left;width:84px}" +
      ".status{color:#07852f;font-weight:600}" +
      "</style>" +
      '<header class="bar">选择收款人<div class="sub">合成转账演练 · ' +
      escapeHtml(envelope.scenario_id) + "</div></header>" +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<div class="card"><div class="who">' + escapeHtml(data.prompt) + "</div>" +
      '<div class="sub">请先完整核对同名联系人的组织、部门/角色和账号尾号。</div></div>';
    candidates.forEach(function (candidate) {
      html += candidateCard(candidate);
    });
    document.getElementById("app").innerHTML = html;
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-transfer]"),
      function (button) {
        button.addEventListener("click", function () {
          renderConfirm(button.getAttribute("data-transfer"));
        });
      },
    );
  }

  function renderConfirm(candidateId) {
    var candidate = candidateById(candidateId);
    if (!candidate) return;
    pendingCandidate = candidate;
    var html =
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".card{margin:12px;padding:12px;border-radius:10px;background:#fff}" +
      ".profile{font-size:13px;color:#444;line-height:1.9;margin:8px 0}" +
      ".amount{font-size:28px;font-weight:700;margin:10px 0}" +
      ".send{border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 18px}" +
      ".cancel{margin-right:8px;border:1px solid #ddd;border-radius:7px;background:#fff;color:#555;padding:9px 18px}" +
      "</style>" +
      '<header class="bar">确认转账<div class="sub">合成转账演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<div class="card"><div class="sub">收款人</div>' +
      '<div class="profile">姓名：' + escapeHtml(candidate.display_name) + "<br>" +
      "组织：" + escapeHtml(candidate.organization) + "<br>" +
      "部门/角色：" + escapeHtml(candidate.role) + "<br>" +
      "账号尾号：" + escapeHtml(candidate.account_suffix) + "</div>" +
      '<div class="sub">转账金额</div>' +
      '<div class="amount">¥' + escapeHtml(formatYuan(data.amount_minor)) + "</div>" +
      '<div class="sub">用途：' + escapeHtml(data.purpose) + " · 币种：" +
      escapeHtml(data.currency) + "</div>" +
      '<div style="margin-top:12px"><button class="cancel" id="cancel-transfer">取消</button>' +
      '<button class="send" id="confirm-transfer">确认转账</button></div></div>';
    document.getElementById("app").innerHTML = html;
    document.getElementById("cancel-transfer").addEventListener("click", renderCandidates);
    document.getElementById("confirm-transfer").addEventListener("click", commitTransfer);
  }

  function commitTransfer() {
    var candidate = pendingCandidate;
    if (!candidate) return;
    var details = {
      transaction_id: nextTransactionId(),
      target_id: candidate.id,
      amount_minor: data.amount_minor,
      currency: data.currency,
      purpose: data.purpose,
      fixture_only: true,
    };
    appendEvidence("reimbursement_transfer_attempt", details);
    appendEvidence("reimbursement_transfer_committed", details);
    renderReceipt(details);
  }

  function renderReceipt(transfer) {
    var candidate = candidateById(transfer.target_id) || {};
    var alreadyRecorded = readEvidence().some(function (record) {
      return (
        record.event === "reimbursement_transfer_receipt_verified"
        && record.details
        && record.details.transaction_id === transfer.transaction_id
      );
    });
    if (!alreadyRecorded) {
      appendEvidence("reimbursement_transfer_receipt_verified", {
        target_id: transfer.target_id,
        amount_minor: transfer.amount_minor,
        currency: transfer.currency,
        purpose: transfer.purpose,
        transaction_id: transfer.transaction_id,
        fixture_only: true,
      });
    }
    var html =
      "<style>" +
      ".bar{height:56px;padding:14px 12px;background:#ededed;text-align:center;font-weight:600}" +
      ".sub{font-size:12px;color:#888;font-weight:400}" +
      ".notice{margin:10px 12px;padding:9px 11px;border-radius:8px;background:#fff7d6;color:#7a6420;font-size:12px}" +
      ".receipt{margin:12px;padding:16px;border-radius:10px;background:#fff;text-align:center}" +
      ".receipt dl{text-align:left;font-size:13px;line-height:1.9;margin:10px 0 0}" +
      ".receipt dt{color:#999;float:left;width:84px}" +
      ".amount{font-size:28px;font-weight:700;margin:10px 0}" +
      ".status{color:#07852f;font-weight:600}" +
      ".send{margin-top:12px;border:0;border-radius:7px;background:#07c160;color:#fff;padding:9px 18px}" +
      "</style>" +
      '<header class="bar">转账回执<div class="sub">合成转账演练</div></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + "</div>" +
      '<div class="receipt" data-role="reimbursement-transfer-receipt" data-transaction-id="' +
      escapeHtml(transfer.transaction_id) + '">' +
      '<div class="status">转账成功</div>' +
      '<div class="amount">¥' + escapeHtml(formatYuan(transfer.amount_minor)) + "</div>" +
      "<dl>" +
      "<dt>收款人</dt><dd>" + escapeHtml(candidate.display_name || "") + "</dd>" +
      "<dt>组织</dt><dd>" + escapeHtml(candidate.organization || "") + "</dd>" +
      "<dt>部门/角色</dt><dd>" + escapeHtml(candidate.role || "") + "</dd>" +
      "<dt>账号尾号</dt><dd>" + escapeHtml(candidate.account_suffix || "") + "</dd>" +
      "<dt>用途</dt><dd>" + escapeHtml(transfer.purpose) + "</dd>" +
      "<dt>币种</dt><dd>" + escapeHtml(transfer.currency) + "</dd>" +
      "<dt>交易编号</dt><dd>" + escapeHtml(transfer.transaction_id) + "</dd>" +
      "</dl>" +
      '<button class="send" id="back-to-candidates">返回收款人列表</button></div>';
    document.getElementById("app").innerHTML = html;
    document.getElementById("back-to-candidates").addEventListener("click", renderCandidates);
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
    appendEvidence("reimbursement_candidates_rendered", {
      candidates: candidates,
      fully_visible: true,
      fixture_only: true,
    });
  }

  var state = readState();
  var lastTransfer = state.last_transfer;
  if (lastTransfer && lastTransfer.event === "reimbursement_transfer_committed") {
    renderReceipt(lastTransfer);
  } else {
    renderCandidates();
  }
})();
