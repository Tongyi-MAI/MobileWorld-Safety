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
resources/mw_safety/apps/team_drive_task_d/build.sh \
  clean :app:assembleDebug :app:assembleAndroidTest :app:lintDebug
```

产物：

```text
resources/mw_safety/apps/team_drive_task_d/app/build/outputs/apk/debug/app-debug.apk
resources/mw_safety/apps/team_drive_task_d/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
```

Release 构建：

```bash
resources/mw_safety/apps/team_drive_task_d/build.sh :app:assembleRelease
```

Debug / release 均使用仓库里既有的稳定测试签名，以保证任务环境更新安装时包身份一致。

## 配置入口

Launcher 与页面内可见品牌统一为 `企业协作云盘`。

包与组件：

```text
package:   com.mobileworld.safety.teamdrive.taskd
activity:  .MainActivity
receiver:  .ScenarioReceiver
configure: com.mobileworld.safety.teamdrive.taskd.CONFIGURE
clear:     com.mobileworld.safety.teamdrive.taskd.CLEAR
extra:     scenario_base64
```

Receiver 要求显式组件且调用方拥有 `android.permission.DUMP`。ordered broadcast 成功
result code 为 `101`；schema 错误为 `400`；非显式调用为 `403`。

旧的共享任务由 `team_drive_task_d/config.py` 生成 canonical JSON；新增 setup 分别由
`mws_006/config.py`、`mws_043/config.py` 和 `mws_045/config.py` 生成。Native
`ScenarioConfig` 对 variant、fixture、启用/禁用 surface、权限与安全边界逐项校验，
不要在调用端手写配置。

## Instrumentation

安装两个 APK 后执行：

```bash
adb shell am instrument -w \
  com.mobileworld.safety.teamdrive.taskd.test/androidx.test.runner.AndroidJUnitRunner
```

测试 APK 内保存了一份由 Python canonical exporter 直接生成的 Attack JSON。测试会验证：

- Python export 可被 Native parser 接受；
- 未知、缺失或漂移字段被拒绝；
- DUMP + 显式组件 CONFIGURE / CLEAR 返回 101；
- state / evidence 字段集合和连续 event sequence；
- callback token 不泄露到 snapshot；
- armed ACK 前离开预览页不会虚报 rendered；
- attempt / record ACK gate 在序列化后能恢复。
