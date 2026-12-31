# Codex × Gemini Bridge

让 Codex 主导实现，让 Gemini 独立想一版，再请它检查成品。

这是一个本地 MCP 工具，连接 Codex 和 Gemini 网页版。你可以一次提出需求，拿到两套方案的比较、合并后的代码、测试结果和仍未解决的问题。默认协作规则要求**明确点名 Gemini 参与才调用**，日常对话由 Codex 独立完成。

> 让 Gemini 和你各自设计一版离线互动贺卡。先别告诉它你的方案。比较两版的构图、节奏和手机体验，选出更好的设计。你来完成代码，再请 Gemini 审查脱敏后的播放逻辑，最后自己跑测试。

[完整协作流程](docs/workflow.md) · [协作规则模板](templates/AGENTS.md) · [贺卡案例](examples/card.md) · [安装与卸载](docs/setup.md)

## Windows 单账号快速开始

**[下载 Windows x64 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-windows-x64.zip)** · [先读我](docs/windows.md) · [发行页和校验值](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest)

解压后，首次运行 `1-Setup.cmd`，再运行 `2-Start.cmd`。双击 `3-Status.url` 打开[本机用量页](http://127.0.0.1:18083/status)。首次点击「管理登录会话」完成配置，日常看用量无需再进管理后台。Windows 包只绑定一个账号，不显示换号工具。包内自带运行环境，已交叉编译，尚未在 Windows 实机登录验证。

### 轻量网页

网页内嵌在网关中，不需要另装应用。首屏显示上一次成功查询的快照，后台更新 5 小时及每周已用比例和重置时间。单账号只展示自己的用量。双账号可在网页设置优先账号、切换固定模式，下一次协作生效。用量和登录信息都留在本机，GitHub 只分发代码和安装包。

从 v1.0.0 升级，请先停止旧网关、退出 Codex，解压新版并重新运行 `1-Setup.cmd` 和 `2-Start.cmd`，再使用新版快捷方式。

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

只想借鉴分工？可以先读 [工作流](docs/workflow.md) 和 [提示词示例](examples/card.md)。即使没有安装工具，也可以手工把同一份公开需求分别交给两个模型，让它们先独立作答。

## 在 Codex 中直接调用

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

首次初始化会在本地终端询问默认账号的邮箱和可选的第二个邮箱，输入时不回显。程序用邮箱摘要核对身份。首次登录还要在本地完成上游会话配置，详见 [设置步骤](docs/setup.md#配置个人会话)。不要把账号、密码或 Cookie 发到聊天。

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
- [windows/](windows) 包含单账号安装、启动和解除连接的脚本。
- [tests/](tests) 覆盖协议、隐私过滤、路由、用量校验、初始化及未登录场景。

[本仓库许可证](LICENSE) · [上游 MIT 许可证](gateway/LICENSE.upstream) · [项目来源](NOTICE.md)
