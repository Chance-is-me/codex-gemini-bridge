# 来源与版本

本仓库维护 Codex 协作方法、MCP 适配器、平台脚本和本地网关补丁。项目独立于 OpenAI、Google 与上游维护团队。

- 网关源码来自 [zexadev/gemini-web2api-go v4.37.0](https://github.com/zexadev/gemini-web2api-go/tree/56db53eac3fb45d290db4ece3e99b3c0c4c86b1a)，固定提交见 [UPSTREAM_COMMIT](gateway/UPSTREAM_COMMIT)。保留 [上游 MIT 声明](gateway/LICENSE.upstream)。本地修改见 [差异补丁](gateway/bridge.patch) 与 [附加源码](gateway/overlay)。
- Windows x64 包内含 [Python 3.14.11 官方嵌入版](https://www.python.org/downloads/release/python-31411/)，保留其 LICENSE.txt。在打包阶段验证官方 ZIP 的 SHA-256。网关依赖的版本和许可声明收录在发行包的 THIRD-PARTY.txt 中。
- 上游执行网页会话管理。此仓库不分发任何个人浏览器数据、访问密钥或预登录配置。
