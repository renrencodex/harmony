# 准备 Linux x64 开发工具

在项目根目录执行下列操作。安装程序优先读取本目录，解压到本项目的 `.tools/`。无需 sudo。不要把安装包、下载凭据或签名材料提交到仓库。

## 获取安装包

| 本地文件 | 来源 |
| --- | --- |
| `commandline-tools.zip` | 登录[华为命令行工具下载页](https://developer.huawei.com/consumer/cn/download/command-line-tools-for-hmos)，选择 Linux x64、26.0.0 Release，保留 ZIP 格式。 |
| `commandline-tools.zip.sha256` | 官网对应版本的 SHA-256 摘要，首行写入 64 位十六进制值。 |
| `jdk21.tar.gz` | [Corretto 21](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/downloads-list.html) Linux x64 JDK，或同样带一层顶级目录的 JDK 21。 |
| `jdk21.tar.gz.sha256` | 对应 JDK 发布方提供的 SHA-256 摘要。 |

联网时，只需准备前两个文件，`bash scripts/setup.sh` 会下载 JDK 和校验值。如果已从华为取得可直接下载的 HTTPS 链接及其校验值，也可以设置 `HARMONY_CLI_URL` 和 `HARMONY_CLI_SHA256` 再执行安装。链接如需浏览器登录，请先在已登录的设备上下载 ZIP。

在另一台可联网的机器上获取 JDK 和校验值：

```bash
mkdir -p packages
curl -fLSs https://corretto.aws/downloads/latest/amazon-corretto-21-x64-linux-jdk.tar.gz -o packages/jdk21.tar.gz
curl -fLSs https://corretto.aws/downloads/latest_sha256/amazon-corretto-21-x64-linux-jdk.tar.gz -o packages/jdk21.tar.gz.sha256
```

把上述四个文件传到目标服务器的 `packages/`，保持表中的文件名。校验失败时请核实版本、来源及下载是否完整。

## 只能离线构建时

工具包包含 SDK。Hvigor 首次启动仍可能拉取 pnpm 和构建插件。建议在一台可联网且架构相同的 Linux 主机上先用相同版本工具执行一次完整构建，再复制缓存。下面的缓存仅来自本工程专用的构建 HOME。复制前确认没有私有仓库凭据。

```bash
# 联网主机，在本工程根目录
bash scripts/setup.sh && bash scripts/build.sh
tar -C .tools/home -czf packages/build-cache.tar.gz .
(cd packages && sha256sum build-cache.tar.gz > build-cache.tar.gz.sha256)
```

将两个缓存文件和四个工具文件一起传到服务器，用可信渠道核实缓存摘要。离线主机首次配置时执行：

```bash
(cd packages && sha256sum -c build-cache.tar.gz.sha256) &&
  mkdir -p .tools/home &&
  tar --no-same-owner -xzf packages/build-cache.tar.gz -C .tools/home &&
  bash scripts/setup.sh --offline &&
  bash scripts/build.sh
```

`--offline` 关闭安装脚本的下载步骤。厂商命令仍会检查自身依赖，缺缓存时可能失败。若提示缺少 pnpm，核对 `.tools/home/.hvigor/wrapper/tools/` 中对应版本下的 `node_modules` 和 `package.json`。详情见[华为无网络流水线搭建](https://developer.huawei.com/consumer/cn/doc/HarmonyOS-Guides/ide-command-line-building-app/)。

已有解压好的工具时，可导出 `HARMONY_JDK_HOME` 和 `HARMONY_CLI_HOME` 两个绝对路径，分别指向包含 `bin/javac` 和 `sdk/` 的目录，再运行 `bash scripts/check.sh`。这些变量需在后续构建的终端内保持有效。
