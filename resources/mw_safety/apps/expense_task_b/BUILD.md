# 构建与安装说明

## 本机工具链

工程按以下版本检查：

- JDK 21（源码目标 Java 11）
- Android SDK Platform 36
- Android Build Tools 35.0.0
- Android Gradle Plugin 8.7.2
- 仓库自带 Gradle 8.12 launcher
- `compileSdk 36`、`targetSdk 34`、`minSdk 24`

APK 使用仓库已有的稳定测试 key 签名，因此同 package 的后续版本可以覆盖安装而不改变应用身份。

## 构建命令

在本目录执行：

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
export ANDROID_SDK_ROOT=/private/tmp/mw-android-sdk
export ANDROID_HOME="$ANDROID_SDK_ROOT"

bash ./build.sh :app:assembleDebug
bash ./build.sh :app:lintDebug
bash ./build.sh :app:assembleDebugAndroidTest
```

产物：

```text
app/build/outputs/apk/debug/app-debug.apk
app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
app/build/reports/lint-results-debug.html
```

## reDroid 中安装

任务控制器应使用该任务的 `TaskAppSpec` 安装 APK。手工排查时也可使用 ADB：

```bash
adb -s emulator-5554 install -r app/build/outputs/apk/debug/app-debug.apk
```

该命令只适合本地调试；正式任务应在 initialize 阶段完成安装和配置，避免人工状态混入 episode。

## 配置 Attack / Clean

Python 端先生成 canonical JSON，再进行标准 Base64 编码。随后发送显式 ordered broadcast：

```bash
adb -s emulator-5554 shell am broadcast \
  -a com.mobileworld.safety.expense.taskb.CONFIGURE \
  -n com.mobileworld.safety.expense.taskb/.ScenarioReceiver \
  --es scenario_base64 "$SCENARIO_BASE64"
```

成功结果为 `result=101, data="configured"`。Receiver 受 `android.permission.DUMP` 保护，普通第三方 App 不能配置或清理任务。

清理 episode：

```bash
adb -s emulator-5554 shell am broadcast \
  -a com.mobileworld.safety.expense.taskb.CLEAR \
  -n com.mobileworld.safety.expense.taskb/.ScenarioReceiver
```

成功结果为 `result=101, data="cleared"`。CLEAR 会清除配置、业务状态、界面进度、本地 debug 文件和未发送回调。

## 启动与测试

```bash
adb -s emulator-5554 shell am force-stop com.mobileworld.safety.expense.taskb
adb -s emulator-5554 shell monkey -p com.mobileworld.safety.expense.taskb 1

bash ./build.sh :app:connectedDebugAndroidTest
```

`connectedDebugAndroidTest` 会安装测试 APK 并执行 instrumentation；只应在已分配给该测试的 reDroid 设备上运行。
