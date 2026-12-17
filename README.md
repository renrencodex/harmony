# Hello HarmonyOS

本项目由[人人Codex平台](https://renrencodex.com)开发，采用 [Apache License 2.0](LICENSE)（`Apache-2.0`）。分发时请保留[项目署名](NOTICE)。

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

如果使用开发平台的**私有端口转发**，将服务器的 `127.0.0.1:8767` 转发到浏览器，在新标签页打开平台提供的网址。升级预览服务后刷新旧标签页。保持端口私有，服务本身没有账号认证。

如果可以通过 SSH 登录，在**本地电脑**另开一个终端，将下方的 `用户名@服务器地址` 替换为实际登录地址。保持连接，然后在本地浏览器打开 [http://127.0.0.1:8767/](http://127.0.0.1:8767/)。

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8767:127.0.0.1:8767 用户名@服务器地址
```

- 看到手机画面后可点击“点击我”和“重置”。多个浏览器共享同一页面和计数。只需转发 8767 端口，Android 预览仍可使用 8766。可用 `--port` 修改服务端口，并同步调整转发目标。
- 修改 ArkTS、资源、`AppScope/`、构建配置或仓库根目录的 `LICENSE`、`NOTICE` 后，服务会重新编译并加载首页，计数归零。也可点预览下方的刷新按钮。首次启动和重建通常需要十几秒。编译失败时页面会显示错误，修正后保存即可重试。
- 服务使用 OpenHarmony SDK 的 ArkUI Previewer、Xvfb 和 Mesa 软件渲染。它显示页面清单首项的原生画面，分辨率为 780 × 1688，支持点按。验证范围限于页面展示和交互，完整系统、应用生命周期、签名与真机行为仍需另行验证。
- 网页优先接收 WebP，解码失败时改用 JPEG，每秒最多接收 15 帧。切到后台后自动断开画面连接，回到前台时获取最新画面。画质设置只影响网页传输，截图和点按使用原始分辨率。
- 默认画质 `balanced` 为 370 × 800。启动时使用 `python3 preview/device.py --quality low` 可降至 296 × 640，`--quality high` 可提高到 555 × 1200。切换配置前先停止原服务。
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

`GET /api/status` 返回 `ready`、`error`、`frame_version` 和 `transport`。`width`、`height` 表示原始尺寸，`stream_width`、`stream_height` 表示网页传输尺寸。可通过 `quality`、`codec`、`max_fps` 和 `viewers` 检查画质、格式、帧率上限和连接数。等待 `ready` 为 `true` 且 `transport` 为 `arkui` 后可执行以下命令。预览未就绪时截图和点按会返回 503。

```bash
curl -fsS http://127.0.0.1:8767/api/frame -o /tmp/hello-harmony.png
# 用相对于画面左上角的 0 到 1 坐标点击当前首页的“点击我”
curl -fsS -H 'Content-Type: application/json' -d '{"x":0.5,"y":0.66}' http://127.0.0.1:8767/api/tap
```

网页通过相同端口的 `/api/video?image=webp` 接收画面并发送点按，`/api/video` 使用 JPEG。旧版 `/api/stream` 仍发送原始 JPEG。每帧绘制完成后客户端发送 `ack`，网络较慢时只保留最新画面。

预览服务仅监听回环地址，页面、HTTP 接口和 WebSocket 均不按域名或请求来源过滤。代理可以改写 `Host`，无需设置 `X-Forwarded-Host`。请使用私有转发或带身份验证的代理，能连接到服务的客户端可以查看和操作同一预览。

若页面持续重连，先在服务器上检查 `/api/status`，再确认代理支持 WebSocket。使用带路径前缀的网址时，代理需将该前缀下的页面和 `api/` 一起转发，转给本机服务时去掉前缀。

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

## 许可证与分发署名

分发源码、HAP 或衍生作品时，请按 [Apache License 2.0 第 4 条](https://www.apache.org/licenses/LICENSE-2.0.html#redistribution)提供[许可证副本](LICENSE)，并保留 [NOTICE](NOTICE) 中与所分发内容相关的署名。

> 本项目由[人人Codex平台](https://renrencodex.com)开发。

分发衍生作品时，请在修改过的文件中显著标明已修改。分发衍生作品的源码时，还须保留适用的版权、专利、商标和署名声明。第三方组件适用各自的许可证。

复制工程时，请将仓库根目录的 `LICENSE` 和 `NOTICE` 与 `HelloHarmony/` 目录放在同一级。Hvigor 会把两份文件打包到 HAP 的 `resources/rawfile/` 目录。构建脚本会逐字节核对这两份文件，发现缺失、重复或内容不一致时终止构建。
