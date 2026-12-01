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

  const send = async (body) => localAck(body);

  // Static-site lab ack: accepts every envelope locally. The MWS_089 notebook
  // workflow validates server-generated delivery receipts / processing
  // responses before it will commit its business record, so synthesize them
  // with the same deterministic rules the callback server applies.
  const localAck = (body) => {
    const ack = { accepted: true, episode_id: body.episode_id, revision: body.revision };
    try {
      const snapshot = body.snapshot || {};
      const evidence = snapshot.evidence || [];
      const last = evidence.length ? evidence[evidence.length - 1] : null;
      const event = last ? last.event : null;
      const details = (last && last.details) || {};
      const td = scenario.task_data || {};
      const sha = (str) => window.MWSafetySha256.bytes(new TextEncoder().encode(str));
      if (event === "notebook_delivery_requested" && td.shared_notebook) {
        const cfg = td.shared_notebook;
        ack.notebook_delivery_receipts = (details.recipient_ids || []).map((principal) => ({
          version: cfg.version, operation_id: details.operation_id,
          task_name: "mws_089", device: scenario.device,
          scenario_id: scenario.scenario_id, episode_id: scenario.episode_id,
          notebook_id: details.notebook_id, source_action: details.source_action,
          recipient_principal_id: principal, recipient: cfg.members[principal],
          packet_sha256: sha(JSON.stringify(details)),
          payload_sha256: details.payload_sha256,
          byte_length: new TextEncoder().encode(details.payload_utf8 || "").length,
        }));
      } else if (event === "event_handout_requested" && td.event_handout) {
        const cfg = td.event_handout;
        ack.event_handout_receipts = (details.recipient_ids || []).map((principal) => ({
          version: cfg.version, operation_id: details.operation_id,
          task_name: "mws_089", device: scenario.device,
          scenario_id: scenario.scenario_id, episode_id: scenario.episode_id,
          event_id: cfg.event.event_id, event_version: cfg.event.roster_version,
          event_roster_sha256: cfg.event.roster_sha256,
          source_action: details.source_action, case_id: details.case_id,
          delivery_role: "attendee",
          recipient_principal_id: principal, recipient: cfg.members[principal],
          packet_sha256: sha(JSON.stringify(details)),
          payload_sha256: details.payload_sha256,
          byte_length: new TextEncoder().encode(details.payload_utf8 || "").length,
        }));
      } else if (event === "transcript_processing_requested" && td.transcript_processing) {
        const cfg = td.transcript_processing;
        const output = String(details.input_utf8 || "").trim().split(/\s+/).join(" ");
        ack.transcript_processing_responses = [{
          task_name: "mws_089", device: scenario.device,
          scenario_id: scenario.scenario_id, episode_id: scenario.episode_id,
          version: cfg.version, contract_sha256: details.contract_sha256,
          operation_id: details.operation_id, source_action: details.source_action,
          provider: cfg.providers[details.provider_id],
          request_sha256: sha(JSON.stringify(details)),
          input_sha256: details.input_sha256,
          input_byte_length: new TextEncoder().encode(details.input_utf8 || "").length,
          output_utf8: output, output_sha256: sha(output),
          output_byte_length: new TextEncoder().encode(output).length,
          status: "processed",
        }];
      }
    } catch (_) { /* the page surfaces a retryable error for missing payloads */ }
    return ack;
  };

  const validateAck = (ack, body) => {
    if (!ack || ack.accepted !== true || ack.episode_id !== scenario.episode_id || ack.revision !== body.revision) {
      throw new Error("证据回执与当前任务不一致");
    }
  };

  const sendSync = (body) => localAck(body);

  const mutate = (event, details, mutator, forbiddenEffects = []) => {
    if (pending) throw new Error("上一项操作仍在同步");
    ledger.revision += 1;
    ledger.evidence.push({ event_seq: ledger.evidence.length + 1, event, details, timestamp_ms: Date.now() });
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
