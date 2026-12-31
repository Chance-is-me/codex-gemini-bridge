# Codex × Gemini Bridge

让 Codex 负责实现和验收，让 Gemini 独立出方案、查资料、复核代码。默认只有你明确邀请 Gemini 时才协作。

**[交给 Codex 安装](INSTALL_FOR_CODEX.md)** · [查看协作示例](examples/card.md) · [数据与权限](SECURITY.md) · [所有版本](https://github.com/Chance-is-me/codex-gemini-bridge/releases)

## 1 · 下载并打开安装包

电脑上已有 Codex 和 Chrome 即可。发行包带有网关和运行环境，**不用安装 Git、Go 或 Python，也不用打开终端**。下载 ZIP 并全部解压，不要下载 GitHub 自动生成的 Source code。

| 电脑 | 下载 | 解压后双击 |
| --- | --- | --- |
| Mac · M 系列芯片 | [Apple Silicon 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-macos-apple-silicon.zip) | Codex Gemini Bridge.app |
| Mac · Intel 芯片 | [Intel 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-macos-intel.zip) | Codex Gemini Bridge.app |
| Windows 10 / 11 · x64 | [Windows x64 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-windows-x64.zip) | Setup.exe |

在 Mac 的「关于本机」里看芯片。安装器会备份和合并 Codex 配置，保留现有模型、其他 MCP 与用户规则。检查端口、启动本机服务后，浏览器会打开设置页。已经安装过 1.x 时，先关闭旧版手动启动窗口和 Codex，再运行新版。

> 本项目使用非官方网页接口。Mac 采用本地签名，尚未做 Apple 公证，Windows 未做商业签名。请检查[发行页和 SHA256SUMS.txt](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest)，不要关闭系统安全功能。

## 2 · 授权 Chrome 扩展

先在自己的 Chrome 个人资料里登录 Gemini。在设置页点「复制扩展目录」，打开 `chrome://extensions`，启用开发者模式并选择「加载已解压的扩展程序」。Mac 在文件夹选择器中按 ⇧⌘G 粘贴路径。选择安装器生成的文件夹，别选仓库里的 extension 目录。

**建议单独使用个人 Chrome 资料。** 扩展在确认后通过上游组件同步 Google 登录会话到本机，可能包含同一资料内其他 Google 账号的 Cookie。账号勾选限制的是模型调用权限，不能把同一会话里的凭证拆开。不要在公司或共享资料里启用。

## 3 · 勾选需要的账号

扩展设置页点「打开 Gemini 并识别账号」，浏览器会打开 Gemini 首页和可见账号菜单。勾选要用的账号，按需选择自动切换和登录自启，点「确认并连接」。不要求选择默认号，无需手工输入邮箱、账号序号、Cookie 或管理口令。

连接页会检查 MCP 握手、会话同步、已选身份及 5 小时和每周用量。若菜单结构变化而无法确认全部账号，请保持菜单展开再识别。**以实际核验结果为准**，不会按菜单顺序猜账号。

重开 Codex，在新会话试试下面这句话。

> 请和 Gemini 分别设计一版离线互动贺卡。先别告诉它你的方案，比较两版后由你实现，再请它独立审查脱敏后的播放逻辑。

## 日常只打开一个网页

收藏安装器打开的页面。默认是 [本机用量页](http://127.0.0.1:18083/status)，如果端口冲突会自动选择其他可用端口。没有管理权限的浏览器只能看概览，重新打开安装器可恢复管理入口。

- 拖动或用上移、下移按钮调整顺序，第一项是主账号。关闭自动切换时只用第一项。
- 开启自动切换后，只有明确确认额度耗尽才会按序尝试下一项。身份异常、网络错误或单独一次限流都不会触发换号。
- 「添加或重新识别」可更新名单。移除会撤销后续调用权限。浏览器登录顺序变化时需重新检查。
- 「诊断与修复」可重新核对注册、配对文件和用量。重装或升级复用原配置。未开启登录自启时，重启电脑后再次打开安装器。
- 默认请求 Neon High，并检查实际返回档位。工具不可用时，Codex 可独立继续。经用户提交的内容会发送给 Google。

[Mac 与升级说明](docs/macos.md) · [Windows 说明](docs/windows.md) · [账号识别与排错](docs/extension.md) · [卸载](docs/setup.md)

## 协作方式

| 阶段 | Codex | Gemini |
| --- | --- | --- |
| 设计 | 先记录方案 A 和验收标准 | 只看同一份公开需求，独立提出 B |
| 实现 | 对比取舍、修改项目、执行测试 | 提供美术建议、代码片段或原型文本 |
| 复核 | 发送最小可共享材料，验证并决定是否采纳 | 指出触发条件、影响和测试方法 |

[详细工作流](docs/workflow.md) · [协作规则](templates/AGENTS.md) · [开发与构建](docs/build.md) · [来源与许可证](NOTICE.md)

代码基于 [gemini-web2api-go v4.37.0](https://github.com/zexadev/gemini-web2api-go/tree/56db53eac3fb45d290db4ece3e99b3c0c4c86b1a)。浏览器扩展仍需本地加载，尚未上架 Chrome 网上应用店。实际可用性取决于网页、浏览器版本与个人账号。
