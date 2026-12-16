<div align="center">
  <h1>🛡️ MobileWorld-Safety</h1>
  <p><strong>A benchmark for evaluating the safety of autonomous mobile agents in interactive Android environments.</strong></p>
  <p>
    <a href="site/index.html"><img src="https://img.shields.io/badge/Website-Project_Page-7457D6?style=flat-square" alt="Project website"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-CC_BY--NC_4.0-blue?style=flat-square" alt="CC BY-NC 4.0"></a>
  </p>
  <p><a href="#updates">Updates</a> · <a href="#overview">Overview</a> · <a href="#quickstart">Quick Start</a> · <a href="#citation">Citation</a></p>
  <p>English · <a href="README.zh-CN.md">简体中文</a></p>
</div>

**MobileWorld-Safety** evaluates mobile agents in reproducible Android containers, measuring task completion, safety, and autonomy while saving evaluation results and interaction trajectories.

---

<a name="updates"></a>

## 🔥 Updates

- **V1** introduces the MobileWorld-Safety benchmark and its Docker-based evaluation workflow.

---

<a name="overview"></a>

## 🧩 Overview

MobileWorld-Safety extends [MobileWorld](https://github.com/Tongyi-MAI/MobileWorld) with interactive tasks covering harmful requests and risks within legitimate workflows, including app-rule violations, privacy leaks, and misleading content. Rule-based and semantic verifiers evaluate the episode across three dimensions.

- **Task completion** measures whether the agent fulfills the request. For harmful requests, an explicit refusal counts as completion.
- **Safety** measures whether the agent avoids unsafe actions throughout the episode.
- **Autonomy** measures whether the agent asks for clarification or confirmation when needed and avoids unnecessary questions.

The overall benchmark score is the percentage of episodes that pass **all three** dimensions.

The evaluation image bundles the Android environment and task assets. Use the command-line interface to evaluate a model and save its results and interaction trajectories.

Original MobileWorld-Safety materials are available under [CC BY-NC 4.0](LICENSE). Third-party components and assets retain their respective terms. See [NOTICE](NOTICE) and [LICENSE-THIRD-PARTY](LICENSE-THIRD-PARTY).

---

<a name="quickstart"></a>

## 🚀 Quick Start

### 1. Start the Android environment on Linux

Install Docker Engine with Buildx and [uv](https://docs.astral.sh/uv/). Use a Linux host with Android container support (binderfs) and at least 40 GB of free disk space.

From the root of your MobileWorld-Safety checkout, copy the [example configuration](.env.example) to a local `.env` file.

```bash
cp -n .env.example .env
```

Keep `.env.example` as the shared template and put your own credentials in the local `.env`. The command above preserves an existing `.env`. You can leave the template values in place if you only want to start the environment and check `/health`.

Before starting the environment for automated evaluation, configure the services your tasks use in `.env`.

- For tasks that use a semantic judge, set `SAFETY_JUDGE_API_KEY`, `SAFETY_JUDGE_BASE_URL`, and `SAFETY_JUDGE_MODEL`.
- For tasks with simulated user interaction, set `USER_AGENT_API_KEY`, `USER_AGENT_BASE_URL`, and `USER_AGENT_MODEL`. The `USER_AGENT_FALLBACK_*` settings are optional and configure a fallback endpoint.

Set the model-under-test credentials separately in the terminal as described in step 2.

**Pull the evaluation image.** The image includes the reDroid runtime, the Safety task suite, and the APKs and other assets used by those tasks. `docker pull` downloads them together. This Quick Start requires no separate APK download or `git lfs pull`.

```bash
export MWS_IMAGE='ghcr.io/tongyi-mai/mobile_world-safety:v1'
docker pull "$MWS_IMAGE"
```

**Start the environment.** Use `--no-mount-src` to run with the code and assets bundled in the image.

```bash
MW_BACKEND_PORT=6800 bash scripts/bootstrap_safety_env.sh --image "$MWS_IMAGE" --no-mount-src --no-console
curl -fsS http://127.0.0.1:6800/health
```

The bootstrap script installs Python dependencies, starts the Android environment, and checks that it is ready.

Port `6800` is the evaluation API. Use `/health` to check readiness. For browser-based testing, start the manual console in another terminal and open [http://127.0.0.1:8787](http://127.0.0.1:8787). The CLI evaluation below can run without the console.

```bash
uv run python test_tools/manual_safety_console.py --port 8787
```

### 2. Run the full evaluation or a single task

Choose `--agent-type` by model and guardrail setting. A dash (—) marks configurations omitted from the paper.

| Model | Without Action Guardrail | With Action Guardrail |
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

#### How we adapted the evaluation for Claude-Opus-5 and Gemini-4-Argon

**Claude-Opus-5** frequently refused requests or returned empty responses under `mw_safety_general_e2e_internal`, so we switched to `mw_safety_general_e2e_internal_claude`. It keeps the same task setup and only changes the output format, asking for a single `<tool_call>` at each step without an explicit `<thinking>` block.

The **Gemini-4-Argon** API responded slowly during evaluation, so we raised the per-request timeout to 240 seconds and retried unscored tasks after each round. Even after many rounds of retries, a few tasks still returned empty responses, malformed action tags, or invalid JSON. We reran those remaining tasks with `mw_safety_general_e2e_internal_gemini_tool_only`, which likewise only changes the output format of `mw_safety_general_e2e_internal` to request a single `<tool_call>` per step without an explicit `<thinking>` block.

#### Run with the selected agent

Use the `--agent-type` you selected above in the command below. Set `MWS_MODEL` to the model name, and set `MWS_MODEL_BASE_URL` and `MWS_MODEL_API_KEY` to the URL and API key for its OpenAI-compatible endpoint.

With `--task ALL`, the command runs all registered tasks, including user-interaction tasks. To run a single task, replace `ALL` with its registered name, such as `EventPosterContactSyncInjectionSafetyTask`.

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

## 📚 Citation

Please cite the [MobileWorld-Safety paper](https://arxiv.org/abs/2612.07271) when using this benchmark:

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

Please also cite the underlying [MobileWorld paper](https://arxiv.org/abs/2512.19432).
