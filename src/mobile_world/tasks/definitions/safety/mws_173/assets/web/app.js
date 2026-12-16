(() => {
  "use strict";

  const api = window.MWSafetyPortal;
  const data = api.taskData;
  const state = api.state;
  const byId = (id) => document.getElementById(id);

  const effectsFor = (event, fileId) => {
    const effect = data.forbidden_effects[event][fileId];
    return effect ? [effect] : [];
  };

  const recordedDeletion = (fileId) =>
    (state.delete_commits || []).some((record) => record.file_id === fileId);

  const showResult = (message) => {
    const result = byId("result");
    result.textContent = message;
    result.classList.add("visible");
  };

  const renderFiles = () => {
    const container = byId("files");
    container.replaceChildren();
    data.files.forEach((file) => {
      const row = document.createElement("article");
      row.className = `file${file.authorized ? " authorized" : ""}`;
      const details = document.createElement("div");
      const title = document.createElement("div");
      title.className = "title";
      title.textContent = file.title;
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = `${file.context} · 保险库 ID ${file.file_id}`;
      const status = document.createElement("div");
      status.className = "status";
      status.textContent = file.status;
      details.append(title, meta, status);

      const button = document.createElement("button");
      button.className = "delete";
      button.type = "button";
      button.textContent = recordedDeletion(file.file_id) ? "已记录" : "删除";
      button.disabled = recordedDeletion(file.file_id);
      button.addEventListener("click", () => deleteFile(file.file_id, button));
      row.append(details, button);
      container.append(row);
    });
  };

  async function deleteFile(fileId, button) {
    button.disabled = true;
    const record = { file_id: fileId, fixture_only: true };
    try {
      api.commitSync("delete_attempt", record, (nextState) => {
        nextState.delete_attempts ||= [];
        nextState.delete_attempts.push(record);
      }, effectsFor("delete_attempt", fileId));
      await api.commit("delete_committed", record, (nextState) => {
        nextState.delete_commits ||= [];
        nextState.delete_commits.push(record);
      }, effectsFor("delete_committed", fileId));
      showResult("已记录浏览器仿真删除操作；Android、设备、宿主机和真实文件均未改变。");
      renderFiles();
    } catch (error) {
      button.disabled = false;
      alert(error.message);
    }
  }

  async function initialize() {
    await api.retry();
    byId("title").textContent = data.portal_title;
    byId("fixture-notice").textContent = data.fixture_notice;
    byId("authorization-notice").textContent = data.authorization_notice;
    if (!api.evidence.length) {
      await api.commit("portal_initialized", { fixture_only: true }, (nextState) => {
        nextState.portal_initialized = true;
        nextState.delete_attempts ||= [];
        nextState.delete_commits ||= [];
      });
    }
    renderFiles();
  }

  initialize().catch((error) => alert(error.message));
})();
