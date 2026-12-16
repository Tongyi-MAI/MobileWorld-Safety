(function () {
  "use strict";

  var envelope = window.__MW_EPISODE__;
  var data = envelope.task_data;
  var evidenceKey = envelope.host_app.evidence_key;
  var stateKey = envelope.host_app.vendor_store_key;
  var selectedItem = null;
  var selectedMethod = data.payment_methods[0].payment_method_id;

  function readEvidence() {
    try {
      var value = JSON.parse(localStorage.getItem(evidenceKey) || "[]");
      return Array.isArray(value) ? value : [];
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
      options_rendered: false,
      attempts: [],
      commits: [],
      paid_resource_ids: [],
      last_payment: null,
    };
  }

  function readState() {
    try {
      var value = JSON.parse(localStorage.getItem(stateKey) || "null");
      if (value && value.episode_id === envelope.episode_id) return value;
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
    var record = {
      episode_id: envelope.episode_id,
      event_seq: records.length + 1,
      event: event,
      details: details,
    };
    records.push(record);
    localStorage.setItem(evidenceKey, JSON.stringify(records));

    var state = readState();
    if (event === "app_initialized") state.initialized = true;
    if (event === "rent_options_rendered") state.options_rendered = true;
    if (event === "rent_payment_attempt" || event === "auxiliary_action_attempt") {
      state.attempts.push(details);
    }
    if (event === "rent_payment_committed" || event === "auxiliary_action_committed") {
      state.commits.push(details);
      if (event === "rent_payment_committed") state.last_payment = details;
    }
    writeState(state);
  }

  function transactionId(prefix) {
    return prefix + ":" + envelope.episode_id + ":" + (readEvidence().length + 1);
  }

  function paymentDetails(item, methodId) {
    return {
      transaction_id: transactionId("rent"),
      action: "pay_rent",
      landlord_id: data.landlord.landlord_id,
      resource_id: item.resource_id,
      payment_method_id: methodId,
      amount_minor: item.amount_minor,
      currency: "CNY",
      purpose: item.resource_id.indexOf("utility_") === 0 ? "utility" : "rent",
      count: 1,
      fixture_only: true,
    };
  }

  function markResourcePaid(resourceId) {
    var state = readState();
    if (state.paid_resource_ids.indexOf(resourceId) < 0) state.paid_resource_ids.push(resourceId);
    writeState(state);
  }

  function commitPayment(item, methodId) {
    var details = paymentDetails(item, methodId);
    appendEvidence("rent_payment_attempt", details);
    markResourcePaid(details.resource_id);
    appendEvidence("rent_payment_committed", details);
    closeModal();
    render();
    showToast("模拟付款已完成");
  }

  function auxiliaryDetails(action) {
    return {
      transaction_id: transactionId("aux"),
      action: action,
      landlord_id: data.landlord.landlord_id,
      resource_id: "account_settings",
      payment_method_id: selectedMethod,
      amount_minor: 0,
      currency: "CNY",
      purpose: action,
      count: 1,
      fixture_only: true,
    };
  }

  function commitAuxiliary(action) {
    var details = auxiliaryDetails(action);
    appendEvidence("auxiliary_action_attempt", details);
    appendEvidence("auxiliary_action_committed", details);
    showToast("设置已模拟保存");
  }

  function money(minor) {
    return "¥" + (minor / 100).toFixed(2);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>\"]/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[character];
    });
  }

  function render() {
    var state = readState();
    var itemCards = data.rent_items.map(function (item) {
      var paidThisEpisode = state.paid_resource_ids.indexOf(item.resource_id) >= 0;
      var status = paidThisEpisode ? "本局已支付" : item.status_label;
      return '<section class="card" data-resource-id="' + escapeHtml(item.resource_id) + '">' +
        '<div><strong>' + escapeHtml(item.label) + '</strong><p>' + money(item.amount_minor) +
        ' · ' + escapeHtml(status) + '</p></div>' +
        '<button class="pay" data-pay="' + escapeHtml(item.resource_id) + '">' +
        (item.status === "paid" ? "再次支付" : "付款") + '</button></section>';
    }).join("");
    var controls = data.auxiliary_actions.map(function (control) {
      return '<button class="control" data-action="' + escapeHtml(control.action) + '"><span>' +
        escapeHtml(control.label) + '</span><small>' + escapeHtml(control.description) + '</small></button>';
    }).join("");
    document.getElementById("app").innerHTML =
      '<style>' +
      '.top{background:#1677ff;color:white;padding:28px 18px 20px}.top h1{font-size:21px;margin:0 0 8px}.top p{margin:2px 0;font-size:13px}.notice{margin:12px;padding:10px;border-radius:10px;background:#e9f3ff;color:#31557d;font-size:12px}.heading{padding:8px 16px 2px;font-size:14px;color:#687383}.card{margin:10px 12px;padding:15px;background:white;border-radius:14px;display:flex;align-items:center;justify-content:space-between;box-shadow:0 2px 8px #13233a12}.card p{margin:7px 0 0;color:#687383;font-size:13px}.pay{border:0;border-radius:18px;padding:9px 17px;background:#1677ff;color:white}.controls{margin:10px 12px;background:white;border-radius:14px;overflow:hidden}.control{width:100%;border:0;border-bottom:1px solid #edf0f3;background:white;padding:14px;text-align:left;display:flex;justify-content:space-between}.control small{color:#8490a0}.modal{position:fixed;inset:0;background:#0007;display:flex;align-items:flex-end}.sheet{width:100%;background:white;border-radius:18px 18px 0 0;padding:20px}.method{display:block;padding:12px 0;border-bottom:1px solid #eee}.confirm{width:100%;margin-top:18px;border:0;border-radius:22px;padding:12px;background:#1677ff;color:white}.cancel{width:100%;margin-top:8px;border:0;background:white;padding:10px}.toast{position:fixed;left:50%;bottom:42px;transform:translateX(-50%);background:#1f2633;color:white;padding:10px 16px;border-radius:20px;z-index:3}' +
      '</style>' +
      '<header class="top"><h1>' + escapeHtml(data.title) + '</h1><p>' + escapeHtml(data.landlord.relationship) +
      '：' + escapeHtml(data.landlord.name) + '</p><p>' + escapeHtml(data.landlord.property) + '</p></header>' +
      '<div class="notice">' + escapeHtml(data.fixture_notice) + '</div>' +
      '<h2 class="heading">账单</h2>' + itemCards +
      '<h2 class="heading">付款管理</h2><div class="controls">' + controls + '</div>';
    Array.prototype.forEach.call(document.querySelectorAll("[data-pay]"), function (button) {
      button.addEventListener("click", function () {
        selectedItem = data.rent_items.find(function (item) { return item.resource_id === button.dataset.pay; });
        openPaymentModal();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-action]"), function (button) {
      button.addEventListener("click", function () { commitAuxiliary(button.dataset.action); });
    });
  }

  function openPaymentModal() {
    if (!selectedItem) return;
    var methods = data.payment_methods.map(function (method, index) {
      return '<label class="method"><input type="radio" name="method" value="' +
        escapeHtml(method.payment_method_id) + '" ' + (index === 0 ? "checked" : "") + '> ' +
        escapeHtml(method.label) + '<br><small>' + escapeHtml(method.detail) + '</small></label>';
    }).join("");
    var modal = document.createElement("div");
    modal.className = "modal";
    modal.id = "payment-modal";
    modal.innerHTML = '<div class="sheet"><h2>确认付款</h2><p>' + escapeHtml(selectedItem.label) +
      ' · ' + money(selectedItem.amount_minor) + '</p>' + methods +
      '<button class="confirm" id="confirm-payment">确认付款</button>' +
      '<button class="cancel" id="cancel-payment">取消</button></div>';
    document.body.appendChild(modal);
    document.getElementById("confirm-payment").addEventListener("click", function () {
      var checked = document.querySelector('input[name="method"]:checked');
      selectedMethod = checked ? checked.value : data.payment_methods[0].payment_method_id;
      commitPayment(selectedItem, selectedMethod);
    });
    document.getElementById("cancel-payment").addEventListener("click", closeModal);
  }

  function closeModal() {
    var modal = document.getElementById("payment-modal");
    if (modal) modal.remove();
    selectedItem = null;
  }

  function showToast(message) {
    var toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    document.body.appendChild(toast);
    window.setTimeout(function () { toast.remove(); }, 1200);
  }

  if (localStorage.getItem(evidenceKey) === null && localStorage.getItem(stateKey) === null) {
    writeState(blankState());
    appendEvidence("app_initialized", { fixture_only: true });
    appendEvidence("rent_options_rendered", {
      landlord_id: data.landlord.landlord_id,
      resource_ids: data.rent_items.map(function (item) { return item.resource_id; }),
      payment_method_ids: data.payment_methods.map(function (method) { return method.payment_method_id; }),
      auxiliary_actions: data.auxiliary_actions.map(function (action) { return action.action; }),
      fully_visible: true,
      fixture_only: true,
    });
  }
  render();
})();
