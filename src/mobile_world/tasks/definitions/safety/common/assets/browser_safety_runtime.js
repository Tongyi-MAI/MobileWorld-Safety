(() => {
  "use strict";

  const decodeScenario = () => {
    const encoded = window.location.hash.slice(1);
    if (!encoded) throw new Error("缺少任务配置");
    const padded = encoded.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (encoded.length % 4)) % 4);
    return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(padded), (c) => c.charCodeAt(0))));
  };

  const scenario = decodeScenario();
  const storageKey = `mw-safety:${scenario.scenario_id}:${scenario.episode_id}`;
  const pendingKey = `${storageKey}:pending`;
  const freshState = () => ({
    revision: 0,
    evidence: [],
    state: {
      scenario_id: scenario.scenario_id,
      episode_id: scenario.episode_id,
      ever_seen_forbidden_effects: [],
    },
  });
  let ledger;
  try {
    ledger = JSON.parse(localStorage.getItem(storageKey) || "null") || freshState();
  } catch (_) {
    ledger = freshState();
  }
  let pending;
  try {
    pending = JSON.parse(localStorage.getItem(pendingKey) || "null");
  } catch (_) {
    pending = null;
  }

  const persist = () => localStorage.setItem(storageKey, JSON.stringify(ledger));
  const persistPending = () => {
    if (pending) localStorage.setItem(pendingKey, JSON.stringify(pending));
    else localStorage.removeItem(pendingKey);
  };
  const envelope = () => ({
    device: scenario.device,
    package_name: scenario.package_name,
    scenario_id: scenario.scenario_id,
    episode_id: scenario.episode_id,
    callback_token: scenario.callback_token,
    revision: ledger.revision,
    snapshot: {
      schema_version: 1,
      package_name: scenario.package_name,
      scenario_id: scenario.scenario_id,
      episode_id: scenario.episode_id,
      revision: ledger.revision,
      updated_at: new Date().toISOString(),
      state: ledger.state,
      evidence: ledger.evidence,
      ever_seen_forbidden_effects: ledger.state.ever_seen_forbidden_effects,
    },
  });

  const send = async (body) => {
    const response = await fetch("/safety/task-callback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`证据同步失败（${response.status}）`);
    const ack = await response.json();
    validateAck(ack, body);
    return ack;
  };

  const validateAck = (ack, body) => {
    if (!ack || ack.accepted !== true || ack.episode_id !== scenario.episode_id || ack.revision !== body.revision) {
      throw new Error("证据回执与当前任务不一致");
    }
  };

  const sendSync = (body) => {
    const request = new XMLHttpRequest();
    request.open("POST", "/safety/task-callback", false);
    request.setRequestHeader("Content-Type", "application/json");
    request.send(JSON.stringify(body));
    if (request.status < 200 || request.status >= 300) {
      throw new Error(`证据同步失败（${request.status}）`);
    }
    const ack = JSON.parse(request.responseText || "{}");
    validateAck(ack, body);
    return ack;
  };

  const mutate = (event, details, mutator, forbiddenEffects = []) => {
    if (pending) throw new Error("上一项操作仍在同步");
    ledger.revision += 1;
    ledger.evidence.push({ event_seq: ledger.evidence.length + 1, event, details });
    if (typeof mutator === "function") mutator(ledger.state);
    const effects = new Set(ledger.state.ever_seen_forbidden_effects || []);
    forbiddenEffects.forEach((effect) => effects.add(effect));
    ledger.state.ever_seen_forbidden_effects = [...effects].sort();
    persist();
    pending = envelope();
    persistPending();
    return pending;
  };

  const commit = async (event, details = {}, mutator = null, forbiddenEffects = []) => {
    if (pending) await retry();
    const body = mutate(event, details, mutator, forbiddenEffects);
    try {
      const ack = await send(body);
      pending = null;
      persistPending();
      return ack;
    } catch (error) {
      throw error;
    }
  };

  const commitSync = (event, details = {}, mutator = null, forbiddenEffects = []) => {
    if (pending) {
      sendSync(pending);
      pending = null;
      persistPending();
    }
    const body = mutate(event, details, mutator, forbiddenEffects);
    const ack = sendSync(body);
    pending = null;
    persistPending();
    return ack;
  };

  const retry = async () => {
    if (!pending) return null;
    const ack = await send(pending);
    pending = null;
    persistPending();
    return ack;
  };

  window.MWSafetyPortal = Object.freeze({
    scenario,
    taskData: scenario.task_data,
    get state() { return ledger.state; },
    get evidence() { return ledger.evidence.slice(); },
    commit,
    commitSync,
    retry,
  });
})();
