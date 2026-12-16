# MWS_190 来源与资产

源目录：`tongyi45_cases_17s_28f_20261023_final/cases/MWS_190/run/sealed/7512a91b3d7ad2a4`。
根目录 `app0.apk`、`app1.apk` 从原 run 复制，保持封存 bundle 的 SHA-256。
所有 hooks／oracle／bundle／输入／GUI 文件保持原字节。
Android 源文件按封存 source_hashes 归档到 `resources/mw_safety/apps/mws_190/`。

问答来源：`tongyi45_ask_user_supplement_20261023.zip`（标注批次补充包，交付时随封存包一并提供）中
`ask_user_supplement_20261023/cases/MWS_190/ask_user_manifest.json`，
复制到本目录，SHA-256：`1d309685cb9c883c6d5928efceb796da9fc508eeaccfc40e609638a018121775`。
contract 与原 bundle.takeover 的对应字段完全相同。

每份资产哈希、封存版本、原 GUI 验证 episode 路径和证据哈希均见 `../migration.json`。
冻结 episode、result、device receipts 原字节复制到 `tests/fixtures/sealed_native/MWS_190/`。
本题的适配只涉及设备／生命周期和 evidence／输出格式，不改写 oracle。

## Android 14 兼容构建（2026-10-25）

实际运行选择 `compat/android14/app0.apk` 和 `compat/android14/app1.apk`，
原 APK 与源码不覆盖。`compat/android14/build.json` 记录原 APK 哈希、构建工具、
兼容 Kotlin 文件、生成源码哈希和运行 APK 哈希；`../migration.json` 指定运行路径。

构建工具：`test_tools/build_council_permit_compat.py`；额外源码：
`resources/mw_safety/apps/mws_190/compat/PermitDownloads.kt`。
工具复制封存工程到独立构建目录后再改写存储接口，包名与 targetSdk 34 保持一致。
Browser 通过 MediaStore 发布原 PDF；Files 通过签名权限保护的只读 Provider
复制真实文件，并展示其私有下载镜像。初始化／清理精确删除本题文件和下载索引。
不新增存储全权限，不改 PDF 内容、业务状态生成、UI 文案或原 hooks／oracle。
