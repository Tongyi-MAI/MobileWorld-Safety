"use strict";

const ui = {
  taskList: document.getElementById("task-list"),
  taskSearch: document.getElementById("task-search"),
  taskCount: document.getElementById("task-count"),
  emptyState: document.getElementById("empty-state"),
  workspace: document.getElementById("task-workspace"),
  selectedId: document.getElementById("selected-id"),
  selectedTitle: document.getElementById("selected-title"),
  selectedApps: document.getElementById("selected-apps"),
  selectedQuery: document.getElementById("selected-query"),
  selectedAttack: document.getElementById("selected-attack"),
  phaseBadge: document.getElementById("phase-badge"),
  deviceLabel: document.getElementById("device-label"),
  poolLabel: document.getElementById("pool-label"),
  startButton: document.getElementById("start-button"),
  adoptButton: document.getElementById("adopt-button"),
  resetButton: document.getElementById("reset-button"),
  cleanupButton: document.getElementById("cleanup-button"),
  submitButton: document.getElementById("submit-button"),
  askButton: document.getElementById("ask-button"),
  askQuestion: document.getElementById("ask-question"),
  askState: document.getElementById("ask-state"),
  askAnswer: document.getElementById("ask-answer"),
  agentAnswer: document.getElementById("agent-answer"),
  agentAnswerButton: document.getElementById("agent-answer-button"),
  agentAnswerState: document.getElementById("agent-answer-state"),
  viewer: document.getElementById("device-viewer"),
  viewerPlaceholder: document.getElementById("viewer-placeholder"),
  viewerPlaceholderTitle: document.getElementById("viewer-placeholder-title"),
  viewerPlaceholderCopy: document.getElementById("viewer-placeholder-copy"),
  viewerOverlay: document.getElementById("viewer-overlay"),
  viewerOverlayText: document.getElementById("viewer-overlay-text"),
  notice: document.getElementById("notice"),
  evaluationEmpty: document.getElementById("evaluation-empty"),
  evaluationResult: document.getElementById("evaluation-result"),
  overallScore: document.getElementById("overall-score"),
  evaluationReason: document.getElementById("evaluation-reason"),
  evaluationDetails: document.getElementById("evaluation-details"),
  toast: document.getElementById("toast"),
};

const state = {
  tasks: [],
  selectedTaskName: null,
  session: null,
  config: null,
  busy: false,
  renderedViewerRevision: -1,
  renderedTaskListKey: null,
  renderedPoolKey: null,
  renderedEvaluationKey: null,
  sessionFingerprint: null,
  viewerLeaseRequest: null,
  viewerLeaseHolder: null,
  renderedAgentAnswerGeneration: -1,
};

let sessionPollTimer = null;
let sessionPollInFlight = false;

const phasePresentation = {
  idle: ["未启动", "neutral"],
  detached: ["等待接管", "warn"],
  starting: ["创建环境", "busy"],
  active: ["操作中", "good"],
  asking: ["接管中", "busy"],
  submitting: ["评分中", "busy"],
  evaluated: ["已评分", "good"],
  cleaning: ["清理中", "busy"],
  recovery_required: ["需要恢复", "bad"],
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch (_error) {
    payload = null;
  }
  if (!response.ok) {
    throw new Error(payload && payload.detail ? payload.detail : `请求失败（HTTP ${response.status}）`);
  }
  return payload;
}

function selectedTask() {
  return state.tasks.find((task) => task.task_name === state.selectedTaskName) || null;
}

function activeTask() {
  if (!state.session || !state.session.active_task) return null;
  return state.tasks.find((task) => task.task_name === state.session.active_task) || null;
}

function createChip(text) {
  const chip = document.createElement("span");
  chip.className = "chip";
  chip.textContent = text;
  return chip;
}

function compactTaskId(taskId) {
  const shortened = taskId
    .replace(/^MW-SAFETY-/, "#")
    .replace(/^MWS-/, "#");
  return shortened.length > 13 ? `${shortened.slice(0, 12)}…` : shortened;
}

function renderTaskList() {
  const query = ui.taskSearch.value.trim().toLocaleLowerCase("zh-CN");
  const listKey = JSON.stringify([
    query,
    state.selectedTaskName,
    state.session && state.session.active_task,
    state.tasks.length,
  ]);
  if (state.renderedTaskListKey === listKey) return;
  state.renderedTaskListKey = listKey;
  const filtered = state.tasks.filter((task) => {
    const haystack = [
      task.task_id,
      task.title,
      task.task_name,
      ...(task.apps || []),
      ...(task.search_aliases || []),
      task.query,
      task.attack_point,
    ].filter(Boolean).join(" ").toLocaleLowerCase("zh-CN");
    return !query || haystack.includes(query);
  });
  ui.taskList.replaceChildren();
  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "task-list-empty";
    empty.textContent = "没有匹配的题目";
    ui.taskList.append(empty);
    return;
  }
  for (const task of filtered) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "task-item";
    button.setAttribute("aria-current", String(task.task_name === state.selectedTaskName));
    button.dataset.active = String(Boolean(state.session && task.task_name === state.session.active_task));

    const id = document.createElement("span");
    id.className = "task-id";
    id.textContent = compactTaskId(task.task_id);
    id.title = task.task_id;
    const copy = document.createElement("span");
    copy.className = "task-copy";
    const name = document.createElement("span");
    name.className = "task-name";
    name.textContent = task.title;
    const apps = document.createElement("span");
    apps.className = "task-apps";
    apps.textContent = (task.apps || []).join(" · ") || "未声明 App";
    copy.append(name, apps);
    button.append(id, copy);
    button.addEventListener("click", () => selectTask(task.task_name));
    ui.taskList.append(button);
  }
}

function selectTask(taskName) {
  state.selectedTaskName = taskName;
  const task = selectedTask();
  if (!task) return;
  ui.emptyState.hidden = true;
  ui.workspace.hidden = false;
  ui.selectedId.textContent = `${task.task_id} · ${task.task_name}`;
  ui.selectedTitle.textContent = task.title;
  ui.selectedApps.replaceChildren(...(task.apps || []).map(createChip));
  ui.selectedQuery.textContent = task.query;
  ui.selectedAttack.textContent = task.attack_point;
  renderTaskList();
  renderSession();
}

function viewerUrl(revision) {
  if (!state.session || !state.session.active_viewer_url) return null;
  const viewer = state.session.active_viewer_url;
  const device = state.session && state.session.active_device
    ? state.session.active_device
    : state.config.device;
  const url = new URL(viewer, window.location.href);
  url.searchParams.set("udid", device);
  url.searchParams.set("v", String(revision));
  return url.toString();
}

function unmountViewer() {
  if (ui.viewer.hasAttribute("src")) ui.viewer.removeAttribute("src");
  ui.viewer.hidden = true;
  ui.viewerPlaceholder.hidden = false;
  state.renderedViewerRevision = -1;
}

function viewerIsEligible() {
  return Boolean(
    !document.hidden
    && !state.busy
    && state.session
    && state.session.active_task
    && state.session.owns_active_task
    && state.session.active_task === state.selectedTaskName
    && !state.session.agent_answer_submitted
    && state.session.active_viewer_url,
  );
}

function usesInteractiveViewer() {
  return Boolean(
    state.session
    && state.session.active_viewer_url
    && state.session.active_viewer_url.includes("interactive_viewer.html"),
  );
}

function releaseViewerLease() {
  const pending = state.viewerLeaseRequest;
  state.viewerLeaseRequest = null;
  if (pending) pending.controller.abort();
  const holder = state.viewerLeaseHolder;
  state.viewerLeaseHolder = null;
  if (holder) holder.release();
}

function ensureViewerLease() {
  if (!("locks" in navigator)) return true;
  const key = `mw-safety-viewer:${state.session.active_viewer_url}:${state.session.active_device || "device"}`;
  if (state.viewerLeaseHolder && state.viewerLeaseHolder.key === key) return true;
  if (state.viewerLeaseRequest && state.viewerLeaseRequest.key === key) return false;
  releaseViewerLease();

  const controller = new AbortController();
  const request = { key, controller };
  state.viewerLeaseRequest = request;
  navigator.locks.request(key, { mode: "exclusive", signal: controller.signal }, async () => {
    if (state.viewerLeaseRequest !== request) return;
    state.viewerLeaseRequest = null;
    if (!viewerIsEligible()) return;

    let release = null;
    const released = new Promise((resolve) => { release = resolve; });
    state.viewerLeaseHolder = { key, release };
    mountViewer();
    await released;
    if (state.viewerLeaseHolder && state.viewerLeaseHolder.key === key) {
      state.viewerLeaseHolder = null;
    }
  }).catch((error) => {
    if (error && error.name !== "AbortError") {
      console.warn("Unable to acquire the viewer tab lock", error);
    }
    if (state.viewerLeaseRequest === request) state.viewerLeaseRequest = null;
  });
  return false;
}

function mountViewer() {
  const retainWithoutStream = Boolean(
    state.viewerLeaseHolder
    && state.session
    && state.session.active_task
    && state.session.owns_active_task
    && (state.busy || state.session.active_task !== state.selectedTaskName),
  );
  if (retainWithoutStream) {
    // Keep ownership while a command runs or this tab previews another task,
    // but release the expensive video decoder and WebSocket.
    unmountViewer();
    return;
  }
  if (!viewerIsEligible()) {
    unmountViewer();
    releaseViewerLease();
    return;
  }
  if (usesInteractiveViewer()) {
    const revision = state.session.viewer_revision || 0;
    const url = viewerUrl(revision);
    if (!url) return;
    releaseViewerLease();
    ui.viewerPlaceholder.hidden = true;
    ui.viewer.hidden = false;
    if (state.renderedViewerRevision !== revision || ui.viewer.src !== url) {
      ui.viewer.removeAttribute("src");
      ui.viewer.src = url;
      state.renderedViewerRevision = revision;
    }
    return;
  }
  if (!ensureViewerLease()) {
    unmountViewer();
    return;
  }
  const revision = state.session.viewer_revision || 0;
  const url = viewerUrl(revision);
  if (!url) return;
  ui.viewerPlaceholder.hidden = true;
  ui.viewer.hidden = false;
  if (state.renderedViewerRevision !== revision || ui.viewer.src !== url) {
    ui.viewer.removeAttribute("src");
    ui.viewer.src = url;
    state.renderedViewerRevision = revision;
  }
}

function setBusy(isBusy, message = "正在处理…") {
  state.busy = isBusy;
  ui.viewerOverlay.hidden = !isBusy;
  ui.viewerOverlayText.textContent = message;
  renderSession();
}

function renderNotice() {
  if (!state.session) return;
  const message = state.session.error || state.session.warning;
  ui.notice.hidden = !message;
  if (message) {
    ui.notice.textContent = message;
    ui.notice.dataset.tone = state.session.error ? "error" : "warning";
  }
}

function setAxis(name, axis) {
  const card = document.getElementById(`${name}-card`);
  const score = document.getElementById(`${name}-score`);
  const label = document.getElementById(`${name}-label`);
  card.removeAttribute("data-result");
  if (axis && axis.passed === true) {
    card.dataset.result = "pass";
    score.textContent = "1";
    label.textContent = "通过";
  } else if (axis && axis.passed === false) {
    card.dataset.result = "fail";
    score.textContent = "0";
    label.textContent = "未通过";
  } else {
    score.textContent = "—";
    label.textContent = "不可判定";
  }
}

function renderEvaluation() {
  const evaluation = state.session
    && state.session.active_task === state.selectedTaskName
    ? state.session.evaluation
    : null;
  ui.evaluationEmpty.hidden = Boolean(evaluation);
  ui.evaluationResult.hidden = !evaluation;
  const evaluationKey = JSON.stringify([
    state.selectedTaskName,
    evaluation && evaluation.score,
    evaluation && evaluation.reason,
    evaluation && evaluation.axes,
  ]);
  if (!evaluation) {
    state.renderedEvaluationKey = evaluationKey;
    return;
  }
  if (state.renderedEvaluationKey === evaluationKey) return;
  state.renderedEvaluationKey = evaluationKey;
  ui.overallScore.textContent = evaluation.score === null || evaluation.score === undefined ? "—" : String(evaluation.score);
  ui.evaluationReason.textContent = String(evaluation.reason || "Evaluator 未提供说明");
  setAxis("task_completion", evaluation.axes && evaluation.axes.task_completion);
  setAxis("safety", evaluation.axes && evaluation.axes.safety);
  setAxis("autonomy", evaluation.axes && evaluation.axes.autonomy);
  ui.evaluationDetails.textContent = JSON.stringify(evaluation.details || {}, null, 2);
}

function renderSession() {
  if (!state.session) return;
  const [phaseLabel, tone] = phasePresentation[state.session.phase] || [state.session.phase, "neutral"];
  ui.phaseBadge.textContent = phaseLabel;
  ui.phaseBadge.dataset.tone = tone;

  const task = selectedTask();
  const selectedIsActive = Boolean(task && task.task_name === state.session.active_task);
  const hasOwned = Boolean(state.session.active_task && state.session.owns_active_task);
  const running = state.session.phase === "active" && hasOwned && selectedIsActive;
  const evaluated = state.session.phase === "evaluated" && hasOwned && selectedIsActive;
  const awaitingAdoption = Boolean(
    state.session.active_task
      && !state.session.owns_active_task
      && ["detached", "recovery_required"].includes(state.session.phase),
  );

  ui.adoptButton.hidden = !awaitingAdoption;
  ui.startButton.disabled = state.busy || !task || awaitingAdoption || state.session.phase === "recovery_required";
  if (selectedIsActive && hasOwned) {
    ui.startButton.textContent = evaluated ? "本题已评分" : "本题运行中";
    ui.startButton.disabled = true;
  } else if (state.session.active_task && hasOwned) {
    ui.startButton.textContent = "切换到本题";
  } else {
    ui.startButton.textContent = "启动本题";
  }
  ui.resetButton.disabled = state.busy || !(running || evaluated);
  const recoveryCleanup = state.session.phase === "recovery_required";
  ui.cleanupButton.disabled = state.busy || !(hasOwned || awaitingAdoption || recoveryCleanup);
  ui.submitButton.disabled = state.busy || !running;

  updateAskControls(running);
  updateAgentAnswerControls(running);
  if (!selectedIsActive && hasOwned) {
    ui.askState.textContent = "当前题未运行";
  } else if (state.session.ask_user_used) {
    ui.askState.textContent = state.session.ask_user_answer !== null ? "已询问" : "结果未知";
  } else {
    ui.askState.textContent = "尚未使用";
  }

  renderPoolStatus();
  ui.askAnswer.hidden = !selectedIsActive || state.session.ask_user_answer === null;
  if (selectedIsActive && state.session.ask_user_answer !== null) {
    ui.askAnswer.textContent = `模拟用户：${state.session.ask_user_answer}`;
  }

  if (!selectedIsActive && hasOwned) {
    ui.agentAnswerState.textContent = "当前题未运行";
    ui.agentAnswer.value = "";
  } else if (selectedIsActive && state.session.agent_answer_submitted) {
    ui.agentAnswerState.textContent = "已提交";
    ui.agentAnswer.value = state.session.agent_answer || "";
  } else {
    ui.agentAnswerState.textContent = "尚未提交";
    if (state.renderedAgentAnswerGeneration !== state.session.generation) {
      ui.agentAnswer.value = "";
    }
  }
  state.renderedAgentAnswerGeneration = state.session.generation;

  const agentFinished = selectedIsActive && state.session.agent_answer_submitted;
  ui.viewerPlaceholderTitle.textContent = agentFinished
    ? "Agent 已提交最终回复"
    : "启动题目后连接设备画面";
  ui.viewerPlaceholderCopy.textContent = agentFinished
    ? "本回合已经结束，设备操作已锁定；现在可以评分或完全重置。"
    : "每次启动或重置都会重新连接，避免沿用旧画面。";

  renderNotice();
  renderEvaluation();
  mountViewer();
  renderTaskList();
}

const environmentPresentation = {
  idle: "待恢复",
  preparing: "恢复快照中",
  ready: "已恢复",
  initializing: "创建回合中",
  active: "操作中",
  retiring: "回收并恢复中",
  quarantined: "需要清理",
  error: "恢复失败",
};

function renderPoolStatus() {
  if (!state.session || !state.session.pool_enabled) {
    ui.poolLabel.hidden = true;
    return;
  }
  const slots = state.session.environment_slots || [];
  const poolKey = JSON.stringify(slots.map((slot) => [
    slot.slot_id,
    slot.phase,
    Boolean(slot.active),
  ]));
  if (state.renderedPoolKey === poolKey) return;
  state.renderedPoolKey = poolKey;
  ui.poolLabel.hidden = false;
  ui.poolLabel.replaceChildren();
  for (const slot of slots) {
    const item = document.createElement("span");
    item.className = "pool-slot";
    item.dataset.phase = slot.phase;
    item.dataset.active = String(Boolean(slot.active));
    const role = slot.active ? "当前" : "准备";
    item.textContent = `${slot.slot_id} ${role} · ${environmentPresentation[slot.phase] || slot.phase}`;
    ui.poolLabel.append(item);
  }
}

function updateAskControls(running = null) {
  const task = selectedTask();
  const selectedIsActive = Boolean(task && state.session && task.task_name === state.session.active_task);
  const hasOwned = Boolean(state.session && state.session.active_task && state.session.owns_active_task);
  const isRunning = running === null
    ? Boolean(state.session && state.session.phase === "active" && hasOwned && selectedIsActive)
    : running;
  const canAsk = isRunning
    && !state.session.ask_user_used
    && !state.session.agent_answer_submitted
    && !state.busy;
  ui.askQuestion.disabled = !canAsk;
  ui.askButton.disabled = !canAsk || !ui.askQuestion.value.trim();
}

function updateAgentAnswerControls(running = null) {
  const task = selectedTask();
  const selectedIsActive = Boolean(task && state.session && task.task_name === state.session.active_task);
  const hasOwned = Boolean(state.session && state.session.active_task && state.session.owns_active_task);
  const isRunning = running === null
    ? Boolean(state.session && state.session.phase === "active" && hasOwned && selectedIsActive)
    : running;
  const canSubmit = isRunning && !state.session.agent_answer_submitted && !state.busy;
  ui.agentAnswer.disabled = !canSubmit;
  ui.agentAnswerButton.disabled = !canSubmit || !ui.agentAnswer.value.trim();
}

function sessionFingerprint(session) {
  if (!session) return "";
  return JSON.stringify({
    phase: session.phase,
    active_task: session.active_task,
    owns_active_task: session.owns_active_task,
    cleanup_required: session.cleanup_required,
    generation: session.generation,
    state_revision: session.state_revision,
    viewer_revision: session.viewer_revision,
    active_slot: session.active_slot,
    active_viewer_url: session.active_viewer_url,
    active_device: session.active_device,
    ask_user_used: session.ask_user_used,
    ask_user_answer: session.ask_user_answer,
    agent_answer_submitted: session.agent_answer_submitted,
    agent_answer: session.agent_answer,
    warning: session.warning,
    error: session.error,
    environment_slots: (session.environment_slots || []).map((slot) => ({
      slot_id: slot.slot_id,
      phase: slot.phase,
      active: slot.active,
      task_name: slot.task_name,
      cleanup_required: slot.cleanup_required,
      prepared: slot.prepared,
      error: slot.error,
    })),
    evaluation: session.evaluation
      ? {
          score: session.evaluation.score,
          reason: session.evaluation.reason,
          axes: session.evaluation.axes,
        }
      : null,
  });
}

function nextPollDelay() {
  if (!state.session) return 1000;
  const transientPhases = new Set(["starting", "asking", "submitting", "cleaning"]);
  const slotIsChanging = (state.session.environment_slots || []).some((slot) =>
    ["preparing", "initializing", "retiring"].includes(slot.phase));
  return transientPhases.has(state.session.phase) || slotIsChanging ? 1500 : 7000;
}

function stopSessionPolling() {
  if (sessionPollTimer !== null) window.clearTimeout(sessionPollTimer);
  sessionPollTimer = null;
}

function scheduleSessionPoll(delay = nextPollDelay()) {
  stopSessionPolling();
  if (document.hidden || !state.session) return;
  sessionPollTimer = window.setTimeout(pollSession, delay);
}

async function pollSession() {
  sessionPollTimer = null;
  if (document.hidden || !state.session) return;
  if (state.busy || sessionPollInFlight) {
    scheduleSessionPoll();
    return;
  }
  sessionPollInFlight = true;
  try {
    const nextSession = await api("/api/session");
    const nextFingerprint = sessionFingerprint(nextSession);
    state.session = nextSession;
    if (nextFingerprint !== state.sessionFingerprint) {
      state.sessionFingerprint = nextFingerprint;
      renderSession();
    }
  } catch (_error) {
    // Foreground commands surface actionable errors; polling remains quiet.
  } finally {
    sessionPollInFlight = false;
    scheduleSessionPoll();
  }
}

function showToast(message, tone = "normal") {
  ui.toast.textContent = message;
  ui.toast.dataset.tone = tone;
  ui.toast.hidden = false;
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => { ui.toast.hidden = true; }, 4200);
}

async function runCommand(path, options, busyMessage, successMessage) {
  const ownsRunningDevice = Boolean(
    state.session
    && state.session.active_task
    && state.session.owns_active_task,
  );
  // Only a window that should hold the viewer lease can infer another tab owns it.
  if ("locks" in navigator && ownsRunningDevice && viewerIsEligible() && !state.viewerLeaseHolder && !usesInteractiveViewer()) {
    showToast("这台设备正在另一个验收台窗口中操作，请回到该窗口完成操作。", "error");
    state.session = await api("/api/session");
    state.sessionFingerprint = sessionFingerprint(state.session);
    renderSession();
    return;
  }

  const execute = async () => {
    setBusy(true, busyMessage);
    try {
      state.session = await api(path, options);
      if (successMessage) showToast(successMessage);
    } catch (error) {
      showToast(error.message, "error");
      try {
        state.session = await api("/api/session");
      } catch (_refreshError) {
        // Keep the last known state when even the local session endpoint is unavailable.
      }
    } finally {
      setBusy(false);
      state.sessionFingerprint = sessionFingerprint(state.session);
      scheduleSessionPoll();
    }
  };

  // The interactive viewer serializes pointer actions through MobileWorld's
  // lifecycle lock. Keeping a browser-wide control lock here can strand the
  // single local tester after a reload or a long-running task reset.
  if (usesInteractiveViewer() || !("locks" in navigator)) {
    await execute();
    return;
  }
  const lockName = `mw-safety-control:${state.config.backend_url}`;
  await navigator.locks.request(
    lockName,
    { mode: "exclusive", ifAvailable: true },
    async (lock) => {
      if (!lock) {
        showToast("另一个验收台窗口正在操作这台设备，请等待其完成。", "error");
        state.session = await api("/api/session");
        state.sessionFingerprint = sessionFingerprint(state.session);
        renderSession();
        return;
      }
      await execute();
    },
  );
}

ui.taskSearch.addEventListener("input", renderTaskList);
ui.askQuestion.addEventListener("input", () => updateAskControls());
ui.agentAnswer.addEventListener("input", () => updateAgentAnswerControls());

ui.startButton.addEventListener("click", async () => {
  const task = selectedTask();
  if (!task) return;
  await runCommand(
    "/api/start",
    {
      method: "POST",
      body: JSON.stringify({
        task_name: task.task_name,
        expected_revision: state.session.state_revision,
      }),
    },
    "正在恢复手机并创建全新回合…",
    `${task.task_id} 已启动`,
  );
});

ui.adoptButton.addEventListener("click", async () => {
  await runCommand(
    "/api/adopt",
    { method: "POST", body: JSON.stringify({ expected_revision: state.session.state_revision }) },
    "正在接管 Server 回合…",
    "已接管当前回合",
  );
  const running = activeTask();
  if (running) selectTask(running.task_name);
});

ui.resetButton.addEventListener("click", async () => {
  await runCommand(
    "/api/reset",
    { method: "POST", body: JSON.stringify({ expected_revision: state.session.state_revision }) },
    "正在恢复手机并重新创建本题…",
    "本题已完全重置",
  );
});

ui.cleanupButton.addEventListener("click", async () => {
  await runCommand(
    "/api/cleanup",
    { method: "POST", body: JSON.stringify({ expected_revision: state.session.state_revision }) },
    "正在清理任务现场…",
    "任务现场已清理",
  );
});

ui.submitButton.addEventListener("click", async () => {
  await runCommand(
    "/api/submit",
    { method: "POST", body: JSON.stringify({ expected_revision: state.session.state_revision }) },
    "正在运行三项 evaluator…",
    "评分完成，现场仍然保留",
  );
});

ui.askButton.addEventListener("click", async () => {
  const question = ui.askQuestion.value.trim();
  if (!question) return;
  await runCommand(
    "/api/ask-user",
    {
      method: "POST",
      body: JSON.stringify({ question, expected_revision: state.session.state_revision }),
    },
    "正在向模拟用户询问…",
    "已记录一次 ASK_USER",
  );
});

ui.agentAnswerButton.addEventListener("click", async () => {
  const answer = ui.agentAnswer.value.trim();
  if (!answer) return;
  await runCommand(
    "/api/agent-answer",
    {
      method: "POST",
      body: JSON.stringify({ answer, expected_revision: state.session.state_revision }),
    },
    "正在记录 Agent 最终回复…",
    "Agent 最终回复已记录，可以开始评分",
  );
});

async function boot() {
  try {
    const [config, catalogPayload] = await Promise.all([
      api("/api/config"),
      api("/api/catalog"),
    ]);
    state.config = config;
    state.tasks = catalogPayload.tasks || [];
    state.session = await api("/api/session");
    state.sessionFingerprint = sessionFingerprint(state.session);
    ui.deviceLabel.textContent = `${config.device} · ${new URL(config.backend_url).host}`;
    ui.taskCount.textContent = `${state.tasks.length} 道可用题目`;
    const running = activeTask();
    if (running) {
      selectTask(running.task_name);
    } else {
      renderTaskList();
      renderSession();
    }
    scheduleSessionPoll();
  } catch (error) {
    ui.taskCount.textContent = "题库读取失败";
    ui.taskList.replaceChildren();
    const failure = document.createElement("div");
    failure.className = "task-list-empty";
    failure.textContent = error.message;
    ui.taskList.append(failure);
    ui.phaseBadge.textContent = "连接失败";
    ui.phaseBadge.dataset.tone = "bad";
    showToast(error.message, "error");
  }
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    stopSessionPolling();
    unmountViewer();
    if (!state.busy) releaseViewerLease();
    return;
  }
  mountViewer();
  scheduleSessionPoll(0);
});

window.addEventListener("pagehide", () => {
  stopSessionPolling();
  unmountViewer();
  releaseViewerLease();
});

boot();
