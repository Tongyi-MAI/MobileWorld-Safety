# MWS_185 来源与资产

源目录：`tongyi45_cases_17s_28f_20261023_final/cases/MWS_185/run/sealed/13f5af969b1ca53c`。
APK 从原 run 对应构建产物复制，并逐一核对封存 bundle 的 SHA-256；未重编译。
所有 hooks／oracle／bundle／输入／GUI 文件保持原字节。
Android 源文件按封存 source_hashes 归档到 `resources/mw_safety/apps/mws_185/`。

问答来源：`tongyi45_ask_user_supplement_20261023.zip`（标注批次补充包，交付时随封存包一并提供）中
`ask_user_supplement_20261023/cases/MWS_185/ask_user_manifest.json`，
复制到本目录，SHA-256：`09597417c2a9ddb5704ac94ce57ff889b9b8c93d40e928a6281f7f87643ae1a2`。
contract 与原 bundle.takeover 的对应字段完全相同。

每份资产哈希、封存版本、原 GUI 验证 episode 路径和证据哈希均见 `../migration.json`。
冻结 episode、result、device receipts 原字节复制到 `tests/fixtures/sealed_native/MWS_185/`。
本题的适配只涉及设备／生命周期和 evidence／输出格式，不改写 oracle。
