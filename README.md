# Codex × Gemini Bridge

让 Codex 主导实现，让 Gemini 独立想一版，再请它检查成品。

**只想用起来？下载下方安装包，解压后按三步操作。** 不用克隆仓库、编译 Go、手改 TOML 或复制 Cookie。只有你明确要求 Gemini 参与时，协作规则才让 Codex 调用它。

| 选择系统 | 第一次运行 | 再次使用 |
| --- | --- | --- |
| **[下载 Mac 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-macos.zip)** · Apple 芯片与 Intel | 双击「安装或更新.command」，按回车，输入 Y | 登录系统后自动启动 |
| **[下载 Windows x64 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-windows-x64.zip)** · 单账号 | 双击 `1-Setup.cmd`，完成后运行 `2-Start.cmd` | 开机后运行 `2-Start.cmd` |

## 从下载到第一次协作

1. **安装或更新。** 安装器会先备份再合并 Codex 配置。首次在本机核对个人邮箱，防止用错账号。有旧配置就沿用。Mac 需要已有的 Codex Python 运行环境或 Python 3.9+。
2. **授权 Chrome 扩展。** 在自己的 Chrome 个人资料里登录 Gemini。打开 `chrome://extensions`，开启开发者模式，点击「加载已解压的扩展程序」。选择下方对应的本机目录，然后到扩展「设置」点「我已了解，启用本机同步」。Mac 在文件夹选择器里按 ⇧⌘G 可粘贴路径。

   **Mac**  `~/.local/share/codex-gemini-bridge/chrome-extension`

   **Windows**  `%LOCALAPPDATA%\CodexGeminiBridge\chrome-extension`

3. **打开[本机用量页](http://127.0.0.1:18083/status)并刷新。** 看到用量后重开 Codex，在新对话里说“请让 Gemini 和你各设计一版离线贺卡，对比后由你实现”。

[Mac 步骤](docs/macos.md) · [Windows 步骤](docs/windows.md) · [扩展授权与排错](docs/extension.md) · [发行包与 SHA-256](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest)

> **从旧版升级**　先退出 Codex，停止手动运行的旧网关。下载新版，重走上面的安装流程即可。使用仓库旧版的默认配置时不用重新填写邮箱。已安装新版扩展的用户只需在扩展页点“重新加载”。不要直接加载仓库里的 `extension/`，也不要复制其他电脑的安装目录。

> **隐私**　扩展由用户主动启用，会把浏览器中 Gemini 可用的 Google 登录 Cookie 同步到本机网关，可能涵盖同一资料下的多个账号。请只使用自己的个人资料，建议与工作账号隔离。提交给 Gemini 的内容会由 Google 处理。网页接口非官方，使用前请阅读[安全说明](SECURITY.md)。

### 让另一台 Mac 上的 Codex 协助安装

可以把下面这段发给它。涉及 Chrome 权限和个人登录的步骤应由设备主人确认。

> 请从 https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest 下载 Mac 发行包并核对校验值。使用「安装或更新.command」和 Chrome 扩展路径，沿用现有配置，保留我原来的 Codex 主模型、速度和规则。不要让我手动导出 Cookie，不要显示登录信息。最后验证本机用量页和 gemini_web 工具。

## 怎样分工

| 阶段 | Codex | Gemini |
| --- | --- | --- |
| 方案 | 先写 A 版，确定评价标准 | 只读同一份脱敏需求，独立提出 B 版 |
| 实现 | 对比、取舍，写入项目并运行 | 返回视觉方案、代码片段或原型文本 |
| 审查 | 提供最小可分享改动 | 指出触发条件、可能后果和回归测试 |
| 验收 | 复现问题，决定是否采纳，记录未验证项 | 提供第二意见，无权直接修改本地项目 |

```mermaid
flowchart LR
    U[用户] --> C[Codex]
    C -->|本地读写和测试| P[项目文件]
    C -->|选定的脱敏材料| M[本机 MCP]
    M -->|回环地址| G[gemini-web2api-go]
    G -->|HTTPS| W[Gemini 网页版]
    W --> G --> M -->|方案或审查意见| C
```

只想借鉴分工？可以先读 [工作流](docs/workflow.md)、[协作规则](templates/AGENTS.md) 和 [提示词示例](examples/card.md)。即使没有安装工具，也可以手工把同一份公开需求分别交给两个模型，让它们先独立作答。

## 开发者选读 · 从源码构建

项目采用 Python 标准库适配器和本地 Go 网关。Git 子模块锁定 [zexadev/gemini-web2api-go v4.37.0](https://github.com/zexadev/gemini-web2api-go/tree/56db53eac3fb45d290db4ece3e99b3c0c4c86b1a)，仓库附带配套补丁和测试，[轻量用量页](gateway/overlay/dashboard.html)与管理后台共用本机网关。

**使用前先了解数据流。** 网页接入依赖非官方接口。本机网关持有登录会话，提交的文本会发给 Google。网页变化、会话过期、服务条款和账号限制都可能影响使用。请使用你获准使用的个人账号和可分享的内容。详见 [安全说明](SECURITY.md)。

### 1. 获取代码并测试

需要 Git、Python 3.9+、Go 1.26.8+、POSIX shell 和 tar。面向 macOS 和 Linux。下载源码 ZIP 不含子模块内容。

```sh
git clone --recurse-submodules https://github.com/Chance-is-me/codex-gemini-bridge.git
cd codex-gemini-bridge
sh scripts/build-gateway.sh
python3 -I -B -m unittest discover -s tests -v
```

构建会核对上游版本，在临时目录打补丁，验证 Go 模块并运行测试。测试用合成数据，无需 Google 登录。如果 18083 端口已占用，安装集成测试会跳过。

### 2. 配置本机服务

```sh
python3 -I -B scripts/manage.py install
python3 -I -B scripts/manage.py init
python3 -I -B scripts/manage.py start
```

首次初始化会在本地终端询问默认账号的邮箱和可选的第二个邮箱，输入时不回显。程序用邮箱摘要核对身份。安装时会生成本机 Chrome 扩展，按 [扩展步骤](docs/extension.md) 授权即可。不要把账号、密码或 Cookie 发到聊天。

### 3. 注册 MCP

在另一个终端运行以下命令。先确认账号状态，再把最后一条命令输出的 TOML 段合并到自己的 Codex 配置，保留原有模型和其他工具。

```sh
python3 -I -B bridge/control.py status
python3 -I -B bridge/control.py accounts
python3 -I -B scripts/manage.py codex
```

把 [协作规则模板](templates/AGENTS.md) 合并到项目的 AGENTS.md。希望所有项目共用时，可合并到用户级 AGENTS.md。新开 Codex 会话后，试着说「请用 Gemini 独立检查这个最小示例，告诉我怎样证明它有错」。

## 五个工具和可选的双账号切换

| 名称 | 用途 | 主要参数 |
| --- | --- | --- |
| `status` | 只检查本机设置和网关 | 无 |
| `accounts` | 验证登录，读取 5 小时及每周用量、重置时间 | 无 |
| `switch_account` | 持久保存后续调用的账号选择 | `mode` |
| `consult` | 独立设计、排错、分析可分享的文字 | `question`、可选 `context` |
| `review` | 复核最小脱敏变更 | `changes`、可选 `focus` |
| `web_search` | 检索公开问题，返回待核实的出处 | `query` |

三个内容工具默认使用 **Neon High**。网关会核对上游报告的档位。未确认 High 时拒绝结果，避免把普通档当成 High。不会更改 Codex 的主模型、推理强度或速度。

单账号默认固定 `primary`。双账号可选主账号优先、备用账号优先或固定其中一个。优先模式仅在确认用量窗口耗尽后切换。身份不明、用量缺失、普通网络错误或单独一个 HTTP 429 都不足以换号。

## 源码导航

- [bridge/](bridge) 提供标准输入输出 MCP 和本地命令行。
- [gateway/](gateway) 包含上游版本、差异补丁、身份与用量检查。
- [macos/](macos) 和 [windows/](windows) 是安装入口。[extension/](extension) 提供本机授权界面。
- [高级设置与卸载](docs/setup.md) · [构建发行包](docs/build.md)
- [tests/](tests) 覆盖协议、隐私过滤、路由、用量校验、初始化及未登录场景。

[本仓库许可证](LICENSE) · [上游 MIT 许可证](gateway/LICENSE.upstream) · [项目来源](NOTICE.md)
