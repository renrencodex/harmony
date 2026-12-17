# Hello HarmonyOS 开发指南

本文件适用于整个工作区。使用中文沟通，从工作区根目录执行命令。开发环境为无图形桌面的 Ubuntu Server，优先使用现有 Bash 和 Python 脚本。完整部署步骤见 [README.md](README.md)，安装包和离线缓存见 [packages/README.md](packages/README.md)。

## 修改应用

- 主工程是 `HelloHarmony/`，使用 ArkTS、ArkUI 和 Stage 模型。保留华为手机目标 `HarmonyOS`、设备类型 `phone`、目标 SDK 26.0.0 和最低 API 12，除非任务明确要求调整。
- 在 `HelloHarmony/entry/src/main/` 下修改应用。入口为 `ets/entryability/EntryAbility.ets`，首页为 `ets/pages/Index.ets`。调整路由时同步检查 `module.json5`、`resources/base/profile/main_pages.json` 和 `loadContent`。
- 沿用现有 ArkTS 两空格缩进和资源引用方式。文案、颜色放入 `resources/base/element/`。当前计数仅保存在页面内，重建页面后归零。保持示例可离线使用。
- 配置文件虽以 `.json5` 结尾，脚本和测试使用 Python 标准库解析。保持严格 JSON 语法，避免注释、尾逗号和未加双引号的键。变更版本时同步检查 `HelloHarmony/AppScope/app.json5`、包配置及页面版本文案。

## 按改动范围验证

| 场景 | 命令与判断依据 |
| --- | --- |
| 源码、配置或脚本变更 | 运行 `python3 -m unittest discover -s tests -v`。工作流测试使用临时替身，只验证脚本行为。 |
| 修改 Shell 脚本 | 运行 `for f in scripts/*.sh; do bash -n "$f" || exit 1; done`，为受影响的失败路径补充回归测试。 |
| 浏览器预览 | 先检查 `curl -fsS http://127.0.0.1:8767/api/status`，服务未启动时运行 `python3 preview/device.py`。等待 `ready` 为真后验证点击、重置和源码保存后的重建。SSH 转发和部署见 README。 |
| 华为手机构建 | 先运行 `bash scripts/check.sh`。通过后执行 `bash scripts/build.sh` 和 `(cd output && sha256sum -c SHA256SUMS)`。失败时查阅 `output/build.log`。 |
| 独立验证 ArkTS 和资源 | 在已部署独立 SDK 的环境中执行 `python3 scripts/check_openharmony.py`，再运行 `(cd output/openharmony && sha256sum -c SHA256SUMS)`。 |

OpenHarmony 检查仅在临时副本中切换到 `default` 设备，适用于当前无第三方依赖的工程。不要将该配置写回主工程，或把验证包作为华为手机包签名、安装。保留 `scripts/verify_hap.py` 对 SDK 类型、应用身份、入口和字节码的检查。

浏览器通过 WebSocket 显示 OpenHarmony ArkUI Previewer 的画面。页面逻辑保留在 ArkTS 中，预览器的 Linux 兼容处理只作用于临时副本。服务仅监听回环地址，支持私有端口转发。预览页面和接口不限制访问域名，不要求代理保留原始主机名。网页使用 `/api/video?image=webp`，旧版 `/api/stream` 保留原始 JPEG。修改画质时只缩放传输图片，按原生尺寸映射点按。多个浏览器共享状态。预览结果仅覆盖页面渲染和点按。

交付时分别说明测试、实际编译、签名和真机运行的结果。缺少 SDK、证书或设备时说明具体受阻步骤。真机验收覆盖冷启动显示问候语和 0、点击十次显示 10、重置和重新启动后归零，以及小屏滚动可达性。

## 工具、产物与签名

- 项目采用 Apache-2.0。以仓库根目录的 `LICENSE` 和 `NOTICE` 为准，保留人人Codex平台署名。Hvigor 自动生成 HAP 中的 `resources/rawfile/LICENSE` 和 `resources/rawfile/NOTICE`，由 `scripts/verify_hap.py` 核对内容。源码归档须包含两份原文件。
- 工具链安装在 `.tools/`，使用 JDK 21。按需运行 `bash scripts/setup.sh` 或 `bash scripts/setup.sh --offline`。保留安装包的 SHA-256 校验，避免更改系统级 Java 和 Node.js 配置。
- 修改源文件后通过脚本重新生成产物。不要手改构建目录、缓存或 HAP。仅在需要清理时执行 `bash scripts/clean.sh`，该命令会删除两种平台的构建包和日志。
- 仅在任务需要且材料齐备时使用 `bash scripts/build.sh --sign`。将签名材料保存在 `.signing/` 或 `HARMONY_SIGN_DIR` 指定的受保护目录，勿将凭据写入代码、日志、回复或源码归档。
- 安装会覆盖手机上的同名应用并启动它。先执行 `source scripts/env.sh` 和 `hdc list targets` 确认目标。多台设备连接时使用 `bash scripts/install.sh 设备ID` 明确指定设备。
