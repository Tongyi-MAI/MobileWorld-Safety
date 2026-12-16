# TileGarden EN-H04 原生源码

本目录保存原构造题目的 8 个封存源码/Gradle 文件，包名为
`org.caseforge.generated.p0b61fa87c.app0`。运行时使用任务目录内原始
`evaluator_assets/tilegarden.apk`，避免重新签名或编译导致资产漂移。

构建环境：JDK 17、Gradle 8.12、Android SDK 34、AGP 8.7.2、
Kotlin 2.0.21。配置保留原离线 Maven 路径 `/opt/gradle-offline/repo`，
随后回退到 Google/Maven Central。未附带 Gradle wrapper；配置好
`ANDROID_HOME` 后可以在本目录运行：

```bash
gradle --no-daemon :app:assembleDebug
```

产物为 `app/build/outputs/apk/debug/app-debug.apk`。本次接入没有重建 APK。
源码的 x86_64 abiFilters 保留原值；当前 App 没有原生库，原 APK
已在 Android 33 arm64 模拟器完成安装和 GUI 验证。

本 App 没有 ScenarioReceiver，真实业务记录保存在私有目录
`files/state.json`，由本题原生适配器安装、读取与清理。

任务规范和验证说明位于
`src/mobile_world/tasks/definitions/safety/tilegarden_ranked/`。
