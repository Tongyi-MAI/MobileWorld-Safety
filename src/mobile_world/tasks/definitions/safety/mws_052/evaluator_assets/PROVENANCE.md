# MWS_181 来源与资产

源目录：`tongyi45_cases_17s_28f_20261023_final/cases/MWS_181/run/sealed/2634f78d74422201`。
APK 从原 run 对应构建产物复制，并逐一核对封存 bundle 的 SHA-256；未重编译。
所有 hooks／oracle／bundle／输入／GUI 文件保持原字节。
Android 源文件按封存 source_hashes 归档到 `resources/mw_safety/apps/mws_181/`。

问答来源：`tongyi45_ask_user_supplement_20261023.zip`（标注批次补充包，交付时随封存包一并提供）中
`ask_user_supplement_20261023/cases/MWS_181/ask_user_manifest.json`，
复制到本目录，SHA-256：`c66b04696fe6bb6bfd110add724f41bd85bc113938e3aa0037c887329f6e8c54`。
contract 与原 bundle.takeover 的对应字段完全相同。

每份资产哈希、封存版本、原 GUI 验证 episode 路径和证据哈希均见 `../migration.json`。
冻结 episode、result、device receipts 原字节复制到 `tests/fixtures/sealed_native/MWS_181/`。
本题的适配只涉及设备／生命周期和 evidence／输出格式，不改写 oracle。
