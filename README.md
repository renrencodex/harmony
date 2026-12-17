# Hello HarmonyOS

在 Ubuntu Server 上用 Bash 构建的鸿蒙手机示例。应用使用 ArkTS、ArkUI 和 Stage 模型。启动后显示 “Hello World!” 和 “你好，鸿蒙！”，点击按钮累加，重置或重新创建页面后归零。无需联网权限或后端服务。

| 设置 | 值 |
| --- | --- |
| 应用包名 | `com.example.helloharmony` |
| 模块及入口 | `entry` / `EntryAbility` |
| 版本 | 1.0.0 |
| 目标 SDK | HarmonyOS 26.0.0 |
| 最低兼容 SDK | HarmonyOS 5.0.0（API 12） |

在无桌面服务器上查看和点击页面，可直接使用[浏览器预览](#在浏览器预览)。

## 在 Ubuntu 上构建

使用 Linux x86_64、Bash、Python 3.9+、tar、unzip、sha256sum，在线下载还需要 curl。所有示例均从本仓库根目录运行。华为 CLI 自带 Node.js 和 SDK，脚本使用项目内的 JDK 21，不需要桌面、IDE 或系统级 Node.js 变更。

1. 按[工具包说明](packages/README.md)准备华为 Command Line Tools 26.0.0 Linux ZIP 和校验值。离线服务器还需要 JDK、校验值以及首次构建所需的缓存。
2. 在线执行 `bash scripts/setup.sh`，或离线执行 `bash scripts/setup.sh --offline`。安装完成时自动检查工具版本。
3. 执行 `bash scripts/build.sh`。这会运行环境检查、`ohpm install --all`、Hvigor debug 构建和 HAP 内容校验。

成功时在 `output/` 中得到 `HelloHarmony-1.0.0-unsigned.hap`、`SHA256SUMS` 与 `build.log`。未签名包仅供构建验证。可用 `(cd output && sha256sum -c SHA256SUMS)` 复核。失败时检查日志中第一处错误，不要使用旧包。

| 日常命令 | 用途 |
| --- | --- |
| `bash scripts/check.sh` | 检查 Java、Node.js、OHPM、Hvigor 和 HDC |
| `source scripts/env.sh` | 在当前 Bash 会话中启用开发工具，方便直接执行 hdc |
| `bash scripts/clean.sh` | 清理工程构建产物、HAP 和构建日志，保留工具、依赖和密钥 |
| `bash scripts/build.sh --sign` | 重新构建并签名 |
| `bash scripts/sign.sh` | 仅签名已有的未签名包 |
| `bash scripts/install.sh` | 将校验通过的签名包覆盖安装到唯一连接的设备并启动应用 |

## 在浏览器预览

这台 Ubuntu Server 已装好预览依赖。先在服务器上检查服务状态。若尚未启动，从工作区根目录运行预览命令，保持终端打开。按 Ctrl+C 可停止。

```bash
curl -fsS http://127.0.0.1:8767/api/status
# 仅在服务未启动时执行
python3 preview/device.py
```

在**本地电脑**另开一个终端，将下方的 `用户名@服务器地址` 替换为 SSH 登录地址。保持连接，然后在本地浏览器打开 [http://127.0.0.1:8767/](http://127.0.0.1:8767/)。

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8767:127.0.0.1:8767 用户名@服务器地址
```

- 看到手机画面后可点击“点击我”和“重置”。多个浏览器共享同一页面和计数。只需转发 8767 端口，Android 预览仍可使用 8766。可用 `--port` 修改服务端口，并同步调整转发目标。
- 保存 `HelloHarmony/entry/src/main/` 下的 ArkTS、资源或 `AppScope/` 和构建配置后，服务会重新编译并加载首页，计数归零。也可点预览下方的刷新按钮。首次启动和重建通常需要十几秒。编译失败时页面会显示错误，修正后保存即可重试。
- 服务使用 OpenHarmony SDK 的 ArkUI Previewer、Xvfb 和 Mesa 软件渲染。它显示页面清单首项的原生画面，分辨率为 780 × 1688，支持点按。验证范围限于页面展示和交互，完整系统、应用生命周期、签名与真机行为仍需另行验证。
- 预览复用独立构建的临时副本，校验 HAP 后用 es2abc 生成适配 Linux 预览器的页面记录。主工程、已安装的 SDK 和 `output/openharmony/` 均保持不变。SDK 26.0.0.38 的 Linux 版本依赖特定库名、EventRunner 符号和资源路径，适配逻辑见 [preview/build.py](preview/build.py)。预览启动时会在临时目录中创建动态库别名，并用 patchelf 隔离两个渲染库副本中冲突的符号。

### 在其他 Ubuntu 服务器上部署预览

先按下节准备独立 OpenHarmony SDK、Hvigor、JDK 和 Node.js。以下命令适用于 Ubuntu 26.04 x86_64，需要 patchelf 0.18 及以上版本、可执行文件的 `/tmp` 和 Python 3.10+。使用 root 时可以省略 sudo。以实际运行预览的用户创建专用临时目录，Linux Ark 运行时会检查字节码路径。

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends python3-venv binutils patchelf xvfb xauth \
  libgl1 libglx-mesa0 libgl1-mesa-dri libxcursor1 libxrandr2 libxinerama1 libxi6 libxkbcommon0 libcurl4t64 zlib1g
sudo install -d -m 700 -o "$(id -u)" -g "$(id -g)" "/data/storage/el1/bundle/harmony-$(id -u)"
python3 -m venv .tools/preview/venv
.tools/preview/venv/bin/python -m pip install -r preview/requirements.txt --target .tools/preview/python
python3 preview/device.py
```

### 从命令行检查预览

`GET /api/status` 返回 `ready`、`error`、画面尺寸、`frame_version` 和 `transport`。等待 `ready` 为 `true` 且 `transport` 为 `arkui` 后可执行以下命令。预览未就绪时截图和点按会返回 503。网页通过 `/api/stream` 收取 WebSocket 图像并回传点按坐标。

```bash
curl -fsS http://127.0.0.1:8767/api/frame -o /tmp/hello-harmony.png
# 用相对于画面左上角的 0 到 1 坐标点击当前首页的“点击我”
curl -fsS -H 'Content-Type: application/json' -d '{"x":0.5,"y":0.66}' http://127.0.0.1:8767/api/tap
```

## OpenHarmony 编译检查

这台服务器已在 `.tools/review/` 部署独立的 OpenHarmony 26.0.0.38 SDK 和 Hvigor 6.26.4。运行以下命令可重新验证 ArkTS 编译、资源和打包。

```bash
python3 scripts/check_openharmony.py
(cd output/openharmony && sha256sum -c SHA256SUMS)
```

脚本在临时副本中把构建目标改为 OpenHarmony，设备类型改为 `default`，最低 API 保持 12。页面和入口源码原样编译。此流程仅适用于当前无第三方依赖的示例。验证包保存在 `output/openharmony/`，未签名，不能据此确认华为手机安装或界面表现。华为构建、签名、安装脚本均检查包内的 SDK 类型，避免混用。

源码 ZIP 不含工具。在另一台 Linux x64 机器上复现时，需 JDK 21、Node.js 24、npm 和 Python 3.9+。从 [OpenHarmony 7.0 Release](https://repo.huaweicloud.com/openharmony/os/7.0-Release/) 获取 `ohos-sdk-windows_linux-public_20260829.tar.gz`，按同目录的 SHA-256 校验，解压其中 Linux 的 ets、js、native、previewer、toolchains 五个 ZIP 到 `.tools/review/sdk/26.0.0/`。例如，展开后应存在 `.tools/review/sdk/26.0.0/ets/oh-uni-package.json`。随后从官方 npm 仓库安装构建工具。

```bash
(
  cd .tools/review
  printf '%s\n' '@ohos:registry=https://repo.harmonyos.com/npm/' > .npmrc
  npm install --prefix . --ignore-scripts --no-audit --no-fund --save-exact \
    @ohos/hvigor@6.26.4 @ohos/hvigor-ohos-plugin@6.26.4
)
```

## 真机调试签名

先用已实名认证的华为开发者账号登记同名应用。已有调试签名材料时可以直接放入 `.signing/`，文件名为 `debug.p12`、`debug.cer`、`debug.p7b`。也可用 `HARMONY_SIGN_DIR` 指定外部目录，用 `HARMONY_KEY_ALIAS` 指定密钥别名，默认 `debugKey`。

首次申请时，在安装好 JDK 后执行下列命令，仅在尚无密钥时生成新密钥。按提示设置并妥善保管密码。

```bash
source scripts/env.sh
umask 077
mkdir -p .signing
keytool -genkeypair -alias debugKey -keyalg EC -groupname secp256r1 \
  -sigalg SHA256withECDSA -dname 'CN=HelloHarmony Debug' -validity 3650 \
  -keystore .signing/debug.p12 -storetype PKCS12
keytool -certreq -alias debugKey -sigalg SHA256withECDSA \
  -keystore .signing/debug.p12 -file .signing/debug.csr
```

向[华为开发者中心](https://developer.huawei.com/consumer/cn/)提交 CSR 申请调试证书。注册手机 UDID，并为该应用、证书和设备申请调试 Profile。将下载的证书及 Profile 分别保存为 `.signing/debug.cer` 和 `.signing/debug.p7b`。包名、证书和登记设备必须匹配，详见[签名材料常见问题](https://developer.huawei.com/consumer/cn/doc/App/agc-help-cert-faq-0000002329508280/)。

执行 `bash scripts/sign.sh` 时按提示输入密钥库密码。密钥密码默认与库密码一致。无人值守时可通过权限为 600 的 `store.pass` 和可选的 `key.pass` 文件提供单行密码，放在受保护的签名目录中。签名脚本在构建日志之外运行，使用 SDK 的签名工具签名并验签，成功后输出 `HelloHarmony-1.0.0-signed.hap`。不要分享密钥库或密码。

## 连接手机

在手机开发者选项打开 USB 调试，连接后确认授权。同一可信局域网也可按手机无线调试界面提示使用 `hdc tconn IP:端口`。不要把手机调试端口直接暴露到公网。

```bash
source scripts/env.sh
hdc list targets
bash scripts/install.sh
# 同时连接多台时改用 bash scripts/install.sh 设备ID
```

服务器无法直连时，将签名包拷贝到已安装 HDC 的本地电脑，核对 SHA-256 后执行以下命令。只有手机和远程服务器时，可另行配置[华为邀请测试](https://developer.huawei.com/consumer/cn/doc/app/agc-help-invite-test-overview-0000002287701773/)，按平台要求准备发布签名及分发包。

```bash
hdc install -r HelloHarmony-1.0.0-signed.hap
hdc shell aa start -a EntryAbility -b com.example.helloharmony
```

## 验收

- 无 SDK 也能执行 `python3 -m unittest discover -s tests -v`。测试读取工程配置、路由及资源，用临时替身验证脚本流程。替身仅存在于测试临时目录，无法验证 ArkTS 编译或手机表现。
- 工具就绪后执行 `bash scripts/build.sh && bash scripts/clean.sh && bash scripts/build.sh`，两次都应生成可通过校验的未签名包。
- 真机冷启动查看中英文问候语和初始值 0。连续点击“点击我”十次应显示 10，点击“重置”应回到 0。加一次后结束应用进程并重新启动，确认回到 0。小屏或横屏应能滚动到重置按钮。

页面源码在 [Index.ets](HelloHarmony/entry/src/main/ets/pages/Index.ets)。配置采用 JSON 兼容的 JSON5，脚本直接读取 `AppScope/app.json5` 的包名和版本。若更换应用身份，请同步更新开发者中心和签名材料。

参考[华为 Linux 命令行构建](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-Guides/ide-command-line-building-app/)、[26.0.0 工具版本](https://developer.huawei.com/consumer/cn/doc/harmonyos-releases/deveco-studio-new-features-2600/)和 [HDC 命令说明](https://developer.huawei.com/consumer/cn/doc/harmonyOS-guides/hdc/)。
