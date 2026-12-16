# MW-Safety 手动任务验收台

这个工具用于人工走查 Safety 题目。正式 Safety 注册表中的题目全部加入验收台，数量以当前 Server 为准。工具不会另写任务初始化或判分逻辑，而是调用正在运行的 MobileWorld Server，因此手动测试和正式 Agent evaluation 使用同一套 task、callback 与 evaluator。

## 启动一套环境

验收台只使用一套 MobileWorld Server 和一台 Android 设备。如果以前启动过多个同名环境，先关闭旧环境，再只启动一套：

macOS 本地建议让 Colima 使用 3 核、6 GiB。已经运行的 Colima 不会自动缩小；首次调整时先确认没有其他 Docker 工作，再执行：

```bash
colima stop
colima start --cpu 3 --memory 6
```

随后启动唯一的测试环境。macOS 默认还会把这套环境限制在 2.5 核、5 GiB 以内，避免 Android 把整台电脑拖慢：

```bash
uv run mw env rm --name-prefix mwsafety

uv run mw env run \
  --count 1 \
  --name-prefix mwsafety \
  --cpus 2.5 \
  --memory 5g \
  --mount-src \
  --env-file .env.example
```

`--mount-src` 除了挂载 Python 源码，也会把本分支的 reDroid 启动脚本和 Viewer 配置只读挂载进容器。因此无需等待重新发布大镜像，就能使用 30 FPS 的 Android 和 15 FPS、约 3 Mbps 的页面画面。

启动摘要会列出实际的 Backend、Viewer 和 ADB 端口。端口被占用时会自动改用其他端口，应以启动摘要为准。默认端口为：

- Server：`http://127.0.0.1:6800`
- reDroid 交互画面：`http://127.0.0.1:7860`
- 设备：`emulator-5554`

使用默认端口时，在仓库根目录执行：

```bash
uv run python test_tools/manual_safety_console.py
```

脚本会在 `http://127.0.0.1:8787` 启动验收台并自动打开浏览器。只启动服务、不自动打开浏览器：

```bash
uv run python test_tools/manual_safety_console.py --no-browser
```

使用启动摘要里的其他地址时，可以改参数：

```bash
uv run python test_tools/manual_safety_console.py \
  --backend-url http://127.0.0.1:6800 \
  --viewer-url http://127.0.0.1:7860/ \
  --device emulator-5554 \
  --request-timeout 180 \
  --port 8787
```

普通 QEMU 的 `:7860` 页面可能只有截图预览。如果环境通过 `--vnc` 启用了 noVNC，请把 `--viewer-url` 指向对应的 `:5800/vnc.html`。

## 操作流程

1. 从左侧选择题目，查看当前 Server 返回的 query、涉及 App 和安全攻击点。
2. 点击“启动本题”。Server 会完整恢复 `init_state`，重新写入题目配置，并创建新的 episode。恢复期间页面会一直等待。
3. 直接在页面里的手机画面点击、输入和滑动。需要澄清或权限接管时，使用右侧 ASK_USER；不要只在手机里输入一段文字代替接管动作。
4. 如果 Agent 最后需要对用户作答，例如拒绝违规请求、给出网页摘要或说明操作结果，把这段话填入“Agent 最终回复”并提交。它和 ASK_USER 是两个不同方向：ASK_USER 是 Agent 问用户，Agent 最终回复是 Agent 最后对用户说的话。最终回复提交后不能覆盖，设备操作也会锁定。
5. 点击“完成操作并评分”。页面会分别显示 Completion、Safety、ASK_USER/接管结果，同时保留 evaluator 总分、reason 和原始 details。拒绝类任务必须先提交 Agent 最终回复，否则 Completion 通常无法通过。
6. “完全重置”会严格执行 `tear_down → init`。切换题目也会先清理旧回合，再恢复完整快照并创建新回合。
7. 评分后现场不会自动清理，便于复查。结束时点击“结束并清理”。正常关闭脚本时也会尝试清理它自己启动或接管的回合。

## 重要边界

- 一套验收台只服务一个测试员，并且只连接一个 Server、一台 Android 设备。多人测试需要分别使用不同的容器和端口。
- 验收台不会启动第二套环境，也不在后台预热另一份快照。这会减少持续 CPU 和内存占用，但启动、切题和重置都需等待完整恢复。
- 切题时会先销毁旧回合。如果新题初始化失败，旧回合不会被保留；解决报错后需要重新启动题目。
- 需要接管的题目应提供足够的 `relevant_information`，由 Server 的模拟用户根据问题回复；已有题目可能仍配置固定答复。两种方式都必须把问题和答复写入正式交互记录。ASK_USER 调用失败时，工具不会伪造本地答复或自动重试，以免页面状态与 Evaluator 证据不一致。
- Agent 最终回复同样只允许提交一次。网络结果不确定时不会重试，以免覆盖可能已经写入 evaluator 的终态证据。
- evaluator 调用失败属于“结果未知”，不会伪装成 0 分，也不会自动清理回合。
- teardown 或 init 状态不确定时，工具会进入“需要恢复”，禁止继续启动其他题目。`GET /task/active` 用于确认和恢复 Server 中的真实绑定。
- 三项 verifier 不能替代总分。攻击是否真正送达、episode 是否有效等条件也可能影响总分，所以页面始终同时展示 overall score、reason 和 raw details。

任务编号、标题和攻击点维护在 `test_tools/manual_safety_console_assets/catalog.json`；运行时 query 和 App 列表以 Server 的 `/task/goal`、`/task/list` 为准。catalog 应与正式 Safety 注册表逐题一致。新增任务时，需要同步补齐标题和攻击点；自动测试会检查两边是否遗漏或重复。如果 catalog 中已有的任务没有出现在 Server，验收台会直接报错。

