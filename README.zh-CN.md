# codex-norm-spec

在通过适配器写入前，向 Codex 交付目标适用的
[.norm 规则](https://github.com/CyanoOrg/norm-spec)。

[English](README.md)

## 状态

`0.1.0-alpha.1` 候选支持在 Codex CLI 中执行受控写入。候选包内含
`norm-spec 0.2.0-rc.1`，提供 macOS arm64 和 Linux x86-64 两种版本，
需要 Python 3.11 或更新版本。参见[验证版本和证据](docs/planning/status.md)。

## 安装

在仓库运行 `python3 scripts/package.py` 构建 marketplace，
或从 GitHub Actions 获取对应平台的候选归档和校验和。构建器会核验上游归档，
也可以用 `--norm-archive` 指定本地副本。按以下命令解包并安装对应平台的归档。

```sh
cd /path/to/artifacts
shasum -a 256 -c codex-norm-spec-0.1.0-alpha.1-PLATFORM.tar.gz.sha256
mkdir norm-spec-marketplace
tar -xzf codex-norm-spec-0.1.0-alpha.1-PLATFORM.tar.gz -C norm-spec-marketplace
codex plugin marketplace add "$(pwd -P)/norm-spec-marketplace"
codex plugin add codex-norm-spec@norm-spec-local
```

将 marketplace 目录保留在注册路径下。在你要授权的工作区内启动 Codex，
并为该进程设置 `CODEX_NORM_WORKSPACE`。

```sh
CODEX_NORM_WORKSPACE="$(pwd -P)" codex
```

## 写入流程

让 Codex 使用 `norm-write` 技能修改文件。

1. `prepare` 收集目标适用的规则，并为确定的修改内容返回凭据。
2. 阅读规则。如果规则要求调整修改内容，重新准备。在之后的模型请求里，
   `apply` 重新核验原文件和规则，再写入同一份内容。

保证覆盖通过适配器执行的写入。内置编辑和 shell 命令走各自的写入路径。
较早的工具结果可能留在 Codex 请求历史中。参数、错误和可执行的文件操作
见[工具契约](docs/TOOL-PROTOCOL.md)。

## 开发

参见[架构](docs/ARCHITECTURE.md)、[预览版验收](docs/planning/v0.1-execution.md)
和[贡献流程](https://github.com/CyanoOrg/codex-norm-spec/blob/main/CONTRIBUTING.md)。

## 许可证

[MIT](LICENSE)。
