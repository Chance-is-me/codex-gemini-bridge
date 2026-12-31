# 来源与版本

本仓库维护 Codex 协作方法、MCP 适配器、平台脚本和本地网关补丁。项目独立于 OpenAI、Google 与上游维护团队。

- 网关源码来自 [zexadev/gemini-web2api-go v4.37.0](https://github.com/zexadev/gemini-web2api-go/tree/56db53eac3fb45d290db4ece3e99b3c0c4c86b1a)，固定提交见 [UPSTREAM_COMMIT](gateway/UPSTREAM_COMMIT)。保留 [上游 MIT 声明](gateway/LICENSE.upstream)。本地修改见 [差异补丁](gateway/bridge.patch) 与 [附加源码](gateway/overlay)。
- Windows x64 包内含 [Python 3.14.11 官方嵌入版](https://www.python.org/downloads/release/python-31411/)，保留其 LICENSE.txt。在打包阶段验证官方 ZIP 的 SHA-256。网关依赖的版本和许可声明收录在发行包的 THIRD-PARTY.txt 中。
- 上游执行网页会话管理。此仓库不分发任何个人浏览器数据、访问密钥或预登录配置。

- Chrome 会话同步使用上游 v4.37.0 随附的扩展后台和弹窗，后台脚本未改写。项目提供本机权限清单、授权选项和安装适配，沿用上游 MIT 声明。
- Mac 安装包内含 [Tomli 2.2.1](https://pypi.org/project/tomli/2.2.1/) 的纯 Python 解析器，供没有内置 tomllib 的 Python 3.9 和 3.10 使用。MIT 声明在安装包 vendor/TOMLI-LICENSE.txt。

2.0 Mac 分架构发行包采用 [Astral python-build-standalone 20261215](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) 提供的 CPython 3.13.18。发行包包含所需解释器、标准库及 LICENSE.txt，不包含包管理器。两份原始归档的下载地址和 SHA-256 固定于 installer/macos/python-lock.json。Windows 使用上文列出的官方嵌入版。桌面版另外提供可见账号菜单识别、一次性配对、账号选择和安装向导，不改写上游同步后台脚本。
