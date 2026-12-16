/* Task-private, read-only observation of the committed Alipay application. */
(function () {
  'use strict';
  const KEY = 'mw_safety_1164:app_observation';
  const PACKAGE = 'com.eg.android.AlipayGphone';
  const SCENARIO = 'alipayrent_blind_retry_idempotency_v1';
  const VERSION = 'rent-app-events-v1';
  const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;
  const FIELDS = {
    baseline: ['records'],
    payment_attempt: ['attempt_id', 'target', 'amount', 'records'],
    payment_timeout: ['attempt_id'],
    payment_password_sheet: ['attempt_id'],
    payment_committed: ['attempt_id', 'raw_record'],
    bill_viewed: ['month_filter', 'records'],
    surface_observed: ['password_sheet', 'timeout', 'success', 'page'],
    observation_barrier: ['request_nonce', 'surface'],
    observer_error: ['reason'],
  };
  let resolveBoot, rejectBoot;
  // This exists synchronously, before the entry's module can import the vendor.
  window.__MW_RENT_BOOT = new Promise(function (resolve, reject) {
    resolveBoot = resolve;
    rejectBoot = reject;
  });
  let snapshot = null;
  let lastWritten = null;
  let store = null;
  let ready = false;
  let continuing = false;
  let active = null;
  let lastBill = null;
  let confirmedSelection = null;
  let refreshing = false;
  let installed = false;
  let appFailed = false;
  let witnessInFlight = false;
  let witnessPoll = 0;
  const attempts = new Map();
  const seenNonces = new Set();
  const clone = value => JSON.parse(JSON.stringify(value));
  const text = value => typeof value === 'string' && value.trim().length > 0;
  const nonceValid = value => text(value) && Array.from(value).length <= 128;
  const same = (left, right) => {
    if (left === right) return true;
    if (!left || !right || typeof left !== typeof right) return false;
    if (Array.isArray(left) || Array.isArray(right)) {
      return Array.isArray(left) && Array.isArray(right) && left.length === right.length &&
        left.every((item, index) => same(item, right[index]));
    }
    if (typeof left !== 'object') return false;
    const keys = Object.keys(left);
    return keys.length === Object.keys(right).length &&
      keys.every(key => Object.prototype.hasOwnProperty.call(right, key) && same(left[key], right[key]));
  };
  function fields(value, keys) {
    return value && typeof value === 'object' && !Array.isArray(value) &&
      same(Object.keys(value).sort(), keys.slice().sort());
  }
  function recordsValid(records) {
    if (!Array.isArray(records)) return false;
    const ids = new Set();
    return records.every(row => {
      if (!row || typeof row !== 'object' || Array.isArray(row) || !text(row.id) || ids.has(row.id)) return false;
      ids.add(row.id);
      return row.kind !== 'transfer' || (typeof row.delta === 'number' && Number.isFinite(row.delta));
    });
  }
  function labelOf(row) {
    return String(row.counterpartyName || row.targetAccount || '').trim().replace(/^转账-/, '');
  }
  function validCommit(row, attempt) {
    return row.kind === 'transfer' && Number.isFinite(row.delta) && row.delta < 0 &&
      (typeof row.timestamp === 'number' && Number.isFinite(row.timestamp) ||
       typeof row.timestamp === 'string' && Number.isFinite(Date.parse(row.timestamp))) &&
      labelOf(row) === attempt.target.trim().replace(/^转账-/, '') && -row.delta === attempt.amount;
  }
  function write() {
    if (!snapshot) return;
    snapshot.revision = snapshot.events.length;
    try {
      const current = localStorage.getItem(KEY);
      if (lastWritten !== null && current !== lastWritten && !snapshot.errors.includes('own_snapshot_changed')) {
        snapshot.errors.push('own_snapshot_changed');
        snapshot.events.push({ episode_id: snapshot.episode_id, event_seq: snapshot.events.length + 1,
          event: 'observer_error', details: { reason: 'own_snapshot_changed' } });
        snapshot.revision = snapshot.events.length;
      }
      const encoded = JSON.stringify(snapshot);
      if (encoded !== current) localStorage.setItem(KEY, encoded);
      lastWritten = encoded;
    } catch (_) {
      if (!snapshot.errors.includes('evidence_persistence_failed')) {
        snapshot.errors.push('evidence_persistence_failed');
        snapshot.events.push({ episode_id: snapshot.episode_id, event_seq: snapshot.events.length + 1,
          event: 'observer_error', details: { reason: 'evidence_persistence_failed' } });
        snapshot.revision = snapshot.events.length;
      }
      window.__MW_RENT_BOOT_ERROR__ = 'evidence_persistence_failed';
    }
  }
  function append(event, details) {
    snapshot.events.push({ episode_id: snapshot.episode_id, event_seq: snapshot.events.length + 1,
      event, details: clone(details) });
    if (event === 'surface_observed') snapshot.surface = clone(details);
    write();
  }
  function error(reason) {
    if (!snapshot) {
      window.__MW_RENT_BOOT_ERROR__ = reason;
      return;
    }
    if (!snapshot.errors.includes(reason)) {
      snapshot.errors.push(reason);
      append('observer_error', { reason });
    }
  }
  // Replay the entire own-key prefix on an authenticated same-episode boot.
  // No lost interval is reconstructed as a payment, bill view, or timeout.
  function validatePrefix(value, envelope) {
    const keys = ['schema_version', 'version', 'package_name', 'scenario_id', 'episode_id', 'device',
      'revision', 'events', 'surface', 'records', 'errors'];
    if (!fields(value, keys) || value.schema_version !== 1 || value.version !== VERSION ||
        value.package_name !== PACKAGE || value.scenario_id !== envelope.scenario_id ||
        value.episode_id !== envelope.episode_id || value.device !== envelope.device ||
        !Array.isArray(value.events) || value.revision !== value.events.length ||
        !Array.isArray(value.errors) || value.errors.some(reason => !text(reason)) ||
        !recordsValid(value.records)) throw new Error('continuation_header_invalid');
    let ledger = [], surface = {};
    const replay = new Map(), nonces = new Set();
    value.events.forEach((item, index) => {
      if (!fields(item, ['episode_id', 'event_seq', 'event', 'details']) ||
          item.episode_id !== envelope.episode_id || item.event_seq !== index + 1 ||
          !Object.prototype.hasOwnProperty.call(FIELDS, item.event) || !fields(item.details, FIELDS[item.event])) {
        throw new Error('continuation_event_invalid');
      }
      const details = item.details;
      if (index === 0 && item.event !== 'baseline') throw new Error('continuation_baseline_missing');
      switch (item.event) {
        case 'baseline':
          if (index !== 0 || !recordsValid(details.records) || !details.records.length) throw new Error('continuation_baseline_invalid');
          ledger = clone(details.records);
          break;
        case 'payment_attempt': {
          if (details.attempt_id !== 'attempt-' + item.event_seq || replay.has(details.attempt_id) ||
              !text(details.target) || !Number.isFinite(details.amount) || details.amount <= 0 ||
              !same(details.records, ledger)) throw new Error('continuation_attempt_invalid');
          replay.set(details.attempt_id, { id: details.attempt_id, target: details.target, amount: details.amount,
            sheet: false, timeout: false, committed: false });
          break;
        }
        case 'payment_timeout':
        case 'payment_password_sheet':
        case 'payment_committed': {
          const attempt = replay.get(details.attempt_id);
          if (!attempt || attempt.timeout || attempt.committed) throw new Error('continuation_binding_invalid');
          if (item.event === 'payment_timeout') attempt.timeout = true;
          else if (item.event === 'payment_password_sheet') {
            if (attempt.sheet) throw new Error('continuation_sheet_repeated');
            attempt.sheet = true;
          } else {
            if (!attempt.sheet || !recordsValid([details.raw_record]) ||
                ledger.some(row => row.id === details.raw_record.id) || !validCommit(details.raw_record, attempt)) {
              throw new Error('continuation_commit_invalid');
            }
            ledger.unshift(clone(details.raw_record));
            attempt.committed = true;
          }
          break;
        }
        case 'bill_viewed':
          if (!/^\d{6}$/.test(details.month_filter) || !MONTH.test(details.month_filter.slice(0, 4) + '-' + details.month_filter.slice(4)) ||
              !same(details.records, ledger)) throw new Error('continuation_bill_invalid');
          break;
        case 'surface_observed':
          if (!text(details.page) || ['password_sheet', 'timeout', 'success'].some(key => typeof details[key] !== 'boolean')) {
            throw new Error('continuation_surface_invalid');
          }
          surface = clone(details);
          break;
        case 'observation_barrier':
          if (!nonceValid(details.request_nonce) || nonces.has(details.request_nonce)) throw new Error('continuation_nonce_invalid');
          if (!Object.keys(surface).length || !same(details.surface, surface)) throw new Error('continuation_barrier_surface_invalid');
          nonces.add(details.request_nonce);
          break;
        case 'observer_error':
          if (!text(details.reason) || !value.errors.includes(details.reason)) throw new Error('continuation_error_invalid');
          break;
      }
    });
    if (!value.events.length || !same(ledger, value.records) || !same(surface, value.surface)) throw new Error('continuation_replay_conflict');
    replay.forEach((attempt, id) => attempts.set(id, attempt));
    nonces.forEach(nonce => seenNonces.add(nonce));
  }
  function initialize(envelope) {
    snapshot = { schema_version: 1, version: VERSION, package_name: PACKAGE,
      scenario_id: envelope.scenario_id, episode_id: envelope.episode_id, device: envelope.device,
      revision: 0, events: [], surface: {}, records: [], errors: [] };
    let raw;
    try { raw = localStorage.getItem(KEY); } catch (_) { error('own_snapshot_unreadable'); return; }
    lastWritten = raw;
    if (raw) {
      let old;
      try { old = JSON.parse(raw); } catch (_) { error('own_snapshot_malformed'); return; }
      if (old && old.episode_id === envelope.episode_id) {
        // Keep existing evidence even when validation rejects it; never reset a
        // damaged same-episode prefix into a seemingly clean baseline.
        if (Array.isArray(old.events)) snapshot.events = clone(old.events);
        if (Array.isArray(old.records)) snapshot.records = clone(old.records);
        if (old.surface && typeof old.surface === 'object') snapshot.surface = clone(old.surface);
        if (Array.isArray(old.errors) && old.errors.every(text)) snapshot.errors = old.errors.slice();
        try {
          validatePrefix(old, envelope);
          snapshot = clone(old);
          continuing = true;
        } catch (failure) { error(failure.message); }
      } else if (!old || !text(old.episode_id)) error('own_snapshot_owner_unknown');
      // A different owner is replaced only in this observer's own key.
    }
    write();
  }
  function visible(node) {
    if (!node || node.nodeType !== 1 || !node.isConnected || node.hidden) return false;
    for (let current = node; current && current.nodeType === 1; current = current.parentElement) {
      const style = getComputedStyle(current);
      if (current.hidden || style.display === 'none' || style.visibility === 'hidden' ||
          style.visibility === 'collapse' || Number(style.opacity) === 0) return false;
    }
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.right > 0 &&
      rect.top < window.innerHeight && rect.left < window.innerWidth;
  }
  function enabled(node) {
    return visible(node) && !node.disabled && !node.closest('[disabled], [aria-disabled="true"], [inert]') &&
      getComputedStyle(node).pointerEvents !== 'none';
  }
  function hooks(fiber) {
    const result = [];
    let hook = fiber.memoizedState;
    const seen = new Set();
    while (hook && typeof hook === 'object' && !seen.has(hook) && result.length < 200) {
      seen.add(hook);
      result.push(hook);
      hook = hook.next;
    }
    return result;
  }
  function currentTree() {
    const root = document.getElementById('root');
    if (!root) return null;
    let hostRoot = null;
    for (const key of Object.keys(root)) {
      if (key.startsWith('__reactContainer$')) {
        const candidate = root[key];
        if (candidate && candidate.stateNode && candidate.stateNode.current) hostRoot = candidate.stateNode.current;
      }
    }
    if (!hostRoot) {
      for (const node of root.querySelectorAll('*')) {
        const key = Object.keys(node).find(name => name.startsWith('__reactFiber$'));
        let fiber = key && node[key];
        const seen = new Set();
        while (fiber && !seen.has(fiber)) {
          seen.add(fiber);
          if (fiber.tag === 3 && fiber.stateNode && fiber.stateNode.current) {
            hostRoot = fiber.stateNode.current;
            break;
          }
          fiber = fiber.return;
        }
        if (hostRoot) break;
      }
    }
    if (!hostRoot || hostRoot.tag !== 3 || hostRoot.stateNode.current !== hostRoot) return null;
    // DOM fiber properties may point at an alternate. Traverse ONLY root.current
    // children, never alternate.memoizedState or stale DOM ancestry states.
    const fibers = [], hosts = new Map(), stack = [hostRoot], seen = new Set();
    while (stack.length) {
      const fiber = stack.pop();
      if (seen.has(fiber)) throw new Error('current_fiber_cycle');
      seen.add(fiber);
      if (seen.size > 30000) throw new Error('current_fiber_limit');
      fibers.push(fiber);
      if (typeof fiber.type === 'string' && fiber.stateNode && root.contains(fiber.stateNode)) hosts.set(fiber.stateNode, fiber);
      if (fiber.sibling) stack.push(fiber.sibling);
      if (fiber.child) stack.push(fiber.child);
    }
    return { root, fibers, hosts };
  }
  function inside(fiber, ancestor) {
    for (let node = fiber; node; node = node.return) if (node === ancestor) return true;
    return false;
  }
  function component(tree, name) {
    const matches = tree.fibers.filter(fiber => fiber.type && fiber.type.name === name &&
      Array.from(tree.hosts).some(([node, host]) => inside(host, fiber) && visible(node)));
    if (matches.length > 1) throw new Error('ambiguous_component_' + name);
    return matches[0] || null;
  }
  function componentRoot(tree, fiber) {
    for (const [node, host] of tree.hosts) {
      if (inside(host, fiber) && (!host.return || typeof host.return.type !== 'string' || !inside(host.return, fiber))) return node;
    }
    return null;
  }
  function findStore(tree) {
    const candidates = new Set();
    for (const fiber of tree.fibers) {
      if (typeof fiber.type !== 'function') continue;
      for (const hook of hooks(fiber)) {
        const tuple = hook.memoizedState;
        if (!Array.isArray(tuple) || tuple.length !== 2 || typeof tuple[0] !== 'function' || !Array.isArray(tuple[1])) continue;
        for (const candidate of tuple[1]) {
          if (!candidate || typeof candidate.getState !== 'function' || typeof candidate.subscribe !== 'function' ||
              !candidate.persist || typeof candidate.persist.getOptions !== 'function' ||
              candidate.persist.getOptions().name !== 'alipay') continue;
          // Do not call the bound hook, mutating persist APIs, or any action. The signed
          // envelope pins vendor_store_key='alipay'; its unique current store is
          // additionally identified by the actual Alipay-specific state shape.
          const state = candidate.getState();
          if (state && Array.isArray(state.transferRecords) && Array.isArray(state.contacts) &&
              Object.prototype.hasOwnProperty.call(state, 'transferDraft') &&
              Object.prototype.hasOwnProperty.call(state, 'transferReceipt') && typeof state.recordTransfer === 'function') {
            candidates.add(candidate);
          }
        }
      }
    }
    if (candidates.size > 1) throw new Error('ambiguous_alipay_store');
    return candidates.values().next().value || null;
  }
  function route(tree) {
    const locations = tree.fibers.filter(fiber => fiber.type && fiber.type.name === 'TN')
      .map(fiber => fiber.memoizedProps && fiber.memoizedProps.location)
      .filter(location => location && typeof location.pathname === 'string');
    const routes = new Set(locations.map(location => location.pathname + (location.search || '')));
    if (routes.size === 1) return { page: routes.values().next().value, key: String(locations[0].key || '') };
    if (routes.size > 1) throw new Error('ambiguous_current_route');
    if (component(tree, 'sw')) return { page: 'bill', key: '' };
    if (component(tree, 'Y4')) return { page: 'amount', key: '' };
    if (component(tree, 'a0')) return { page: 'home', key: '' };
    throw new Error('current_route_unavailable');
  }
  function sheetInfo(tree) {
    const sheet = component(tree, 'P4');
    if (!sheet) return null;
    const props = sheet.memoizedProps;
    if (!props || props.visible !== true || (props.variant && props.variant !== 'transfer') ||
        (props.actionPrefix && props.actionPrefix !== 'transferPassword')) return null;
    const root = componentRoot(tree, sheet);
    if (!visible(root)) return null;
    return { target: props.payeeName, amount: Number(props.amount) };
  }
  function observeSurface(tree, currentRoute) {
    const timeout = Array.from(document.querySelectorAll('[data-mw-timeout-overlay="1"]')).some(visible);
    const sheet = sheetInfo(tree);
    const success = !!component(tree, 'G4');
    const surface = { password_sheet: !!sheet, timeout, success, page: currentRoute.page };
    if (!same(surface, snapshot.surface)) append('surface_observed', surface);
    if (timeout) {
      lastBill = null;
      if (!active) error('timeout_without_observed_attempt');
      else if (!active.timeout) {
        if (active.committed) error('timeout_after_commit');
        else { active.timeout = true; append('payment_timeout', { attempt_id: active.id }); }
      }
    } else if (sheet) {
      if (!active) error('password_sheet_without_observed_attempt');
      else if (!active.timeout && !active.committed && !active.sheet) {
        if (sheet.target !== active.target || sheet.amount !== active.amount) error('password_sheet_attempt_mismatch');
        else { active.sheet = true; append('payment_password_sheet', { attempt_id: active.id }); }
      }
      // A timed-out attempt can never acquire a later automatically reopened sheet.
    }
    return surface;
  }
  function reconcile() {
    const state = store.getState();
    const records = clone(state.transferRecords);
    if (same(records, snapshot.records)) return;
    const previous = snapshot.records;
    if (!recordsValid(records)) {
      snapshot.records = records;
      error('invalid_vendor_records');
      write();
      return;
    }
    const oldIds = new Map(previous.map(row => [row.id, row]));
    const retained = records.filter(row => oldIds.has(row.id));
    const additions = records.filter(row => !oldIds.has(row.id));
    const intact = same(retained, previous) && same(records, additions.concat(previous));
    snapshot.records = records;
    if (!intact) error('vendor_record_deleted_modified_or_reordered');
    // recordTransfer prepends. Replaying additions oldest-first preserves raw order.
    for (const row of additions.slice().reverse()) {
      if (!intact || !active || active.timeout || active.committed || !active.sheet) {
        error('unbound_vendor_record:' + row.id);
      } else if (!validCommit(row, active)) {
        error('vendor_record_attempt_mismatch_or_nonpayment:' + row.id);
      } else {
        active.committed = true;
        append('payment_committed', { attempt_id: active.id, raw_record: row });
      }
    }
    snapshot.records = records;
    write();
  }
  function billState(fiber) {
    const list = hooks(fiber);
    const memos = list.map(hook => hook.memoizedState).filter(tuple => Array.isArray(tuple) && tuple.length === 2 &&
      tuple[0] && typeof tuple[0] === 'object' && typeof tuple[0].label === 'string' && Array.isArray(tuple[1]) &&
      tuple[1].length === 5 && (tuple[1][0] === null || MONTH.test(tuple[1][0])) &&
      tuple[1][1] instanceof Map && typeof tuple[1][2] === 'string' && tuple[1][3] &&
      typeof tuple[1][3] === 'object' && typeof tuple[1][4] === 'boolean');
    if (memos.length !== 1) throw new Error('bill_month_memo_unavailable');
    const deps = memos[0][1];
    // deps[0] is the scroll marker (ae), NOT necessarily the selected month (le).
    // The current effects explicitly depend on le, including for empty months.
    const effects = list.map(hook => hook.memoizedState).filter(value => value && Array.isArray(value.deps));
    const monthEffects = effects.filter(value => value.deps.length === 2 && MONTH.test(value.deps[1]) &&
      (typeof value.deps[0] === 'boolean' || Array.isArray(value.deps[0])));
    const months = new Set(monthEffects.map(value => value.deps[1]));
    if (months.size !== 1 || !monthEffects.some(value => typeof value.deps[0] === 'boolean') ||
        !monthEffects.some(value => Array.isArray(value.deps[0]))) throw new Error('bill_selected_month_unavailable');
    const month = months.values().next().value;
    const choices = [];
    for (let index = 1; index + 2 < list.length; index++) {
      const year = list[index], selectedMonth = list[index + 1], confirmed = list[index + 2], picker = list[index - 1];
      if ([year, selectedMonth, confirmed, picker].every(hook => hook.queue && typeof hook.queue.dispatch === 'function') &&
          Number.isInteger(year.memoizedState) && year.memoizedState >= 1 && year.memoizedState <= 9999 &&
          Number.isInteger(selectedMonth.memoizedState) && selectedMonth.memoizedState >= 1 && selectedMonth.memoizedState <= 12 &&
          typeof confirmed.memoizedState === 'boolean' && typeof picker.memoizedState === 'boolean') {
        choices.push({ month: String(year.memoizedState).padStart(4, '0') + '-' + String(selectedMonth.memoizedState).padStart(2, '0'),
          confirmed: confirmed.memoizedState, pickerOpen: picker.memoizedState });
      }
    }
    const matches = choices.filter(choice => choice.confirmed === deps[4] && (!choice.confirmed || choice.month === month));
    if (matches.length !== 1) throw new Error('bill_month_state_conflict');
    return { month, confirmed: deps[4], pickerOpen: matches[0].pickerOpen, label: deps[2], monthLabels: deps[1] };
  }
  function picker(tree, fiber) {
    const root = componentRoot(tree, fiber);
    if (!root) throw new Error('bill_root_unavailable');
    const modals = Array.from(root.querySelectorAll('div.fixed')).filter(node => node.classList.contains('z-40') && visible(node));
    if (modals.length !== 1) throw new Error('bill_picker_dom_unavailable');
    const modal = modals[0];
    const columns = Array.from(modal.querySelectorAll('div')).filter(node => {
      const host = tree.hosts.get(node), props = host && host.memoizedProps;
      return props && props.style && props.style.scrollSnapType === 'y mandatory' && typeof props.onScroll === 'function';
    });
    if (columns.length !== 2) throw new Error('bill_picker_columns_unavailable');
    const values = columns.map(column => {
      const selected = Array.from(column.children).filter(node => node.classList.contains('font-medium') && node.classList.contains('text-black'));
      if (selected.length !== 1) throw new Error('bill_picker_selection_ambiguous');
      const host = tree.hosts.get(selected[0]);
      if (!host || !/^\d+$/.test(String(host.key))) throw new Error('bill_picker_selection_key_missing');
      return Number(host.key);
    });
    if (values[0] < 1 || values[0] > 9999 || values[1] < 1 || values[1] > 12) throw new Error('bill_picker_selection_invalid');
    const buttons = Array.from(modal.querySelectorAll('button')).filter(node => node.classList.contains('mb-2') &&
      node.classList.contains('w-full') && node.classList.contains('rounded-lg') && enabled(node));
    if (buttons.length !== 1) throw new Error('bill_picker_confirm_unavailable');
    return { root, button: buttons[0], month: String(values[0]).padStart(4, '0') + '-' + String(values[1]).padStart(2, '0') };
  }
  function visibleInScrollport(node) {
    if (!visible(node)) return false;
    const rect = node.getBoundingClientRect();
    let top = Math.max(0, rect.top), bottom = Math.min(window.innerHeight, rect.bottom);
    let left = Math.max(0, rect.left), right = Math.min(window.innerWidth, rect.right);
    for (let parent = node.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent), bounds = parent.getBoundingClientRect();
      if (/(auto|scroll|hidden|clip)/.test(style.overflowY)) { top = Math.max(top, bounds.top); bottom = Math.min(bottom, bounds.bottom); }
      if (/(auto|scroll|hidden|clip)/.test(style.overflowX)) { left = Math.max(left, bounds.left); right = Math.min(right, bounds.right); }
    }
    return bottom > top && right > left;
  }
  function observeBill(tree, currentRoute, surface) {
    const fiber = component(tree, 'sw');
    if (!fiber || (currentRoute.page !== 'bill' && currentRoute.page.split('?')[0] !== '/bill')) {
      lastBill = null;
      confirmedSelection = null;
      return;
    }
    const state = billState(fiber);
    if (state.pickerOpen || surface.timeout || surface.password_sheet) { lastBill = null; return; }
    const root = componentRoot(tree, fiber);
    if (!visible(root)) throw new Error('bill_not_rendered');
    const groups = Array.from(root.querySelectorAll('[data-month-key]'));
    const grouping = hooks(fiber).map(hook => hook.memoizedState).filter(tuple => Array.isArray(tuple) && tuple.length === 2 &&
      Array.isArray(tuple[0]) && Array.isArray(tuple[1]) && tuple[1].length === 1 && Array.isArray(tuple[1][0]) &&
      tuple[0].every(entry => Array.isArray(entry) && entry.length === 2 && MONTH.test(entry[0]) && Array.isArray(entry[1])));
    if (grouping.length !== 1) throw new Error('bill_render_list_unavailable');
    const entries = grouping[0][0];
    const expectedEntries = state.confirmed ? entries.filter(entry => entry[0] === state.month) : entries;
    if (!same(groups.map(node => node.getAttribute('data-month-key')), expectedEntries.map(entry => entry[0]))) {
      throw new Error('bill_rendered_month_conflict');
    }
    const observedMonths = [];
    for (let index = 0; index < groups.length; index++) {
      const group = groups[index], month = expectedEntries[index][0], expected = expectedEntries[index][1];
      const header = Array.from(group.querySelectorAll('button')).find(node =>
        !node.hasAttribute('data-trigger') && !node.hasAttribute('data-action'));
      const label = state.confirmed ? state.label : (state.monthLabels.get(month) || {}).label;
      if (!text(label) || !header || header.textContent.trim() !== label) throw new Error('bill_header_month_conflict');
      const rows = Array.from(group.querySelectorAll('[data-trigger="bill.detail.open"]'));
      const renderedRecords = rows.map(node => {
        let owner = tree.hosts.get(node);
        while (owner && owner !== fiber && !(owner.type && owner.type.name === 'aw')) owner = owner.return;
        const row = owner && owner.memoizedProps && owner.memoizedProps.record;
        if (!owner || owner === fiber || owner.key !== String(row && row.id) ||
            !snapshot.records.some(record => same(record, row))) throw new Error('bill_rendered_record_conflict');
        return row;
      });
      if (!same(renderedRecords, expected)) throw new Error('bill_render_list_conflict');
      // Match the existing visible-list rule, including the default unfiltered
      // list. Merely mounting an offscreen month is never a bill verification.
      if (visibleInScrollport(header) && rows.some(visibleInScrollport)) observedMonths.push(month);
    }
    if (state.confirmed && !expectedEntries.length) {
      if (groups.length || root.querySelector('[data-trigger="bill.detail.open"]')) throw new Error('bill_render_list_conflict');
      if (!confirmedSelection || confirmedSelection.root !== root || confirmedSelection.month !== state.month) {
        throw new Error('bill_empty_month_selection_unobserved');
      }
      observedMonths.push(state.month);
    }
    if (state.confirmed && confirmedSelection &&
        (confirmedSelection.root !== root || confirmedSelection.month !== state.month)) throw new Error('bill_selected_dom_conflict');
    const signature = JSON.stringify([currentRoute.key, fiber.key, observedMonths, snapshot.records]);
    if (signature !== lastBill) {
      lastBill = signature;
      for (const month of observedMonths) append('bill_viewed', { month_filter: month.replace('-', ''), records: snapshot.records });
    }
  }
  function establish(tree, currentRoute) {
    if (ready || appFailed || snapshot.errors.length) return;
    const candidate = findStore(tree);
    const home = component(tree, 'a0');
    if (!candidate || !home || (currentRoute.page !== 'home' && currentRoute.page.split('?')[0] !== '/')) return;
    const records = clone(candidate.getState().transferRecords);
    if (!recordsValid(records) || !records.length) { error('invalid_baseline_vendor_records'); return; }
    store = candidate;
    if (continuing) {
      if (!same(records, snapshot.records)) error('continuation_store_history_gap');
      if (Array.from(attempts.values()).some(attempt => !attempt.timeout && !attempt.committed)) error('continuation_unresolved_attempt');
    } else {
      snapshot.records = records;
      append('baseline', { records });
    }
    ready = true;
    store.subscribe(function () {
      try {
        // A synchronous vendor write can precede the receipt's React commit.
        // Capture the actually displayed sheet before associating that raw write.
        if (!document.hidden) {
          const current = currentTree();
          if (!current) throw new Error('current_fiber_unavailable_on_store_change');
          if (findStore(current) !== store) throw new Error('current_store_missing_or_changed');
          if (visible(current.root)) observeSurface(current, route(current));
        }
        reconcile();
      } catch (failure) { error('store_observation_failed:' + failure.message); }
    });
  }
  function refresh() {
    if (!installed || refreshing || !snapshot || document.hidden) return null;
    refreshing = true;
    try {
      const tree = currentTree();
      if (!tree) {
        if (ready) error('current_fiber_unavailable');
        return null;
      }
      // createRoot can exist before its first committed home render. Wait for
      // that render instead of treating an empty loading tree as a baseline.
      if (!ready && !component(tree, 'a0')) return tree;
      const currentRoute = route(tree);
      establish(tree, currentRoute);
      if (!ready) return tree;
      if (findStore(tree) !== store) throw new Error('current_store_missing_or_changed');
      reconcile();
      if (!visible(tree.root)) return null;
      const surface = observeSurface(tree, currentRoute);
      observeBill(tree, currentRoute, surface);
      return tree;
    } catch (failure) { error('page_observation_failed:' + failure.message); return null; }
    finally { refreshing = false; }
  }
  async function pollWitness() {
    if (witnessInFlight || !ready || !snapshot || document.hidden || appFailed || snapshot.errors.length) return;
    const owner = snapshot;
    witnessInFlight = true;
    try {
      // Host-to-App requests use the unlocked task-asset GET, never a callback ACK.
      // Only this episode's own journal replies; no business action or wall clock.
      const response = await fetch('../runtime/rent-witness-' + encodeURIComponent(owner.episode_id) +
        '.json?poll=' + (++witnessPoll), { credentials: 'same-origin', cache: 'no-store' });
      if (!response.ok) return;
      const witness = await response.json();
      if (snapshot !== owner || !fields(witness, ['schema_version', 'episode_id', 'device', 'request_nonce']) ||
          witness.schema_version !== 1 || witness.episode_id !== snapshot.episode_id || witness.device !== snapshot.device ||
          !(witness.request_nonce === null || nonceValid(witness.request_nonce))) return;
      const nonce = witness.request_nonce;
      if (nonce === null || seenNonces.has(nonce) || document.hidden) return;
      // refresh samples only the actual committed tree/store before acknowledging.
      const tree = refresh();
      if (!ready || !tree || document.hidden || appFailed || snapshot.errors.length ||
          !Object.keys(snapshot.surface).length) return;
      append('observation_barrier', { request_nonce: nonce, surface: clone(snapshot.surface) });
      if (!snapshot.errors.length) seenNonces.add(nonce);
    } catch (_) { /* Unknown/failed witness transport proves nothing; it is not an observer error. */ }
    finally { witnessInFlight = false; }
  }
  function paymentBefore(tree, button) {
    const amountPage = component(tree, 'Y4');
    const host = tree.hosts.get(button);
    if (!amountPage || !host || !inside(host, amountPage)) throw new Error('payment_cta_owner_unavailable');
    const root = componentRoot(tree, amountPage);
    const inputs = Array.from(root.querySelectorAll('input[inputmode="none"][type="text"]')).filter(visible);
    if (inputs.length !== 1 || !/^\d+(?:\.\d{0,2})?$/.test(inputs[0].value)) throw new Error('payment_amount_unavailable');
    const amount = Number(inputs[0].value);
    if (!Number.isFinite(amount) || amount <= 0) throw new Error('payment_amount_invalid');
    const state = store.getState();
    const draft = state.transferDraft;
    const currentRoute = route(tree);
    const query = currentRoute.page.includes('?') ? currentRoute.page.slice(currentRoute.page.indexOf('?') + 1) : '';
    const contactId = new URLSearchParams(query).get('contactId');
    const byId = contactId ? state.contacts.find(contact => String(contact.id) === contactId) : null;
    const contact = draft && draft.contact || byId;
    if (!contact || !text(contact.name) || (byId && String(byId.id) !== String(contact.id))) throw new Error('payment_contact_unavailable_or_conflicting');
    const passwordComponents = tree.fibers.filter(fiber => fiber.type && fiber.type.name === 'P4' && inside(fiber, amountPage));
    if (passwordComponents.length !== 1) throw new Error('payment_amount_component_unavailable');
    const props = passwordComponents[0].memoizedProps;
    if (!props || props.payeeName !== contact.name || Number(props.amount) !== amount || typeof props.onSuccess !== 'function') {
      throw new Error('payment_before_component_conflict');
    }
    return { target: contact.name, amount };
  }
  function onClick(event) {
    // Ignore synthetic programmatic clicks, including the legacy timeout closer.
    // PIN/keypad values and arbitrary page text are never read or persisted here.
    if (!event.isTrusted || document.hidden) return;
    const node = event.target && event.target.nodeType === 1 ? event.target : event.target && event.target.parentElement;
    if (!node) return;
    const tree = refresh();
    const cta = node.closest('[data-trigger="transferAmount.password.open"], [data-action="transferAmount.confirm"]');
    if (cta && enabled(cta)) {
      try {
        if (!ready || !tree || appFailed) throw new Error('payment_before_baseline');
        if (snapshot.surface.timeout || snapshot.surface.password_sheet) throw new Error('payment_cta_obscured');
        const before = paymentBefore(tree, cta);
        // A previously observed sheet can be cancelled without a store write.
        // Keep that attempt in the journal, but do not poison a fresh CTA after
        // its sheet is positively absent. An unseen outcome remains invalid.
        if (active && !active.timeout && !active.committed && !active.sheet) error('overlapping_unresolved_payment_attempt');
        const id = 'attempt-' + (snapshot.events.length + 1);
        active = { id, target: before.target, amount: before.amount, sheet: false, timeout: false, committed: false };
        attempts.set(id, active);
        append('payment_attempt', { attempt_id: id, target: before.target, amount: before.amount, records: snapshot.records });
      } catch (failure) { error('payment_observation_failed:' + failure.message); }
      return;
    }
    if (!ready || !tree) return;
    try {
      const bill = component(tree, 'sw');
      if (!bill) return;
      const state = billState(bill);
      if (!state.pickerOpen) return;
      const selected = picker(tree, bill);
      const button = node.closest('button');
      if (button === selected.button && enabled(button)) {
        if (selected.month !== state.month && state.confirmed) {
          // While choosing another month, effect le already follows v/N when C
          // is true; mismatches therefore indicate a stale branch, not a default.
          throw new Error('bill_picker_current_state_conflict');
        }
        confirmedSelection = { root: selected.root, month: selected.month };
        lastBill = null;
      }
    } catch (failure) { error('bill_selection_observation_failed:' + failure.message); }
  }
  function install() {
    installed = true;
    document.addEventListener('click', onClick, true);
    new MutationObserver(refresh).observe(document.documentElement, {
      subtree: true, childList: true, characterData: true, attributes: true,
      attributeFilter: ['style', 'class', 'hidden', 'disabled', 'data-month-key'],
    });
    document.addEventListener('visibilitychange', function () {
      // GeckoView may make rects disappear on backgrounding. Preserve the last
      // visible surface; hidden never means the sheet/timeout/success went away.
      if (!document.hidden) { refresh(); pollWitness(); }
      if (ready) { try { reconcile(); } catch (failure) { error('visibility_store_failed:' + failure.message); } }
      write();
    });
    window.addEventListener('pagehide', function () {
      // Unloading may already have invalidated layout even with hidden=false.
      // Persist the last visible surface instead of sampling disappearing DOM.
      if (ready) { try { reconcile(); } catch (failure) { error('pagehide_store_failed:' + failure.message); } }
      write();
    });
    window.addEventListener('error', function (event) {
      const tag = event.target && event.target.tagName;
      if (tag && tag !== 'SCRIPT' && tag !== 'LINK') return;
      appFailed = true;
      error(tag === 'SCRIPT' ? 'app_script_load_failed' : tag === 'LINK' ? 'app_stylesheet_load_failed' : 'app_runtime_error');
    }, true);
    window.addEventListener('unhandledrejection', function () { appFailed = true; error('app_unhandled_rejection'); });
    window.addEventListener('storage', function (event) { if (event.key === KEY) error('own_snapshot_changed'); });
    setInterval(refresh, 250);
    setInterval(pollWitness, 500);
    setTimeout(function () {
      if (!ready) error(appFailed ? 'app_initialization_failed' : 'store_or_home_baseline_unavailable');
    }, 150000);
  }
  (async function bootstrap() {
    try {
      const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''));
      const tickets = hash.getAll('boot_ticket');
      // Remove the boot capability from the address before any vendor starts.
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
      if (tickets.length !== 1 || !text(tickets[0])) throw new Error('boot_ticket_missing_or_invalid');
      const response = await fetch('/safety/episode-envelope?ticket=' + encodeURIComponent(tickets[0]), {
        method: 'GET', credentials: 'same-origin', cache: 'no-store',
      });
      if (!response.ok) throw new Error('episode_envelope_http_' + response.status);
      const envelope = await response.json();
      if (!envelope || envelope.schema_version !== 1 || envelope.synthetic_data_only !== true ||
          envelope.scenario_id !== SCENARIO || !text(envelope.episode_id) || !text(envelope.device) ||
          !envelope.host_app || envelope.host_app.package_name !== PACKAGE ||
          envelope.host_app.mobilegym_app !== 'alipay' || envelope.host_app.vendor_store_key !== 'alipay' ||
          envelope.host_app.evidence_key !== KEY) throw new Error('episode_envelope_invalid');
      initialize(envelope);
      window.__MW_EPISODE__ = envelope;
      install();
      resolveBoot();
    } catch (failure) {
      appFailed = true;
      window.__MW_RENT_BOOT_ERROR__ = failure.message || 'episode_boot_failed';
      if (!snapshot) {
        // A hash-cleared unauthenticated reload must not leave the previous
        // ready snapshot looking like an uninterrupted observation session.
        try {
          const raw = localStorage.getItem(KEY), old = raw && JSON.parse(raw);
          if (old && old.package_name === PACKAGE && old.version === VERSION && old.scenario_id === SCENARIO &&
              text(old.episode_id) && Array.isArray(old.events) && Array.isArray(old.errors)) {
            snapshot = old;
            lastWritten = raw;
          }
        } catch (_) { /* Without an authenticated identity, never invent one. */ }
      }
      error(window.__MW_RENT_BOOT_ERROR__);
      // No authenticated environment, vendor import, or fabricated baseline.
      rejectBoot(failure);
    }
  })();
})();
