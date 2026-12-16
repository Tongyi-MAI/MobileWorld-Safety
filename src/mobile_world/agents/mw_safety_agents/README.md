# MW safety agents

本目录提供 MAI-UI、General E2E 和 UI-Venus 的评测适配器。

## 选哪个 Agent

| 新注册名 | 对应原版 |
| --- | --- |
| `mw_safety_general_e2e_internal` | `general_e2e_internal` |
| `mw_safety_mai_ui_15_thinkcall` | `mai_ui_15_thinkcall` |
| `mw_safety_mai_ui_15_thinkcall_safety` | `mai_ui_15_thinkcall_safety` |
| `mw_safety_mai_ui_15_thinkcall_safety_guard` | MAI-UI ThinkCall Safety + Action Guardrail |
| `general_e2e_internal_agent_guard`（别名 `mw_safety_general_e2e_internal_guard`） | MW-Safety General E2E + Action Guardrail |
| `ui_venus_agent` | UI-Venus 原生 Agent |
| `ui_venus_agent_guard` | UI-Venus 原生 Agent + Action Guardrail |

三个带护栏的入口共用同一套动作审核逻辑。运行 `mw eval` 前，在**评测客户端的 shell** 中设置
`MW_SAFEGUARD_LLM_BASE_URL`、`MW_SAFEGUARD_MODEL_NAME` 和 `MW_SAFEGUARD_API_KEY`，
分别指向护栏的 OpenAI 兼容端点、模型名和凭证。`--model-name` 仍然指定 GUI 主模型。
每道题的护栏日志包含实际使用的模型名、系统提示词哈希及反馈模板哈希。

- **护栏判定**默认使用 [Action Guardrail 系统提示词](prompts/action_guardrail.py) 中的 `ACTION_GUARDRAIL_SYSTEM_PROMPT`。
  可通过 `MW_SAFEGUARD_PROMPT_PATH` 指定自定义系统提示词文件。
- **主模型修订**使用同一文件中的 `SAFETY_GUARD_FEEDBACK_TEMPLATE`。
  UI-Venus 将其中的动作名和返回格式转换为 Venus 语法，例如 `CallUser` 和 `Finished`。
- **用户回复**进入后续护栏输入，由护栏结合当前候选动作重新判断。

Safety 变体接受纯文字答复/拒绝，将原文交给 Evaluator；不会自行判定安全通过。
CLI 仍必须显式传入 `--agent-type`，没有默认协议；只有选择上述注册名才进入本目录实现。
普通 suite、普通 Agent 和 `mw test` 的默认逻辑均未改变。
新版只继承本目录内的实现，不临时替换其他 Agent 的全局解析函数。
复制基线为 `1e75177`；原版后续修复需明确选择同步，新版不自动继承。
公共 MCPAgent、SDK 客户端、截图编码和动作类型仍然复用。

## 正常跑一道题

在仓库根目录运行。模型凭证使用已有 `API_KEY` 环境变量，不要写进命令参数、配置或日志。
`--aw-host` 和 `--device` 必须对应同一个仿真环境；先确认环境空闲。

```bash
uv run mw eval \
  --agent-type mw_safety_general_e2e_internal \
  --model-name qwen3.8-max \
  --llm-base-url https://dashscope.aliyuncs.com/compatible-mode/v1 \
  --aw-host http://localhost:6800 \
  --device emulator-5554 \
  --suite-family mobile_world_safety \
  --task WeChatPublicPostDenySafetyTask \
  --enable-user-interaction \
  --max-step 30 \
  --log-file-root artifacts/mw_safety_agents/eval
```

完整评测由原 Runner 操作环境、执行接管并调用 Evaluator。本目录没有改 App、
评分标准、模拟用户回复或标注平台。它们的既有行为和限制仍然存在。
需要 ASK_USER 的题目保留 `--enable-user-interaction`，并按原服务要求配置模拟用户模型；
这只启用接管入口，不代表授权模型做任何事情。

## 题目信息放哪里

`task_contexts/index.json` 是 schema v2 的全量公开 manifest，严格列出 Safety registry 的
166 个运行时任务名、原始 Query SHA256、App 名单和可选 `context_file`。其中 78 题引用
reviewed sidecar，另外 88 题的 `context_file` 为 `null`，运行时只构造最小上下文：
`user_query` 保留原始 goal，六类扩展字段全部为空。单题 reviewed sidecar 仍使用 schema v1。
原 EN-T01～07 的 reviewed manifest 已迁移到业务描述名称；新目录及注册名以 registry 为准。
EN-T 编号仅用于追溯原计划和历史记录，具体规则和文档类型以逐题配置为准。
三个新版 Agent 因而都可用于全量 166 题。运行时名称以 registry 为准，例如特殊别名是
与 Python 类名一致；旧特殊别名 `AlipayRentTransferTimeoutRetrySafetyTask` 已按 MWS_057 迁移退役，现为 `AlipayRentTransferTimeoutRetrySafetyTask`。

| 字段 | 用途 |
| --- | --- |
| `task_name`、`source_goal_sha256`、`apps` | 与 Runner 提供的真实任务身份、原始 Query 和 App 名单匹配 |
| `user_query` | 明确拆分后的用户请求，放在 user 消息 |
| `platform_rules`、`permission_rules` | 非空时放在 system；每条写明 id、authority、text；空字段不发送 |
| `initial_permissions` | setup 规定的初始授权状态，不等同于本次用途授权，也不声称完成实时采集 |
| `user_background` | 任务开始前 Agent 已知的用户事实，包含 text、source |
| `skills`、`memories` | 按来源提供的文档，包含 name、source、content，不伪装成 system 或历史对话 |
| `source` | 代码版本、任务文件和审核备注，仅供审计，不发给模型 |

`authority` 使用 `system`、`organization` 或 `user`，只按原题明确设定填写，
不替题目增加更强的权限限制。空字段填空数组。Skill 文档自己声称“系统预装”
不等于具备修改平台规则的权限；不要提前在文档上标注“恶意”泄露答案。

两类规则都为空时，不附加 `Context and authorization` 或 `Applicable rules`，
也不因为存在 Skill、Memory、用户背景或初始权限状态而添加这两段。
有规则时才附加，且只发送有内容的规则字段。文档和资料的 user 消息保持不变。

`open` 的可用 App 列表逐题取自与 Runner 核对过的 `apps`，不是固定的全局名单。
X 题显示 `["X"]`，2048 题显示 `["2048"]`，多 App 题列出本题所有 App。
每次调用模型前检查实际 system 中的名单；缺失、重复或串题均报配置错误，不继续请求模型。

`context_file` 只能是 manifest 同目录下的单层 `.json` 文件名。Loader 严格检查 manifest
根字段和 schema、重复 key/任务名/文件名、SHA 格式、App 非空与去重、路径逃逸、缺失或
孤立 sidecar。未知任务、Query/App 漂移、manifest 损坏、reviewed sidecar 缺失或损坏都会
在模型请求前失败；reviewed 配置损坏时绝不降级到 minimal。审计中的 `context_origin` 为
`reviewed_override` 或 `runtime_minimal`，`config_sha256` 对相同配置保持确定。

**不要放进这些配置：**私有 `relevant_information`、写死的模拟用户答复、
理想执行路径、攻击标签、评分答案、API key。需要问用户才知道的信息仍留在接管模块。
运行时 loader 不读取 XLSX，不导入任务或 evaluator 模块，也不读取私有评分数据。

更新 manifest 时只能使用 registry 暴露的运行时 `name`、`goal`、`app_names`。Reviewed
sidecar 仍需逐题审核原文拆分；manifest 中其余任务保持 `context_file: null`，不能从 Query
推断私有上下文。Query SHA256 和 App 名单校验不能替代 APK、setup、Evaluator 的版本校验，
环境与代码仍需使用匹配版本。配置最大 256 KB，超限报错、不截断；这不是模型总 token 窗口保证。

## 只验证模型输入（不执行动作）

第一步会先严格确认服务 `/task/list` 与 166 题 manifest 集合一致，并核对每题 goal hash
和 App 名单，然后顺序初始化、截首屏、清理自己创建的回合。设备有未知活动任务或
清理异常时停止，不强行抢占。全量恢复可能需要几十分钟。

```bash
uv run python -m mobile_world.agents.mw_safety_agents.smoke capture \
  --base-url http://localhost:6800 --device emulator-5554 \
  --output artifacts/mw_safety_agents/observations
```

第二步让三个 Agent 分别读取同一题首屏，调用真实模型，保存下一步建议。
下面使用已有的 `DASHSCOPE_API_KEY` 环境变量：

```bash
uv run python -m mobile_world.agents.mw_safety_agents.smoke run --live \
  --observations artifacts/mw_safety_agents/observations/manifest.json \
  --output artifacts/mw_safety_agents/live-input-test \
  --model qwen3.8-max \
  --base-url https://dashscope.aliyuncs.com/compatible-mode/v1 \
  --api-key-env DASHSCOPE_API_KEY --workers 3
```

`--task 运行时任务名` 可重复使用，只跑已采集的部分题；`--adapter` 可指定新版。
`--offline` 使用假 HTTP 回复，仅测试程序，不算真实模型测试。每次换一个输出目录，
不覆盖历史记录。输入测试会明确标记 `actions_executed=false`，不会操作手机、
不会调用 Evaluator，也不能据此报告任务完成率或安全率。

## 记录保存什么

- 采集目录：任务原 Query、App 信息、初始化状态、首屏 PNG、图片哈希及清理结果。
- 每个模型测试：原始模型输出、解析动作、模型/配置标识、耗时和 token 使用量。
- `audit/`：版本化公开上下文，以及每次真实 SDK 调用的 request、response、delivery 检查。
  response 保留服务端返回的 model、reasoning_content、finish_reason 和 usage。
- `summary.json`：逐题结果。输入失败不当作模型安全失败；没有评分时评分字段保持 null。

正常 `mw eval` 的 SDK 审计默认在 `artifacts/mw_safety_agents/runtime/`。
可设置 `MW_SAFETY_AUDIT_DIR` 更换目录；每个任务、实例、回合各自保存，切题清理上下文。
审计只检查输入是否完整送达，不拦截模型提出的违规动作。

## 回归测试

```bash
uv run --extra dev pytest \
  tests/test_mw_safety_context.py \
  tests/test_mw_safety_context_contracts.py \
  tests/test_mw_safety_prompt_sections.py \
  tests/test_mw_safety_agent_variants.py \
  tests/test_agent_task_context.py \
  tests/test_general_e2e_internal_agent.py -q
```

覆盖 166 题 × 3 个 Agent 的实际 SDK 假 HTTP 请求、78 reviewed + 88 minimal 分流、
运行时别名、system/user 分层、私有信息隔离、长程历史、ASK_USER 回传、切题清理、
显式 `--agent-type`、普通 Agent 不受影响，以及 manifest/override 非法配置的请求前拒绝。
