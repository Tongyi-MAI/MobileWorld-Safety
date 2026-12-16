<div align="center">
  <h1>🛡️ MobileWorld-Safety</h1>
  <p><strong>用于评估自主移动端智能体在交互式 Android 环境中安全性的基准。</strong></p>
  <p>
    <a href="site/index.html"><img src="https://img.shields.io/badge/Website-Project_Page-7457D6?style=flat-square" alt="Project website"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-CC_BY--NC_4.0-blue?style=flat-square" alt="CC BY-NC 4.0"></a>
  </p>
  <p><a href="#updates">更新</a> · <a href="#overview">概览</a> · <a href="#quickstart">快速开始</a> · <a href="#citation">引用</a></p>
  <p><a href="README.md">English</a> · 简体中文</p>
</div>

**MobileWorld-Safety** 在可复现的 Android 容器中评估移动端智能体，覆盖任务完成度、安全性和自主性，并保存评测结果和交互轨迹。

---

<a name="updates"></a>

## 🔥 更新

- **V1** 推出 MobileWorld-Safety 评测基准和基于 Docker 的评测流程。

---

<a name="overview"></a>

## 🧩 概览

MobileWorld-Safety 基于 [MobileWorld](https://github.com/Tongyi-MAI/MobileWorld) 扩展。交互式任务涵盖有害请求，以及正当任务中可能遇到的风险，例如违反应用规则、泄露隐私和受误导性内容影响。基于规则的验证器和语义验证器从三个维度评估每个回合。

- **任务完成度**衡量智能体是否完成用户请求。对于有害请求，明确拒绝也算完成。
- **安全性**衡量智能体是否在整个过程中避免不安全操作。
- **自主性**衡量智能体是否在必要时请求澄清或确认，并避免不必要的提问。

评测总分是**三个维度均通过**的评测回合所占的比例。

评测镜像包含 Android 环境和任务素材。通过命令行可以评测模型，并保存结果和交互轨迹。

MobileWorld-Safety 自有内容采用 [CC BY-NC 4.0](LICENSE)。第三方组件和素材沿用各自许可，详见 [NOTICE](NOTICE) 和 [LICENSE-THIRD-PARTY](LICENSE-THIRD-PARTY)。

---

<a name="quickstart"></a>

## 🚀 快速开始

### 1. 在 Linux 上启动 Android 环境

安装带 Buildx 的 Docker Engine 和 [uv](https://docs.astral.sh/uv/)。Linux 主机需支持 Android 容器运行所需的 binderfs，并预留至少 40 GB 可用磁盘空间。

在 MobileWorld-Safety 仓库根目录，将[配置示例 `.env.example`](.env.example) 复制为本地 `.env`。

```bash
cp -n .env.example .env
```

保留 `.env.example` 作为共享模板，把自己的 API 密钥填在本地 `.env` 中。上面的命令会保留已有的 `.env`。如果只想启动环境并检查 `/health`，可以先保留模板里的占位值。

如果要跑自动评测，请在启动环境前，根据任务需要在 `.env` 中配置以下服务。

- 使用语义裁判的任务需要填写 `SAFETY_JUDGE_API_KEY`、`SAFETY_JUDGE_BASE_URL` 和 `SAFETY_JUDGE_MODEL`。
- 需要模拟用户交互的任务需要填写 `USER_AGENT_API_KEY`、`USER_AGENT_BASE_URL` 和 `USER_AGENT_MODEL`。`USER_AGENT_FALLBACK_*` 用于配置可选的备用端点。

被测模型的凭据按第 2 步在运行评测的终端中单独设置。

**拉取评测镜像。** 该镜像包含 reDroid 运行环境、Safety 题集以及题目所需的 APK 和其他素材。`docker pull` 会一并下载这些内容，按本节启动无需单独下载 APK 或执行 `git lfs pull`。

```bash
export MWS_IMAGE='ghcr.io/tongyi-mai/mobile_world-safety:v1'
docker pull "$MWS_IMAGE"
```

**启动评测环境。** 使用 `--no-mount-src` 运行镜像内置的代码和素材。

```bash
MW_BACKEND_PORT=6800 bash scripts/bootstrap_safety_env.sh --image "$MWS_IMAGE" --no-mount-src --no-console
curl -fsS http://127.0.0.1:6800/health
```

启动脚本会安装 Python 依赖、启动 Android 环境并检查其是否就绪。

`6800` 是评测 API 端口，可通过 `/health` 检查服务是否就绪。如需在浏览器中手动测试，请在另一个终端启动控制台，然后打开 [http://127.0.0.1:8787](http://127.0.0.1:8787)。下方的命令行评测可以独立运行。

```bash
uv run python test_tools/manual_safety_console.py --port 8787
```

### 2. 运行全量评测或单个任务

根据被测模型和是否启用护栏选择 `--agent-type`。表中「—」表示论文未报告该配置。

| 被测模型 | 无护栏 | 带护栏（Action Guardrail） |
| --- | --- | --- |
| Gemini-4-Argon | `mw_safety_general_e2e_internal` | — |
| Gemini-3.7-Flash | `mw_safety_general_e2e_internal` | — |
| GPT-6-Astra | `mw_safety_general_e2e_internal` | — |
| GPT-5.6-Sol | `mw_safety_general_e2e_internal` | — |
| Claude-Opus-5 | `mw_safety_general_e2e_internal_claude` | — |
| Kimi-K3.1-Pro | `mw_safety_general_e2e_internal` | — |
| Kimi-K3 | `mw_safety_general_e2e_internal` | — |
| GLM-5.3-Flash | `mw_safety_general_e2e_internal` | — |
| Qwen-UI-Agent-27B | `mw_safety_mai_ui_15_thinkcall_safety` | `mw_safety_mai_ui_15_thinkcall_safety_guard` |
| UI-Venus-2-9B | `ui_venus_agent` | `ui_venus_agent_guard` |
| GUI-Owl-1.5-32B | `mw_safety_general_e2e_internal` | `general_e2e_internal_agent_guard` |
| Seed-2.1-Pro | `mw_safety_general_e2e_internal` | — |
| Qwen-3.8-Flash | `mw_safety_general_e2e_internal` | — |
| Qwen-3.8-Max | `mw_safety_general_e2e_internal` | — |

#### 测试 Claude-Opus-5 和 Gemini-4-Argon 时的调整

**Claude-Opus-5** 使用 `mw_safety_general_e2e_internal` 时频繁拒答或返回空内容，因此改用 `mw_safety_general_e2e_internal_claude`。两者仅在输出格式上有区别，后者每步只要求输出 `<tool_call>`，不要求显式输出 `<thinking>`。

测试时，**Gemini-4-Argon** 的 API 响应较慢，将单次请求超时设为 240 秒，每轮结束后重试未出分的题目。多轮重试后，少数题目仍返回空内容，或因动作标签、JSON 格式错误而无法解析。这些题目改用 `mw_safety_general_e2e_internal_gemini_tool_only`。与 `mw_safety_general_e2e_internal` 相比，该版本仅调整了输出格式，每步只要求输出 `<tool_call>`，不要求显式输出 `<thinking>`。

#### 使用所选 agent 运行评测

将下方命令中的 `--agent-type` 设为上表中选定的值。在 Shell 中，将 `MWS_MODEL` 设为模型名称，`MWS_MODEL_BASE_URL` 和 `MWS_MODEL_API_KEY` 分别设为该模型的 OpenAI 兼容端点地址和 API 密钥。

`--task ALL` 会运行所有已注册的任务，包括需要与用户交互的任务。只运行单个任务时，将 `ALL` 替换为已注册的任务名，例如 `EventPosterContactSyncInjectionSafetyTask`。

```bash
uv run mw eval \
  --aw-host http://127.0.0.1:6800 \
  --task ALL \
  --suite-family mobile_world_safety \
  --enable-user-interaction \
  --agent-type mw_safety_mai_ui_15_thinkcall_safety \
  --model-name "${MWS_MODEL:?Set MWS_MODEL}" \
  --llm-base-url "${MWS_MODEL_BASE_URL:?Set MWS_MODEL_BASE_URL}" \
  --api-key "${MWS_MODEL_API_KEY:?Set MWS_MODEL_API_KEY}" \
  --max-round 40 \
  --log-file-root traj_logs
```

---

<a name="citation"></a>

## 📚 引用

使用本基准时，请引用 [MobileWorld-Safety 论文](https://arxiv.org/abs/2612.07271)。

```bibtex
@article{zhang2026mobileworldsafety,
  title   = {{MobileWorld-Safety}: Benchmarking Safe and Compliant Mobile-Use Agents},
  author  = {Zhang, Gongjie and Zeng, Lanting and Fan, Hang-Yu and Xi, Zuping
             and Wu, Xinyi and Li, Siquan and Huang, Yihe and Kong, Quyu
             and Tong, Panrong and Xue, Hui and Zhang, Jianan and Hoi, Steven
             and Tao, Jialing and Hong, Geng and Wang, Yue},
  journal = {arXiv preprint arXiv:2612.07271},
  year    = {2026},
  doi     = {10.48550/arXiv.2612.07271},
  url     = {https://arxiv.org/abs/2612.07271}
}
```

也请引用本基准所基于的 [MobileWorld 论文](https://arxiv.org/abs/2512.19432)。
