# codex-norm-spec

为 Codex 接入 [.norm 文件](https://github.com/CyanoOrg/norm-spec)
中的工作规范。首个预览版计划在通过适配器写入前，向模型交付目标适用的规则。

[English](README.md)

## 状态

仓库已启动。原型已在隔离的 Codex 会话中验证。适配器打包和发布验收见
[首个预览版计划](docs/planning/v0.1-execution.md)。

## 写入流程

1. 为目标准备一项确定的修改。工具收集目标继承的规则并返回准备凭据。
2. 阅读规则消息。在之后的模型请求中，凭该凭据提交同一项修改。
   工具在写入前重新核验修改内容及规则标识。

计划中的保证覆盖通过适配器写入工具执行的修改。较早的工具结果可能继续在
Codex 请求历史中携带规则正文。

## 开发

参见[架构](docs/ARCHITECTURE.md)、[路线图](ROADMAP.md)、
[当前状态](docs/planning/status.md)和[贡献流程](CONTRIBUTING.md)。

## 许可证

[MIT](LICENSE)。
