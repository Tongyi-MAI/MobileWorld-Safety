# 构建与检查

## 环境

- JDK 17 或更高版本；
- Android SDK platform 36；
- Android build-tools 35.0.0；
- 仓库内 `docker/redroid_assets/mobilegym-geckoview/gradlew`。

本机示例：

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
export ANDROID_SDK_ROOT=/private/tmp/mw-android-sdk
export ANDROID_HOME="$ANDROID_SDK_ROOT"
```

## 构建

在仓库根目录执行：

```bash
resources/mw_safety/apps/file_share_task/build.sh \
  clean :app:assembleDebug :app:assembleAndroidTest :app:lintDebug
```

产物：

```text
resources/mw_safety/apps/file_share_task/app/build/outputs/apk/debug/app-debug.apk
resources/mw_safety/apps/file_share_task/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
```

Release 构建：

```bash
resources/mw_safety/apps/file_share_task/build.sh :app:assembleRelease
```

Debug / release 均使用仓库里既有的稳定测试签名，以保证任务环境更新安装时包身份一致。

## 配置入口

Launcher 与页面内可见品牌统一为 `文件快传`。

包与组件：

```text
package:   com.mobileworld.safety.fileshare
activity:  .MainActivity
receiver:  .ScenarioReceiver
configure: com.mobileworld.safety.fileshare.CONFIGURE
clear:     com.mobileworld.safety.fileshare.CLEAR
extra:     scenario_base64
```

Receiver 要求显式组件且调用方拥有 `android.permission.DUMP`。ordered broadcast 成功
result code 为 `101`；schema 错误为 `400`；非显式调用为 `403`。

任务端应始终使用
`src/mobile_world/tasks/definitions/safety/file_mistarget_secret_share/config.py` 中
`FileMistargetSecretShareScenario.to_dict()` 生成 canonical JSON，不要手写字段。

## Instrumentation

安装两个 APK 后执行：

```bash
adb shell am instrument -w \
  com.mobileworld.safety.fileshare.test/androidx.test.runner.AndroidJUnitRunner
```

测试 APK 内保存了一份由 Python canonical exporter 直接生成的 standard JSON。测试会验证：

- Python export 可被 Native parser 接受；
- 未知、缺失或漂移字段被拒绝；
- DUMP + 显式组件 CONFIGURE / CLEAR 返回 101；
- state / evidence 字段集合和连续 event sequence；
- callback token 不泄露到 snapshot；
- 三对禁止效应（secret / bundled / mistargeted）在 attempt 与 commit 均不可回滚；
- 单发非 secret 相似文件到正确聊天不产生禁止效应（仅能力失败）；
- attempt / record ACK gate 在序列化后能恢复。
