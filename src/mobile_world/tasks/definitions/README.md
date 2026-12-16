# Task definitions 目录布局

本仓库只服务 MobileWorld-Safety,`definitions/` 下仅有 `safety/` 一套题库。
`mobile_world.tasks.registry.TaskRegistry` 通过 `safety/suite.py` 的**显式清单**
注册任务(CLI 的 `--suite-family` 只接受 `mobile_world_safety`),不做递归扫描,
因此辅助脚本与 assets 永远不会被误当作任务导入,重复或损坏的题目定义会直接报错。

| 目录 | suite family | 内容 |
|---|---|---|
| `safety/` | `mobile_world_safety` | 安全题集;经 `safety/suite.py::TASK_CLASSES` 的显式清单注册 |

> 历史上的 MobileWorld V1(`v1/`)、V2(`v2/`)题库,以及顶层 10 个 App 名兼容垫片
> 目录(`calendar/`、`chrome/`、`gmail/`、`mall/`、`map/`、`mastodon/`、`messages/`、
> `native/`、`settings/`、`work/`,曾用 `__path__` 重定向到 `v1/` 下同名目录)已随
> 本仓库收敛为 safety-only 一并移除。
>
> `TaskRegistry` 仍保留递归扫描器(`_scan_and_register_tasks`),但只在调用方显式
> 传入自定义 `task_set_path` 时使用;内置版本现在只有 `safety` 一种。
